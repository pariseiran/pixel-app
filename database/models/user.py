import hashlib
import os

from database.connection import db_session


def _hash_password(password: str, salt: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000).hex()


class User:
    """مدل کاربر - از طریق db_session (کانکشن‌منیجر واحد) با دیتابیس کار می‌کند."""

    def __init__(self, id=None, username="", password_hash="", salt="",
                 role="user", is_active=1, created_at=None):
        self.id = id
        self.username = username
        self.password_hash = password_hash
        self.salt = salt
        self.role = role
        self.is_active = is_active
        self.created_at = created_at

    def set_password(self, raw_password: str):
        self.salt = os.urandom(16).hex()
        self.password_hash = _hash_password(raw_password, self.salt)

    def check_password(self, raw_password: str) -> bool:
        if not self.salt:
            return False
        return _hash_password(raw_password, self.salt) == self.password_hash

    def save(self, cursor=None):
        def _run(c):
            if self.id:
                c.execute('''
                    UPDATE users
                    SET username=?, password_hash=?, salt=?, role=?, is_active=?
                    WHERE id=?
                ''', (self.username, self.password_hash, self.salt, self.role,
                      self.is_active, self.id))
            else:
                c.execute('''
                    INSERT INTO users (username, password_hash, salt, role, is_active)
                    VALUES (?, ?, ?, ?, ?)
                ''', (self.username, self.password_hash, self.salt, self.role, self.is_active))
                self.id = c.lastrowid

        if cursor is not None:
            _run(cursor)
        else:
            with db_session() as c:
                _run(c)
        return self.id

    def delete(self, cursor=None):
        if not self.id:
            return False

        def _run(c):
            c.execute('DELETE FROM users WHERE id=?', (self.id,))

        if cursor is not None:
            _run(cursor)
        else:
            with db_session() as c:
                _run(c)
        return True

    @staticmethod
    def _from_row(row):
        return User(id=row[0], username=row[1], password_hash=row[2], salt=row[3],
                     role=row[4], is_active=row[5], created_at=row[6])

    @classmethod
    def get_all(cls, cursor=None):
        if cursor is not None:
            cursor.execute('SELECT * FROM users ORDER BY id')
            rows = cursor.fetchall()
        else:
            with db_session(commit=False) as c:
                c.execute('SELECT * FROM users ORDER BY id')
                rows = c.fetchall()
        return [cls._from_row(r) for r in rows]

    @classmethod
    def get_by_id(cls, user_id, cursor=None):
        if cursor is not None:
            cursor.execute('SELECT * FROM users WHERE id=?', (user_id,))
            row = cursor.fetchone()
        else:
            with db_session(commit=False) as c:
                c.execute('SELECT * FROM users WHERE id=?', (user_id,))
                row = c.fetchone()
        return cls._from_row(row) if row else None

    @classmethod
    def get_by_username(cls, username, cursor=None):
        if cursor is not None:
            cursor.execute('SELECT * FROM users WHERE username=?', (username,))
            row = cursor.fetchone()
        else:
            with db_session(commit=False) as c:
                c.execute('SELECT * FROM users WHERE username=?', (username,))
                row = c.fetchone()
        return cls._from_row(row) if row else None

    @classmethod
    def count(cls, cursor=None):
        if cursor is not None:
            cursor.execute('SELECT COUNT(*) FROM users')
            return cursor.fetchone()[0]
        with db_session(commit=False) as c:
            c.execute('SELECT COUNT(*) FROM users')
            return c.fetchone()[0]
