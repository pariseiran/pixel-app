import logging
import jdatetime

from database.connection import db_session
from services.account_service import AccountService
from utils.events import events

logger = logging.getLogger(__name__)


class ChequeService:
    """
    مدیریت چک‌های دریافتی و صادره. از db_session (کانکشن‌منیجر واحد)
    استفاده می‌کند. متد create یک cursor اختیاری می‌پذیرد تا وقتی از
    داخل ثبت فاکتور (تسویه با چک) صدا زده می‌شود، در همان تراکنش مشترک
    فاکتور ثبت شود.
    """

    STATUS_LABELS = {
        "pending": "در انتظار وصول",
        "passed": "وصول شد",
        "bounced": "برگشت خورد",
        "canceled": "لغو شده",
    }
    DIRECTION_LABELS = {"received": "دریافتی (از مشتری)", "issued": "صادره (به تامین‌کننده)"}

    @staticmethod
    def create(direction, person_id, person_name, amount, due_date, cheque_number="",
               bank_name="", account_id=None, invoice_id=None, description="", cursor=None):
        def _run(c):
            c.execute('''
                INSERT INTO cheques (direction, person_id, person_name, account_id, amount,
                    due_date, cheque_number, bank_name, status, invoice_id, description)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?, ?)
            ''', (direction, person_id, person_name, account_id, amount, due_date,
                  cheque_number, bank_name, invoice_id, description))
            return c.lastrowid

        if cursor is not None:
            return _run(cursor)
        with db_session() as c:
            result = _run(c)
        events.cheque_changed.emit()
        return result

    @staticmethod
    def _row_to_dict(row):
        return {
            "id": row[0], "direction": row[1], "person_id": row[2], "person_name": row[3],
            "account_id": row[4], "amount": row[5], "due_date": row[6], "cheque_number": row[7],
            "bank_name": row[8], "status": row[9], "invoice_id": row[10], "description": row[11],
        }

    @staticmethod
    def get_all(direction=None):
        with db_session(commit=False) as c:
            if direction:
                c.execute('''
                    SELECT id, direction, person_id, person_name, account_id, amount, due_date,
                           cheque_number, bank_name, status, invoice_id, description
                    FROM cheques WHERE direction=? ORDER BY due_date ASC, id DESC
                ''', (direction,))
            else:
                c.execute('''
                    SELECT id, direction, person_id, person_name, account_id, amount, due_date,
                           cheque_number, bank_name, status, invoice_id, description
                    FROM cheques ORDER BY due_date ASC, id DESC
                ''')
            rows = c.fetchall()
        return [ChequeService._row_to_dict(r) for r in rows]

    @staticmethod
    def get_by_id(cheque_id):
        with db_session(commit=False) as c:
            c.execute('''
                SELECT id, direction, person_id, person_name, account_id, amount, due_date,
                       cheque_number, bank_name, status, invoice_id, description
                FROM cheques WHERE id=?
            ''', (cheque_id,))
            row = c.fetchone()
        return ChequeService._row_to_dict(row) if row else None

    @staticmethod
    def get_upcoming(days=30):
        """چک‌های سررسید در ۳۰ روز آینده (برای تقویم داشبورد).

        فقط چک‌های pending را از دیتابیس می‌گیرد و در بازهٔ تاریخ فیلتر می‌کند.
        """
        today = jdatetime.date.today()
        end = today + jdatetime.timedelta(days=days)
        start_key = today.strftime("%Y/%m/%d")
        end_key = end.strftime("%Y/%m/%d")

        with db_session(commit=False) as c:
            c.execute(
                """
                SELECT id, direction, person_id, person_name, account_id, amount, due_date,
                       cheque_number, bank_name, status, invoice_id, description
                FROM cheques
                WHERE status='pending' AND due_date >= ? AND due_date <= ?
                ORDER BY due_date ASC, id DESC
                """,
                (start_key, end_key),
            )
            rows = c.fetchall()

        upcoming = {}
        for row in rows:
            cheque = ChequeService._row_to_dict(row)
            key = cheque["due_date"]
            upcoming.setdefault(key, []).append(cheque)
        return upcoming

    @staticmethod
    def update_status(cheque_id, new_status):
        """
        تغییر وضعیت چک.

        - «وصول»: اثر آن روی موجودی حساب مرتبط اعمال و در دفتر حساب ثبت می‌شود.
        - «برگشت خورد»/«لغو»: paid_amount فاکتور مرتبط به همان اندازه کاهش
          می‌یابد تا «مانده» و «مطالبات/بدهی» دوباره درست نشان داده شوند
          (چون پولی که هرگز واقعاً دریافت نشده نباید «پرداخت‌شده» بماند).
        """
        cheque = ChequeService.get_by_id(cheque_id)
        if not cheque:
            return False, "چک پیدا نشد"
        if cheque["status"] != "pending":
            return False, "فقط چک‌های در انتظار وصول قابل تغییر وضعیت هستند"

        with db_session() as c:
            c.execute("UPDATE cheques SET status=? WHERE id=?", (new_status, cheque_id))

            if new_status == "passed" and cheque["account_id"]:
                sign = 1 if cheque["direction"] == "received" else -1
                person_label = "از" if cheque["direction"] == "received" else "به"
                AccountService.record_transaction(
                    cheque["account_id"], sign * cheque["amount"], "cheque_cleared",
                    f"وصول چک {cheque['cheque_number']} {person_label} {cheque['person_name']}",
                    invoice_id=cheque["invoice_id"], cheque_id=cheque["id"], cursor=c,
                )

            if new_status in ("bounced", "canceled") and cheque["invoice_id"]:
                from database.models import Invoice
                invoice = Invoice.get_by_id(cheque["invoice_id"], cursor=c)
                if invoice and invoice.paid_amount:
                    invoice.paid_amount = max(0, invoice.paid_amount - cheque["amount"])
                    invoice.save(cursor=c)

        events.cheque_changed.emit()
        events.account_changed.emit()
        events.invoice_changed.emit()
        return True, "وضعیت چک با موفقیت به‌روزرسانی شد"

    @staticmethod
    def delete(cheque_id):
        cheque = ChequeService.get_by_id(cheque_id)
        if not cheque:
            return False, "چک پیدا نشد"
        if cheque["status"] != "pending":
            return False, "چک وصول‌شده/برگشتی قابل حذف نیست؛ در صورت نیاز لغو کنید"
        with db_session() as c:
            c.execute("DELETE FROM cheques WHERE id=?", (cheque_id,))
        events.cheque_changed.emit()
        return True, "چک با موفقیت حذف شد"
