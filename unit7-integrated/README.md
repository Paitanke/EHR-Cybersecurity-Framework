# EHR Cybersecurity Framework — integrated local demonstration

This builds from the existing core repository (v0.2.0) and adds a same-origin HTML/JavaScript UI, FastAPI endpoints, server-side sessions, synthetic seeding, tests and benchmark tools. It is a teaching prototype, not a clinical system. Never enter real patient information. This integrated revision is local and has not been pushed to GitHub.

## Windows Git Bash / Linux / macOS
Use Python 3.12, then in the extracted project folder:

```bash
python -m venv .venv
source .venv/Scripts/activate     # Windows Git Bash
# source .venv/bin/activate      # Linux/macOS instead
python -m pip install -r requirements.txt
export EHR_DB_PATH=data/ehr.db
export EHR_SESSION_TTL=900
export EHR_COOKIE_SECURE=false   # loopback HTTP ONLY
read -s -p 'Choose clinician demo password (12+ characters): ' EHR_CLINICIAN_PASSWORD; echo
export EHR_CLINICIAN_PASSWORD
read -s -p 'Choose admin demo password (12+ characters): ' EHR_ADMIN_PASSWORD; echo
export EHR_ADMIN_PASSWORD
python seed.py
unset EHR_CLINICIAN_PASSWORD EHR_ADMIN_PASSWORD
python -m uvicorn app:app --host 127.0.0.1 --port 8000 --workers 1
```

Open http://127.0.0.1:8000 in your own browser. Sign in as clinician, open Patient records (allowed), then Audit events (denied). Sign out; sign in as admin, open Patient records (denied), then Audit events (allowed); sign out. Take actual browser screenshots of each state; do not display passwords. The seeder never changes existing accounts. Use a new synthetic DB file if you need to initialise new passwords.

## Reproduce measurements
```bash
python -m pip install -r requirements-dev.txt
python -m unittest -v test_units
python evaluate.py
# Optional automated browser evidence (actual installed Chromium required):
python -m playwright install chromium
python evaluate.py --browser
```
The script creates a temporary synthetic database and binds a subprocess to loopback port 8765. Benchmark results overwrite evidence/metrics.json and latencies.csv. Take a copy of original evidence before rerunning. An optional CHROMIUM_PATH can identify an installed Chromium executable. Browser execution was unavailable in the report workspace; API tests and unit tests were run. No external services or real credentials required. The test-only fixture passwords are not deployment secrets.

## Proposed container deployment (not exercised)
```bash
docker build -t ehr-demo:0.3.0 .
docker volume create ehr-data
# Prompt and export the two demo secrets as above.
docker run --rm -e EHR_CLINICIAN_PASSWORD -e EHR_ADMIN_PASSWORD -v ehr-data:/data ehr-demo:0.3.0 python seed.py
unset EHR_CLINICIAN_PASSWORD EHR_ADMIN_PASSWORD
docker run --rm -p 127.0.0.1:8000:8000 -v ehr-data:/data -e EHR_COOKIE_SECURE=false ehr-demo:0.3.0
```
This is local only. For controlled HTTPS staging, use a maintained reverse proxy, restrict access, configure EHR_COOKIE_SECURE=true, secure the volume and secrets, use health checks and a single worker. The health endpoint is a liveness check, not a DB readiness guarantee. No production deployment, TLS configuration, MFA, encryption at rest, durable session store, tamper-evident audit or disaster recovery was verified.

## Evidence
Raw evaluation.log, unit.log, api_examples.json, latencies.csv, metrics.json, served_home.html, server.log and initial/browser failure logs are included. PNGs are generated from actual source/output and chart from measured data, not fabricated browser screenshots. 
