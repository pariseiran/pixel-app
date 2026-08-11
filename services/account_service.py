import logging

from database.connection import db_session
from utils.events import events

logger = logging.getLogger(__name__)


class AccountService:
    """
    مدیریت حساب‌های نقدی/بانکی فروشگاه. مانند مدل‌ها، از db_session
    (کانکشن‌منیجر واحد) استفاده می‌کند و توابع مالی حساس (record_transaction)
    یک cursor اختیاری می‌پذیرند تا بتوانند بخشی از یک تراکنش بزرگ‌تر
    (مثلاً تسویهٔ فاکتور) باشند - همان چیزی که نبودش باعث می‌شد موجودی
    حساب و وضعیت فاکتور از هم عقب بیفتند.
    """

    TYPE_LABELS = {"cash": "صندوق نقدی", "bank": "حساب بانکی", "other": "سایر"}

    @staticmethod
    def get_all(cursor=None):
        def _run(c):
            c.execute("SELECT id, name, type, balance, description FROM accounts ORDER BY id")
            return c.fetchall()

        rows = _run(cursor) if cursor is not None else None
        if rows is None:
            with db_session(commit=False) as c:
                rows = _run(c)
        return [
            {"id": r[0], "name": r[1], "type": r[2], "balance": r[3], "description": r[4]}
            for r in rows
        ]

    @staticmethod
    def get_by_id(account_id, cursor=None):
        if not account_id:
            return None

        def _run(c):
            c.execute("SELECT id, name, type, balance, description FROM accounts WHERE id=?", (account_id,))
            return c.fetchone()

        if cursor is not None:
            row = _run(cursor)
        else:
            with db_session(commit=False) as c:
                row = _run(c)
        if not row:
            return None
        return {"id": row[0], "name": row[1], "type": row[2], "balance": row[3], "description": row[4]}

    @staticmethod
    def create(name, type="cash", initial_balance=0, description="", cursor=None):
        def _run(c):
            c.execute('''
                INSERT INTO accounts (name, type, balance, description)
                VALUES (?, ?, ?, ?)
            ''', (name, type, initial_balance, description))
            return c.lastrowid

        if cursor is not None:
            return _run(cursor)
        with db_session() as c:
            result = _run(c)
        events.account_changed.emit()
        return result

    @staticmethod
    def update(account_id, name=None, type=None, description=None, balance=None):
        """
        ویرایش اطلاعات حساب. توجه: اگر balance داده شود، به‌جای بازنویسی
        مستقیم موجودی (که سابقهٔ مالی را از بین می‌برد)، تفاوت آن با
        موجودی فعلی به‌عنوان یک «اصلاحیهٔ دستی» در دفتر حساب ثبت می‌شود.
        """
        account = AccountService.get_by_id(account_id)
        if not account:
            return False

        with db_session() as c:
            c.execute('''
                UPDATE accounts SET name=?, type=?, description=? WHERE id=?
            ''', (
                name if name is not None else account["name"],
                type if type is not None else account["type"],
                description if description is not None else account["description"],
                account_id,
            ))

        if balance is not None and balance != account["balance"]:
            delta = balance - account["balance"]
            AccountService.record_transaction(
                account_id, delta, "manual_adjustment",
                f"اصلاح دستی موجودی از {account['balance']} به {balance} تومان"
            )
        events.account_changed.emit()
        return True

    @staticmethod
    def record_transaction(account_id, amount, type, description="", invoice_id=None, cheque_id=None, cursor=None):
        """
        اصل بنیادین حسابداری: موجودی حساب هرگز نباید بدون سند/تراکنش
        تغییر کند. این تابع تنها راه مجاز برای تغییر موجودی هر حساب در کل
        برنامه است. اگر cursor داده شود (مثلاً هنگام تسویهٔ فاکتور)، در
        همان تراکنش مشترک اجرا می‌شود تا اگر بقیهٔ فاکتور شکست خورد،
        موجودی حساب هم rollback شود (نه این‌که یکی commit شود و دیگری نه).
        """
        if not account_id or amount == 0:
            return None

        def _run(c):
            c.execute("SELECT balance FROM accounts WHERE id=?", (account_id,))
            row = c.fetchone()
            if not row:
                return None
            new_balance = row[0] + amount
            c.execute("UPDATE accounts SET balance=? WHERE id=?", (new_balance, account_id))
            c.execute('''
                INSERT INTO account_transactions
                    (account_id, amount, balance_after, type, description, invoice_id, cheque_id)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (account_id, amount, new_balance, type, description, invoice_id, cheque_id))
            return new_balance

        if cursor is not None:
            return _run(cursor)
        with db_session() as c:
            result = _run(c)
        events.account_changed.emit()
        return result

    @staticmethod
    def adjust_balance(account_id, delta, cursor=None):
        """نگه‌داشته‌شده برای سازگاری با کد قدیمی؛ از record_transaction عبور می‌کند."""
        return AccountService.record_transaction(account_id, delta, "adjustment", "", cursor=cursor)

    @staticmethod
    def get_ledger(account_id, limit=200):
        with db_session(commit=False) as c:
            c.execute('''
                SELECT id, amount, balance_after, type, description, invoice_id, cheque_id, created_at
                FROM account_transactions
                WHERE account_id=?
                ORDER BY id DESC
                LIMIT ?
            ''', (account_id, limit))
            rows = c.fetchall()
        return [
            {
                "id": r[0], "amount": r[1], "balance_after": r[2], "type": r[3],
                "description": r[4], "invoice_id": r[5], "cheque_id": r[6], "created_at": r[7],
            }
            for r in rows
        ]

    @staticmethod
    def delete(account_id):
        with db_session(commit=False) as c:
            c.execute("SELECT COUNT(*) FROM invoices WHERE account_id=?", (account_id,))
            used_in_invoices = c.fetchone()[0]
            c.execute("SELECT COUNT(*) FROM cheques WHERE account_id=?", (account_id,))
            used_in_cheques = c.fetchone()[0]
            c.execute("SELECT COUNT(*) FROM account_transactions WHERE account_id=?", (account_id,))
            used_in_ledger = c.fetchone()[0]

        if used_in_invoices or used_in_cheques or used_in_ledger:
            return False, "این حساب دارای گردش مالی (فاکتور، چک یا تراکنش) است و برای حفظ سوابق حسابداری قابل حذف نیست."

        with db_session() as c:
            c.execute("DELETE FROM accounts WHERE id=?", (account_id,))
        events.account_changed.emit()
        return True, "حساب با موفقیت حذف شد."
