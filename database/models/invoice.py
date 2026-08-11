from database.connection import db_session
from .invoice_item import InvoiceItem
import jdatetime


# ستون‌های صریح جدول invoices — ترتیب ثابت برای جلوگیری از شکنندگی SELECT *
_INVOICE_COLUMNS = (
    "id, code, date, customer_id, customer_name, "
    "total_amount, discount, final_amount, description, status, "
    "type, created_at, tax_amount, payment_type, account_id, paid_amount"
)


class Invoice:
    """
    مدل فاکتور - هم برای فاکتور فروش و هم فاکتور خرید استفاده می‌شود.
    مانند بقیهٔ مدل‌ها، فقط از طریق db_session کار می‌کند و از cursor مشترک
    پشتیبانی می‌کند تا وقتی داخل تراکنش بزرگ‌تری صدا زده می‌شود، همه در یک
    Connection/Transaction واحد انجام شوند.
    """

    PREFIX_BY_TYPE = {"sale": "INV", "purchase": "PUR", "sale_return": "RET"}

    def __init__(self, id=None, code="", date="", customer_id=None,
                 customer_name="", total_amount=0, discount=0,
                 final_amount=0, description="", status="draft",
                 type="sale", created_at=None, tax_amount=0,
                 payment_type="cash", account_id=None, paid_amount=0):
        self.id = id
        self.code = code
        self.date = date or jdatetime.date.today().strftime("%Y/%m/%d")
        self.customer_id = customer_id
        self.customer_name = customer_name
        self.total_amount = total_amount
        self.discount = discount
        self.final_amount = final_amount
        self.description = description
        self.status = status
        self.type = type or "sale"
        self.created_at = created_at
        self.tax_amount = tax_amount
        self.payment_type = payment_type or "cash"
        self.account_id = account_id
        self.paid_amount = paid_amount
        self.items = []

    @property
    def person_id(self):
        return self.customer_id

    @person_id.setter
    def person_id(self, value):
        self.customer_id = value

    @property
    def person_name(self):
        return self.customer_name

    @person_name.setter
    def person_name(self, value):
        self.customer_name = value

    @property
    def remaining_amount(self):
        """مبلغ باقی‌مانده (طلب از مشتری یا بدهی به تامین‌کننده)."""
        return max(0, (self.final_amount or 0) - (self.paid_amount or 0))

    def _resolve_year(self):
        """سال شماره فاکتور از تاریخ خود فاکتور (شمسی)؛ در غیر این صورت امروز."""
        raw = (self.date or "").strip()
        if raw:
            # فرمتهای رایج: 1404/05/12 یا 1404-05-12
            part = raw.replace("-", "/").split("/")[0]
            try:
                y = int(part)
                if 1300 <= y <= 1600:
                    return y
            except ValueError:
                pass
        return jdatetime.date.today().year

    def generate_code(self, cursor=None):
        """شماره یکتا: PREFIX-YEAR-#### با قفل در تراکنش فعلی.

        برای جلوگیری از برخورد UNIQUE در ثبت همزمان، caller باید در صورت
        IntegrityError دوباره generate_code را صدا بزند (یا از _save با retry).
        """
        prefix = self.PREFIX_BY_TYPE.get(self.type, "INV")
        year = self._resolve_year()
        pattern = f"{prefix}-{year}-%"

        def _run(c):
            # سریال از روی بزرگ‌ترین شماره همان پیشوند/سال
            c.execute(
                """
                SELECT code FROM invoices
                WHERE code LIKE ?
                ORDER BY CAST(SUBSTR(code, -4) AS INTEGER) DESC
                LIMIT 1
                """,
                (pattern,),
            )
            row = c.fetchone()
            if not row or not row[0]:
                return 1
            last = row[0]
            try:
                return int(str(last)[-4:]) + 1
            except ValueError:
                return 1

        if cursor is not None:
            counter = _run(cursor)
        else:
            with db_session(commit=False) as c:
                counter = _run(c)

        # اگر از 9999 گذشت، رقم بیشتر می‌گیرد
        if counter <= 9999:
            return f"{prefix}-{year}-{counter:04d}"
        return f"{prefix}-{year}-{counter}"

    def _allocate_code(self, cursor, attempts=8):
        """تولید کد یکتا با چند تلاش در صورت برخورد UNIQUE."""
        last_err = None
        for _ in range(attempts):
            code = self.generate_code(cursor=cursor)
            cursor.execute("SELECT 1 FROM invoices WHERE code=? LIMIT 1", (code,))
            if cursor.fetchone() is None:
                return code
            last_err = code
        # آخرین تلاش: timestamp-based suffix
        import time
        prefix = self.PREFIX_BY_TYPE.get(self.type, "INV")
        year = self._resolve_year()
        return f"{prefix}-{year}-{int(time.time()) % 100000:05d}"

    def _save(self, cursor):
        if not self.code:
            self.code = self._allocate_code(cursor)

        if self.id:
            cursor.execute(
                """
                UPDATE invoices
                SET code=?, date=?, customer_id=?, customer_name=?,
                    total_amount=?, discount=?, final_amount=?,
                    description=?, status=?, type=?, tax_amount=?,
                    payment_type=?, account_id=?, paid_amount=?
                WHERE id=?
                """,
                (
                    self.code, self.date, self.customer_id, self.customer_name,
                    self.total_amount, self.discount, self.final_amount,
                    self.description, self.status, self.type, self.tax_amount,
                    self.payment_type, self.account_id, self.paid_amount, self.id,
                ),
            )
        else:
            cursor.execute(
                """
                INSERT INTO invoices (code, date, customer_id, customer_name,
                    total_amount, discount, final_amount, description, status, type,
                    tax_amount, payment_type, account_id, paid_amount)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    self.code, self.date, self.customer_id, self.customer_name,
                    self.total_amount, self.discount, self.final_amount,
                    self.description, self.status, self.type,
                    self.tax_amount, self.payment_type, self.account_id, self.paid_amount,
                ),
            )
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
        """ساخت Invoice از ردیف با ستون‌های صریح (_INVOICE_COLUMNS)."""
        return Invoice(
            id=row[0],
            code=row[1],
            date=row[2],
            customer_id=row[3],
            customer_name=row[4],
            total_amount=row[5] or 0,
            discount=row[6] or 0,
            final_amount=row[7] or 0,
            description=row[8] or "",
            status=row[9] or "draft",
            type=(row[10] if row[10] else "sale"),
            created_at=row[11],
            tax_amount=row[12] or 0,
            payment_type=row[13] or "cash",
            account_id=row[14],
            paid_amount=row[15] or 0,
        )

    @classmethod
    def get_all(cls, type=None, cursor=None):
        def _run(c):
            if type:
                c.execute(
                    f"SELECT {_INVOICE_COLUMNS} FROM invoices WHERE type=? ORDER BY id DESC",
                    (type,),
                )
            else:
                c.execute(
                    f"SELECT {_INVOICE_COLUMNS} FROM invoices ORDER BY id DESC"
                )
            return c.fetchall()

        if cursor is not None:
            rows = _run(cursor)
        else:
            with db_session(commit=False) as c:
                rows = _run(c)
        return [cls._from_row(row) for row in rows]

    @classmethod
    def get_by_code(cls, code, cursor=None):
        def _run(c):
            c.execute(
                f"SELECT {_INVOICE_COLUMNS} FROM invoices WHERE code=?",
                (code,),
            )
            return c.fetchone()

        if cursor is not None:
            row = _run(cursor)
        else:
            with db_session(commit=False) as c:
                row = _run(c)
        return cls._from_row(row) if row else None

    @classmethod
    def get_by_id(cls, id, cursor=None):
        def _run(c):
            c.execute(
                f"SELECT {_INVOICE_COLUMNS} FROM invoices WHERE id=?",
                (id,),
            )
            return c.fetchone()

        if cursor is not None:
            row = _run(cursor)
        else:
            with db_session(commit=False) as c:
                row = _run(c)
        return cls._from_row(row) if row else None

    @classmethod
    def search(cls, keyword, type=None, cursor=None):
        """جستجو در کد فاکتور و نام طرف حساب با SQL."""
        like = f"%{(keyword or '').strip()}%"

        def _run(c):
            if type:
                c.execute(
                    f"""
                    SELECT {_INVOICE_COLUMNS} FROM invoices
                    WHERE type=? AND (code LIKE ? OR customer_name LIKE ?)
                    ORDER BY id DESC
                    """,
                    (type, like, like),
                )
            else:
                c.execute(
                    f"""
                    SELECT {_INVOICE_COLUMNS} FROM invoices
                    WHERE code LIKE ? OR customer_name LIKE ?
                    ORDER BY id DESC
                    """,
                    (like, like),
                )
            return c.fetchall()

        if cursor is not None:
            rows = _run(cursor)
        else:
            with db_session(commit=False) as c:
                rows = _run(c)
        return [cls._from_row(row) for row in rows]

    def delete(self, cursor=None):
        if not self.id:
            return False

        def _run(c):
            c.execute("DELETE FROM invoices WHERE id=?", (self.id,))

        if cursor is not None:
            _run(cursor)
        else:
            with db_session() as c:
                _run(c)
        return True

    def load_items(self, cursor=None):
        self.items = InvoiceItem.get_by_invoice(self.id, cursor=cursor)
        return self.items
