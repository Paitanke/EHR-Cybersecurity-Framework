import pytest
from core import EHR
@pytest.fixture
def ehr(tmp_path):
    e=EHR(tmp_path/'test.db'); e.add_user('clinician','demo-password-123','clinician'); e.add_user('admin','demo-password-456','admin'); return e

def test_valid_login(ehr): assert ehr.login('clinician','demo-password-123')=='clinician'
def test_invalid_login(ehr): assert ehr.login('clinician','wrong') is None
def test_unknown_user(ehr): assert ehr.login('unknown','wrong') is None
def test_clinician_records(ehr): assert ehr.read('clinician','clinician','patients')==[(1,'Demo Patient A')]
def test_admin_denied(ehr):
    with pytest.raises(PermissionError): ehr.read('admin','admin','patients')
def test_clinician_denied(ehr):
    with pytest.raises(PermissionError): ehr.read('clinician','clinician','audit')
def test_unknown_resource(ehr):
    with pytest.raises(PermissionError): ehr.read('unknown',None,'unknown')
def test_audit(ehr):
    ehr.login('clinician','wrong'); assert any(r[1]=='login failure' for r in ehr.read('admin','admin','audit'))
def test_salted_hash(): assert EHR.digest('same',b'a'*16)!=EHR.digest('same',b'b'*16)
