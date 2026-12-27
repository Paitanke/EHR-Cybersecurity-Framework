"""Unit 7: repeatable local system tests; synthetic data exclusively."""
import contextlib, concurrent.futures, json, math, os, pathlib, socket, sqlite3, statistics, subprocess, sys, tempfile, time
import httpx
from seed import seed

OUT=pathlib.Path("unit7_evidence"); OUT.mkdir(exist_ok=True)
C="synthetic-clinician"; A="synthetic-admin"; HEADER={"X-EHR-Client":"browser"}
checks=[]
def check(case,level,expected,actual,passed,detail=""):
    checks.append(dict(case=case,level=level,expected=expected,actual=actual,passed=bool(passed),detail=detail))
    print(f"{'PASS' if passed else 'FAIL'} {case:6} | {level:11} | {expected} | observed: {actual}",flush=True)
def client(base,**kwargs): return httpx.Client(base_url=base,trust_env=False,timeout=15,**kwargs)
def login(c,name,pw): return c.post("/api/login",json={"username":name,"password":pw},headers=HEADER)
def use_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1",0));return s.getsockname()[1]
@contextlib.contextmanager
def server(db,ttl,tag):
    port=use_port();base=f"http://127.0.0.1:{port}"
    env=dict(os.environ,EHR_DB_PATH=str(db),EHR_SESSION_TTL=str(ttl),EHR_COOKIE_SECURE="false")
    with (OUT/f"{tag}_server.log").open("w") as log:
        p=subprocess.Popen([sys.executable,"-m","uvicorn","app:app","--host","127.0.0.1","--port",str(port),"--workers","1"],env=env,stdout=log,stderr=subprocess.STDOUT)
        try:
            for _ in range(100):
                try:
                    r=httpx.get(base+"/health",trust_env=False,timeout=.5)
                    if r.status_code==200: break
                except httpx.HTTPError: pass
                time.sleep(.1)
            else: raise RuntimeError("Server not ready")
            yield base
        finally:
            p.terminate();p.wait(timeout=15)
def counts(db):
    with sqlite3.connect(db) as con:
        return {name:con.execute(f"select count(*) from {name}").fetchone()[0] for name in ("users","patients","audit")}
with tempfile.TemporaryDirectory() as td:
    db=pathlib.Path(td)/"synthetic.db"; backup=pathlib.Path(td)/"backup.db"; seed(db,C,A)
    with server(db,900,"stability") as base:
        with client(base) as c:
            home=c.get("/")
            headers=["cache-control","x-content-type-options","x-frame-options","referrer-policy"]
            check("SYS01","system","200 + four security headers",f"{home.status_code}; "+", ".join(headers if all(h in home.headers for h in headers) else list(home.headers)),home.status_code==200 and home.headers.get("cache-control")=="no-store" and home.headers.get("x-content-type-options")=="nosniff" and home.headers.get("x-frame-options")=="DENY" and home.headers.get("referrer-policy")=="no-referrer")
            invalid=c.post("/api/login",json={"username":"","password":""},headers=HEADER)
            check("SYS02","system","422 on empty credentials",str(invalid.status_code),invalid.status_code==422)
            r=login(c,"clinician",C)
            token=c.cookies.get("ehr_session")
            attrs=r.headers.get("set-cookie","").lower()
            check("SYS03","system","HttpOnly + SameSite=Strict + 900s", "present" if all(x in attrs for x in ("httponly","samesite=strict","max-age=900")) else "missing",all(x in attrs for x in ("httponly","samesite=strict","max-age=900")),"Secure deliberately off for local loopback HTTP.")
        prior=counts(db)["audit"]
        def worker(i):
            with client(base,cookies={"ehr_session":token}) as c:
                rr=[]
                for j in range(25):
                    t=time.perf_counter();r=c.get("/api/resources/patients")
                    rr.append((time.perf_counter()-t,r.status_code,len(r.json().get("rows",[]))))
                return rr
        t=time.perf_counter()
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
            runs=list(ex.map(worker,range(4)))
        elapsed=time.perf_counter()-t
        data=[x for run in runs for x in run]; lat=sorted(x[0]*1000 for x in data)
        good=sum(x[1]==200 and x[2]==3 for x in data)
        p95=lat[math.ceil(.95*len(lat))-1]
        performance=dict(requests=len(data),clients=4,good=good,p95_ms=p95,median_ms=statistics.median(lat),elapsed_s=elapsed,throughput_rps=len(data)/elapsed)
        check("SYS04","stability","100/100 reads return 200 + 3 rows",f"{good}/{len(data)}",good==100)
        check("SYS05","performance","p95 <= 2000 ms",f"{p95:.2f} ms",p95<=2000)
        diff=counts(db)["audit"]-prior
        check("SYS06","integrity","100 new audit entries",str(diff),diff==100)
        before=counts(db)
        with sqlite3.connect(db) as src, sqlite3.connect(backup) as dest: src.backup(dest)
        copycounts=counts(backup)
        with sqlite3.connect(backup) as dest: integrity=dest.execute("pragma integrity_check").fetchone()[0]
        check("SYS07","recovery","backup counts match + integrity OK",f"counts {'match' if before==copycounts else 'differ'}; integrity {integrity}",before==copycounts and integrity=="ok")
    with server(db,900,"restart") as base:
        with client(base,cookies={"ehr_session":token}) as c:
            r=c.get("/api/resources/patients")
            check("SYS08","restart","old token 401 after restart",str(r.status_code),r.status_code==401)
            check("SYS09","restart","database counts unchanged",str(counts(db)),counts(db)==before)
            r=login(c,"clinician",C); q=c.get("/api/resources/patients")
            check("SYS10","restart","fresh login + 3 rows",f"{r.status_code}/{q.status_code}; {len(q.json().get('rows',[]))} rows",r.status_code==q.status_code==200 and len(q.json().get("rows",[]))==3)
    with server(backup,900,"restore") as base:
        with client(base) as c:
            r=login(c,"admin",A); q=c.get("/api/resources/audit")
            check("SYS11","recovery","restored backup serves admin audit",f"{r.status_code}/{q.status_code}; {len(q.json().get('rows',[]))} rows",r.status_code==q.status_code==200 and len(q.json().get("rows",[]))>=copycounts["audit"])
    with server(db,900,"acceptance") as base:
        with client(base) as c, client(base) as a:
            r=login(c,"clinician",C); patient=c.get("/api/resources/patients")
            check("ACC01","acceptance","clinician signs in and sees 3 fictional records",f"{r.status_code}/{patient.status_code}; {len(patient.json().get('rows',[]))} rows",r.status_code==patient.status_code==200 and len(patient.json().get("rows",[]))==3)
            denial=c.get("/api/resources/audit"); 
            check("ACC02","acceptance","clinician denied audit with clear message",f"{denial.status_code}: {denial.json().get('detail')}",denial.status_code==403 and denial.json().get("detail")=="Access denied for your assigned role")
            r=login(a,"admin",A); denied=a.get("/api/resources/patients"); aud=a.get("/api/resources/audit")
            events={x["event"] for x in aud.json().get("rows",[])}
            check("ACC03","acceptance","admin can review audit but not patients",f"{r.status_code}/{denied.status_code}/{aud.status_code}; denial logged",r.status_code==aud.status_code==200 and denied.status_code==403 and "access denied" in events)
            captured=c.cookies.get("ehr_session"); signout=c.post("/api/logout",headers=HEADER)
            with client(base,cookies={"ehr_session":captured}) as replay: r=replay.get("/api/resources/patients")
            check("ACC04","acceptance","sign out invalidates prior session",f"{signout.status_code}/{r.status_code}",signout.status_code==200 and r.status_code==401)
    with server(db,2,"expiry") as base:
        with client(base) as c:
            r=login(c,"clinician",C);old=c.cookies.get("ehr_session"); before_expiry=c.get("/api/resources/patients")
            time.sleep(2.2)
            with client(base,cookies={"ehr_session":old}) as replay: expired=replay.get("/api/resources/patients")
            check("SYS12","system","read succeeds before expiry, replay denied after TTL",f"{before_expiry.status_code}/{expired.status_code}",r.status_code==before_expiry.status_code==200 and expired.status_code==401)
    # Destructive fault injection is confined to an independent temporary synthetic database.
    fault=pathlib.Path(td)/"fault.db"; seed(fault,C,A)
    with server(fault,900,"fault") as base:
        with client(base) as c:
            r=login(c,"clinician",C)
            with sqlite3.connect(fault) as con: con.execute("DROP TABLE patients")
            health=c.get("/health"); failed_read=c.get("/api/resources/patients")
            check("SYS13","fault","missing required table produces non-200 readiness",f"health {health.status_code}; read {failed_read.status_code}",health.status_code!=200,"Existing health endpoint is liveness only. Proposed readiness criterion not yet met.")
            with sqlite3.connect(fault) as con:
                last=con.execute("SELECT event FROM audit WHERE name=? ORDER BY rowid DESC LIMIT 1",("clinician",)).fetchone()[0]
            check("SYS14","fault","failed read not logged as completed read",f"read {failed_read.status_code}; last audit '{last}'",failed_read.status_code!=200 and last!="read patients","Existing audit records authorisation/attempt, not completion. Defect documented for future revision.")
result=dict(checks=checks,performance=performance,backup_counts=copycounts)
(OUT/"extended_results.json").write_text(json.dumps(result,indent=2))
print(f"SUMMARY: {sum(c['passed'] for c in checks)}/{len(checks)} passed; {sum(not c['passed'] for c in checks)} failed")
print("CONCURRENT METRICS:",json.dumps(performance))
