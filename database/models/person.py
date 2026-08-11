from database.connection import db_session


class Person:
    def __init__(self, id=None, name="", phone="", email="", address="", type="customer",
                 created_at=None, account_id=None):
        self.id = id
        self.name = name
        self.phone = phone
        self.email = email
        self.address = address
        self.type = type
        self.created_at = created_at
        self.account_id = account_id  # حساب پیش‌فرض (اختیاری)

    def _save(self, cursor):
        if self.id:
            cursor.execute('SELECT id FROM persons WHERE id=?', (self.id,))
            exists = cursor.fetchone()
            if exists:
                cursor.execute('''
                    UPDATE persons
                    SET name=?, phone=?, email=?, address=?, type=?, account_id=?
                    WHERE id=?
                ''', (self.name, self.phone, self.email, self.address, self.type,
                      self.account_id, self.id))
            else:
                cursor.execute('''
                    INSERT INTO persons (id, name, phone, email, address, type, account_id)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                ''', (self.id, self.name, self.phone, self.email, self.address, self.type,
                      self.account_id))
        else:
            cursor.execute('''
                INSERT INTO persons (name, phone, email, address, type, account_id)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (self.name, self.phone, self.email, self.address, self.type, self.account_id))
            self.id = cursor.lastrowid

    def save(self, cursor=None):
        if cursor is not None:
            self._save(cursor)
            return self.id
        with db_session() as c:
            self._save(c)
        return self.id

    @staticmethod
    def _from_row(row):
        return Person(
            id=row[0], name=row[1], phone=row[2], email=row[3],
            address=row[4], type=(row[5] if row[5] is not None else 'customer'),
            created_at=row[6], account_id=row[7] if len(row) > 7 else None,
        )

    @classmethod
    def get_all(cls, cursor=None):
        if cursor is not None:
            cursor.execute('SELECT * FROM persons ORDER BY id')
            rows = cursor.fetchall()
        else:
            with db_session(commit=False) as c:
                c.execute('SELECT * FROM persons ORDER BY id')
                rows = c.fetchall()
        return [cls._from_row(row) for row in rows]

    @classmethod
    def get_by_id(cls, id, cursor=None):
        if cursor is not None:
            cursor.execute('SELECT * FROM persons WHERE id=?', (id,))
            row = cursor.fetchone()
        else:
            with db_session(commit=False) as c:
                c.execute('SELECT * FROM persons WHERE id=?', (id,))
                row = c.fetchone()
        return cls._from_row(row) if row else None

    @classmethod
    def get_next_id(cls, cursor=None):
        def _run(c):
            c.execute('SELECT id FROM persons ORDER BY id')
            return [row[0] for row in c.fetchall()]

        existing_ids = _run(cursor) if cursor is not None else None
        if existing_ids is None:
            with db_session(commit=False) as c:
                existing_ids = _run(c)

        next_id = 1
        while next_id in existing_ids:
            next_id += 1
        return next_id

    def delete(self, cursor=None):
        if not self.id:
            return False

        def _run(c):
            c.execute('DELETE FROM persons WHERE id=?', (self.id,))

        if cursor is not None:
            _run(cursor)
        else:
            with db_session() as c:
                _run(c)
        return True
