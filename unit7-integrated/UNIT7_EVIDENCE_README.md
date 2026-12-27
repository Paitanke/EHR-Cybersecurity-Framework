# Unit 7 – EHR security prototype testing evidence

This archive contains the locally tested prototype (fictional data only), original integration harness, additional Unit 7 test harness, and actual evidence. It is not a production EHR and must not be used with identifiable patient data.

## Reproduce

From the EHR_Integrated_System directory, create a Python 3.12 virtual environment and activate it. Install with:

    python -m pip install -r requirements.txt -r requirements-dev.txt

Run:

    python -m unittest -v test_units
    python evaluate.py
    python unit7_extended.py

The HTTP harness uses loopback and temporary SQLite databases. The extended harness creates independent synthetic databases; the controlled dropped-table test affects only a disposable fault database. The extended harness records failures in JSON/log and continues to gather evidence; CI should explicitly fail on unresolved critical criteria rather than relying only on process exit status.

## Recorded run

- Unit component tests: 9/9 passed.
- HTTP integration: 14/14 passed; all 20 login and 150 record timings completed.
- Extended: 16/18 passed, 2 failed. SYS13 readiness and SYS14 audit-outcome semantics are open.
- Scripted API-level acceptance: 4/4 passed (included in extended count).
- Browser launch was attempted with Playwright and the installed Chromium wrapper, but its underlying executable was missing. The original error is retained. These are API and source-level results, not browser screenshots.
- Unit 7 metrics: sequential record p95 5.50 ms; login p95 176.35 ms; 4-client shared-session 100/100 read p95 12.22 ms. These short loopback samples are not clinical workload benchmarks.

The unit7_evidence folder contains fresh logs, JSON, generated log/code evidence images and measured chart. The evidence folder contains Unit 7 API examples, raw latency CSV and metrics JSON plus prior Unit 6 source images and logs (where filenames were not overwritten). The original Unit 6 evidence is separately retained in the previous Unit 6 archive. The application source files are unchanged from that archive; unit7_extended.py is an additional test harness. None of the new integration or testing files has been published to the GitHub repository.

For the browser walkthrough, see README.md and ensure a compatible working Chromium binary is available before executing evaluate.py --browser. The ZIP contains no real patient data or persistent database.
