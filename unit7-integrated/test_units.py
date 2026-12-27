import tempfile, unittest
from pathlib import Path
from core import EHR

class CoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.ehr = EHR(Path(self.tmp.name)/"test.db")
        self.ehr.add_user("clinician","synthetic-clinician","clinician")
        self.ehr.add_user("admin","synthetic-admin","admin")
    def test_valid_login(self):
        self.assertEqual(self.ehr.login("clinician","synthetic-clinician"),"clinician")
    def test_wrong_password(self):
        self.assertIsNone(self.ehr.login("clinician","wrong"))
    def test_unknown_user(self):
        self.assertIsNone(self.ehr.login("unknown","wrong"))
    def test_allowed_read(self):
        self.assertEqual(self.ehr.read("clinician","clinician","patients"),[(1,"Demo Patient A")])
    def test_admin_denied(self):
        with self.assertRaises(PermissionError): self.ehr.read("admin","admin","patients")
    def test_clinician_denied(self):
        with self.assertRaises(PermissionError): self.ehr.read("clinician","clinician","audit")
    def test_unknown_resource(self):
        with self.assertRaises(PermissionError): self.ehr.read("unknown",None,"unknown")
    def test_audit(self):
        self.ehr.login("clinician","wrong")
        self.assertTrue(any(r[1]=="login failure" for r in self.ehr.read("admin","admin","audit")))
    def test_salted_hash(self):
        self.assertNotEqual(EHR.digest("same",b"a"*16), EHR.digest("same",b"b"*16))

if __name__ == "__main__":
    unittest.main(verbosity=2)
