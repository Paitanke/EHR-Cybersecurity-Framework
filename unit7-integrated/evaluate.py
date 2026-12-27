"""Runs actual requests to a fresh local application; never targets a remote server."""
import os, sys, subprocess, time, tempfile, json, csv, statistics, math, platform, sqlite3
from pathlib import Path
import httpx
from seed import seed

BASE = "http://127.0.0.1:8765"
HDR = {"X-EHR-Client":"browser"}
OUT = Path("evidence")
OUT.mkdir(exist_ok=True)
C = "synthetic-clinician"
A = "synthetic-admin"
def auth(client, username, password):
    return client.post("/api/login",json={"username":username,"password":password},headers=HDR)
def logout(client):
    return client.post("/api/logout",headers=HDR)
def run():
    with tempfile.TemporaryDirectory() as tmp:
        db = str(Path(tmp)/"demo.db")
        seed(db,C,A)
        env = dict(os.environ,EHR_DB_PATH=db,EHR_SESSION_TTL="900",EHR_COOKIE_SECURE="false")
        with (OUT/"server.log").open("w") as serverlog:
            server = subprocess.Popen([sys.executable,"-m","uvicorn","app:app","--host","127.0.0.1","--port","8765","--workers","1"],env=env,stdout=serverlog,stderr=subprocess.STDOUT)
            try:
                for _ in range(100):
                    try:
                        if httpx.get(BASE+"/health",timeout=.3,trust_env=False).status_code==200: break
                    except httpx.HTTPError: time.sleep(.1)
                else: raise RuntimeError("server did not start")
                with httpx.Client(base_url=BASE,timeout=10,trust_env=False) as c, httpx.Client(base_url=BASE,timeout=10,trust_env=False) as a:
                    checks=[]
                    examples=[]
                    home=c.get("/")
                    assert home.status_code==200 and "EHR Security Lab" in home.text
                    (OUT/"served_home.html").write_text(home.text)
                    def verify(label,response,expected,condition=True):
                        passed=response.status_code==expected and condition
                        checks.append(dict(case=label,expected=expected,actual=response.status_code,passed=passed))
                        examples.append({"case":label,"method":response.request.method,"path":response.request.url.raw_path.decode(),"status":response.status_code,"body":response.json()})
                        print(f"{'PASS' if passed else 'FAIL'}  {label:43} expected {expected}  actual {response.status_code}",flush=True)
                    verify("Anonymous patient request",c.get("/api/resources/patients"),401)
                    verify("Wrong password",auth(c,"clinician","wrong"),401)
                    r=auth(c,"clinician",C)
                    verify("Valid clinician credentials",r,200,r.json().get("role")=="clinician")
                    r=c.get("/api/resources/patients")
                    verify("Clinician reads three fictional records",r,200,len(r.json().get("rows",[]))==3)
                    verify("Clinician cannot read audit",c.get("/api/resources/audit"),403)
                    verify("Query role override rejected",c.get("/api/resources/audit?role=admin"),403)
                    verify("Unknown resource denied",c.get("/api/resources/unknown"),403)
                    token=c.cookies.get("ehr_session")
                    verify("Clinician logout",logout(c),200)
                    with httpx.Client(base_url=BASE,trust_env=False,cookies={"ehr_session":token}) as replay:
                        verify("Replay after logout denied",replay.get("/api/resources/patients"),401)
                    r=auth(a,"admin",A)
                    verify("Valid administrator credentials",r,200,r.json().get("role")=="admin")
                    verify("Administrator cannot read patients",a.get("/api/resources/patients"),403)
                    r=a.get("/api/resources/audit")
                    events={x["event"] for x in r.json().get("rows",[])}
                    verify("Audit includes success, failure and denial",r,200,{"login success","login failure","access denied","logout"}.issubset(events))
                    verify("Header missing on logout",a.post("/api/logout"),403)
                    verify("Administrator logout",logout(a),200)
                    (OUT/"api_examples.json").write_text(json.dumps(examples,indent=2))
                    assert all(x["passed"] for x in checks)
                    # Warm-ups excluded. New login followed by logout per cycle; time login only.
                    for _ in range(3): assert auth(c,"clinician",C).status_code==200; logout(c)
                    logins=[]
                    for _ in range(20):
                        t=time.perf_counter(); r=auth(c,"clinician",C); logins.append((time.perf_counter()-t)*1000)
                        assert r.status_code==200; assert logout(c).status_code==200
                    assert auth(c,"clinician",C).status_code==200
                    for _ in range(10): assert c.get("/api/resources/patients").status_code==200
                    reads=[]; start=time.perf_counter()
                    for _ in range(150):
                        t=time.perf_counter();r=c.get("/api/resources/patients");reads.append((time.perf_counter()-t)*1000)
                        assert r.status_code==200 and len(r.json()["rows"])==3
                    elapsed=time.perf_counter()-start
                    logout(c)
                    def stats(values):
                        return dict(n=len(values),mean_ms=statistics.mean(values),median_ms=statistics.median(values),p95_ms=sorted(values)[math.ceil(.95*len(values))-1],max_ms=max(values))
                    result={"cases":checks,"login":stats(logins),"records":stats(reads),"record_elapsed_s":elapsed,"record_throughput_rps":150/elapsed,"python":platform.python_version(),"os":platform.platform(),"sqlite":sqlite3.sqlite_version,"cpu":os.cpu_count(),"workload":"single sequential HTTP client, loopback, 1 worker, 3 fictional records"}
                    (OUT/"metrics.json").write_text(json.dumps(result,indent=2))
                    with (OUT/"latencies.csv").open("w") as f:
                        w=csv.writer(f);w.writerow(["operation","sample","latency_ms"])
                        for name,values in [("login",logins),("record_read",reads)]:
                            w.writerows((name,i,v) for i,v in enumerate(values,1))
                    print("\nPERFORMANCE (milliseconds; nearest-rank p95)")
                    for name,values in [("Login",result["login"]),("Record read",result["records"])]:
                        print(f"{name:12} n={values['n']:3} median={values['median_ms']:.2f} p95={values['p95_ms']:.2f} max={values['max_ms']:.2f}")
                    print(f"Record throughput: {result['record_throughput_rps']:.2f} requests/s; elapsed {elapsed:.3f}s")
                    print(f"Functional checks: {sum(x['passed'] for x in checks)}/{len(checks)} passed")
                if "--browser" in sys.argv:
                    # Genuine browser interaction and screenshots, fresh separate browser session.
                    from playwright.sync_api import sync_playwright
                    with sync_playwright() as p:
                        browser=p.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"),headless=True,args=["--no-sandbox"])
                        page=browser.new_page(viewport={"width":1280,"height":820}, device_scale_factor=1)
                        page.goto(BASE)
                        page.get_by_label("Username").fill("clinician")
                        page.get_by_label("Password").fill("wrong")
                        page.get_by_role("button",name="Sign in").click()
                        page.get_by_text("Invalid username or password",exact=True).wait_for()
                        page.screenshot(path=str(OUT/"01_invalid_login.png"))
                        page.get_by_label("Password").fill(C)
                        page.get_by_role("button",name="Sign in").click()
                        page.get_by_text("Security dashboard",exact=True).wait_for()
                        page.get_by_role("button",name="Patient records").click()
                        page.get_by_text("Demo Patient C",exact=True).wait_for()
                        page.screenshot(path=str(OUT/"02_clinician_records.png"))
                        page.get_by_role("button",name="Audit events").click()
                        page.get_by_text("Access denied for your assigned role",exact=True).wait_for()
                        page.screenshot(path=str(OUT/"03_clinician_denied.png"))
                        page.get_by_role("button",name="Sign out").click()
                        page.get_by_text("Signed out successfully.",exact=True).wait_for()
                        page.get_by_label("Username").fill("admin");page.get_by_label("Password").fill(A)
                        page.get_by_role("button",name="Sign in").click()
                        page.get_by_text("Security dashboard",exact=True).wait_for()
                        page.get_by_role("button",name="Patient records").click()
                        page.get_by_text("Access denied for your assigned role",exact=True).wait_for()
                        page.screenshot(path=str(OUT/"04_admin_denied.png"))
                        page.get_by_role("button",name="Audit events").click()
                        page.get_by_role("heading",name="Security audit events").wait_for()
                        page.get_by_text("access denied",exact=True).first.wait_for()
                        page.screenshot(path=str(OUT/"05_admin_audit.png"))
                        page.get_by_role("button",name="Sign out").click()
                        page.get_by_text("Signed out successfully.",exact=True).wait_for()
                        page.screenshot(path=str(OUT/"06_logout.png"))
                        browser.close()
                    print("Browser walkthrough: 6 screenshots captured after assertions.")
                else:
                    print("Browser walkthrough not run; use --browser with installed Chromium.")
            finally:
                server.terminate();server.wait(timeout=10)
if __name__=="__main__": run()
