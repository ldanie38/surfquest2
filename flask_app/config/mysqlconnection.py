import os
import pymysql.cursors
from urllib.parse import urlparse

db = 'project'

class MySQLConnection:
    def __init__(self, db):
        # Prefer the managed database URL in production; use explicit environment
        # settings for local development. Never keep credentials in source code.
        db_url = os.environ.get('JAWSDB_URL')
        if db_url:
            url = urlparse(db_url)
            if url.scheme not in ("mysql", "mysql2", "mysql+pymysql"):
                raise RuntimeError("The configured database URL must use MySQL.")
            if not all((url.hostname, url.username, url.password, url.path.strip("/"))):
                raise RuntimeError("The configured database URL is incomplete.")
            connection_config = {
                'host': url.hostname,
                'user': url.username,
                'password': url.password,
                'db': url.path.lstrip('/'),
                'charset': 'utf8mb4',
                'cursorclass': pymysql.cursors.DictCursor,
                'autocommit': False,
                'port': url.port or 3306
            }
        else:
            required = ("DB_HOST", "DB_USER", "DB_PASSWORD", "DB_NAME")
            missing = [name for name in required if not os.environ.get(name)]
            if missing:
                raise RuntimeError(
                    "Database settings are missing: " + ", ".join(missing)
                )
            connection_config = {
                'host': os.environ['DB_HOST'],
                'user': os.environ['DB_USER'],
                'password': os.environ['DB_PASSWORD'],
                'db': os.environ['DB_NAME'],
                'charset': 'utf8mb4',
                'cursorclass': pymysql.cursors.DictCursor,
                'autocommit': False
            }
        self.connection = pymysql.connect(**connection_config)

    def query_db(self, query: str, data: dict = None):
        with self.connection.cursor() as cursor:
            try:
                cursor.execute(query, data)
                if cursor.description is not None:
                    return cursor.fetchall()
                self.connection.commit()
                return cursor.lastrowid or True
            except Exception:
                self.connection.rollback()
                raise
            finally:
                self.connection.close()

def connectToMySQL(db):
    return MySQLConnection(db)

