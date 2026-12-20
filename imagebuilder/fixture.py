"""Only synthetic rows. Schema follows the pinned OpenList LuCI recipe's legacy data.db."""
import base64
import gzip
import sqlite3
import tempfile
from pathlib import Path


def database():
    with tempfile.TemporaryDirectory() as tmp:
        db = sqlite3.connect(Path(tmp)/'active.db')
        db.executescript("""
            PRAGMA journal_mode=WAL;
            CREATE TABLE x_setting_items (key text PRIMARY KEY, value text, help text, type text,
                options text, "group" integer, flag integer);
            CREATE TABLE x_users (id integer PRIMARY KEY, username text UNIQUE, pwd_hash text,
                pwd_ts integer, salt text, password text, base_path text, role integer, disabled numeric,
                permission integer, otp_secret text, sso_id text, authn text);
            INSERT INTO x_users(id,username,base_path,role,disabled,permission)
                VALUES(81,'migration_fixture','/',0,1,0);
            CREATE TABLE x_storages (id integer PRIMARY KEY, mount_path text UNIQUE, driver text,
                addition text, disabled numeric, status text);
            INSERT INTO x_storages VALUES(81,'/migration-fixture','Local','{}',1,'disabled');
            INSERT INTO x_storages VALUES(82,'/migration-second','Local','{}',1,'disabled');
        """)
        backup = Path(tmp)/'backup.db'
        copy = sqlite3.connect(backup)
        db.backup(copy)
        db.close()
        if copy.execute('PRAGMA integrity_check').fetchone() != ('ok',):
            raise ValueError('Invalid SQLite snapshot')
        copy.close()
        return base64.b64encode(gzip.compress(backup.read_bytes(),mtime=0)).decode()
