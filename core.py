import sqlite3, hashlib, secrets, hmac
from contextlib import closing

class EHR:
    def __init__(self, path):
        self.path = path
        with closing(sqlite3.connect(path)) as db, db:
            db.executescript('''CREATE TABLE IF NOT EXISTS users(name TEXT PRIMARY KEY, salt BLOB, digest BLOB, role TEXT);
            CREATE TABLE IF NOT EXISTS patients(id INTEGER PRIMARY KEY, name TEXT);
            CREATE TABLE IF NOT EXISTS audit(name TEXT, event TEXT, time TEXT DEFAULT CURRENT_TIMESTAMP);
            INSERT OR IGNORE INTO patients VALUES(1,'Demo Patient A');''')
    def add_user(self, name, password, role):
        if role not in ('clinician','admin') or len(password)<12:
            raise ValueError('Invalid account')
        salt=secrets.token_bytes(16)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute('INSERT INTO users VALUES(?,?,?,?)',(name,salt,self.digest(password,salt),role))
    @staticmethod
    def digest(password,salt):
        return hashlib.pbkdf2_hmac('sha256',password.encode(),salt,600000)
    def login(self,name,password):
        with closing(sqlite3.connect(self.path)) as db:
            row=db.execute('SELECT salt,digest,role FROM users WHERE name=?',(name,)).fetchone()
        valid=row is not None and hmac.compare_digest(self.digest(password,row[0]),row[1])
        self.log(name,'login success' if valid else 'login failure')
        return row[2] if valid else None
    def log(self,name,event):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute('INSERT INTO audit(name,event) VALUES(?,?)',(name[:80],event))
    def read(self,name,role,resource):
        required={'patients':'clinician','audit':'admin'}.get(resource)
        if required is None or role != required:
            self.log(name,'access denied')
            raise PermissionError('Access denied')
        self.log(name,'read '+resource)
        with closing(sqlite3.connect(self.path)) as db:
            query={'patients':'SELECT * FROM patients','audit':'SELECT * FROM audit'}[resource]
            return db.execute(query).fetchall()
