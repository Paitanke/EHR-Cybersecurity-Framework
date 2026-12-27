"""Initialise only fictional records and two named accounts; never use real data."""
import os, sqlite3
from pathlib import Path
from core import EHR

def seed(path, clinician_password, admin_password):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    store = EHR(path)
    for name, password, role in [("clinician", clinician_password, "clinician"),
                                 ("admin", admin_password, "admin")]:
        with sqlite3.connect(path) as db:
            found = db.execute("SELECT 1 FROM users WHERE name=?", (name,)).fetchone()
        if not found:
            store.add_user(name, password, role)
    with sqlite3.connect(path) as db:
        db.executemany("INSERT OR IGNORE INTO patients VALUES (?,?)",
                       [(2, "Demo Patient B"), (3, "Demo Patient C")])
    print("Synthetic database initialised; existing accounts unchanged.")

if __name__ == "__main__":
    seed(os.getenv("EHR_DB_PATH", "data/ehr.db"),
         os.environ["EHR_CLINICIAN_PASSWORD"], os.environ["EHR_ADMIN_PASSWORD"])
