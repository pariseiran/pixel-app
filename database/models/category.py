from database.connection import db_session


class DuplicateCategoryError(Exception):
    """وقتی نام دسته‌بندی تکراری باشد، به‌جای کرش کردن برنامه این خطای
    خوانا برمی‌گردد تا در UI با یک پیام مناسب نمایش داده شود."""
    pass


class Category:
    """
    مدیریت دیتابیس این مدل: هیچ متدی مستقیماً sqlite3.connect صدا نمی‌زند.
    همه چیز از طریق db_session (Context Manager واحد در database/connection.py)
    انجام می‌شود که همیشه commit/rollback درست و بستن قطعی اتصال را تضمین
    می‌کند. متد save/delete یک پارامتر اختیاری cursor هم می‌پذیرند تا وقتی
    بخشی از یک تراکنش بزرگ‌تر (مثلاً ثبت فاکتور) هستند، از همان اتصال/
    تراکنش مشترک استفاده کنند - نه یک Connection جدا که باعث قفل‌شدن یا
    ناهم‌زمانی داده می‌شد.
    """

    def __init__(self, id=None, name="", created_at=None):
        self.id = id
        self.name = name
        self.created_at = created_at

    def _save(self, cursor):
        try:
            if self.id:
                cursor.execute('SELECT id FROM categories WHERE id=?', (self.id,))
                exists = cursor.fetchone()
                if exists:
                    cursor.execute('UPDATE categories SET name=? WHERE id=?', (self.name, self.id))
                else:
                    cursor.execute('INSERT INTO categories (id, name) VALUES (?, ?)', (self.id, self.name))
            else:
                cursor.execute('INSERT INTO categories (name) VALUES (?)', (self.name,))
                self.id = cursor.lastrowid
        except Exception as e:
            if 'UNIQUE' in str(e).upper():
                raise DuplicateCategoryError(f"دسته‌بندی «{self.name}» قبلاً ثبت شده است.")
            raise

    def save(self, cursor=None):
        if cursor is not None:
            self._save(cursor)
            return self.id
        with db_session() as c:
            self._save(c)
        return self.id

    @classmethod
    def get_all(cls, cursor=None):
        def _run(c):
            c.execute('SELECT * FROM categories ORDER BY name')
            return c.fetchall()

        rows = _run(cursor) if cursor is not None else None
        if rows is None:
            with db_session(commit=False) as c:
                rows = _run(c)
        return [cls(id=row[0], name=row[1], created_at=row[2]) for row in rows]

    @classmethod
    def get_by_id(cls, id, cursor=None):
        def _run(c):
            c.execute('SELECT * FROM categories WHERE id=?', (id,))
            return c.fetchone()

        if cursor is not None:
            row = _run(cursor)
        else:
            with db_session(commit=False) as c:
                row = _run(c)
        if row:
            return cls(id=row[0], name=row[1], created_at=row[2])
        return None

    def delete(self, cursor=None):
        if not self.id:
            return False

        def _run(c):
            c.execute('DELETE FROM categories WHERE id=?', (self.id,))

        if cursor is not None:
            _run(cursor)
        else:
            with db_session() as c:
                _run(c)
        return True
