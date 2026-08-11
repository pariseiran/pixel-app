from database.connection import db_session
from services.product_service import ProductService


class ReportService:
    """سرویس گزارشات - از db_session (کانکشن‌منیجر واحد) استفاده می‌کند."""

    @staticmethod
    def top_selling_products(limit=10):
        with db_session(commit=False) as c:
            c.execute('''
                SELECT ii.product_id, ii.product_name,
                       SUM(ii.quantity) AS total_qty,
                       SUM(ii.total_price) AS total_amount
                FROM invoice_items ii
                JOIN invoices i ON i.id = ii.invoice_id
                WHERE i.type = 'sale'
                GROUP BY ii.product_id, ii.product_name
                ORDER BY total_qty DESC
                LIMIT ?
            ''', (limit,))
            rows = c.fetchall()
        return [
            {"product_id": r[0], "product_name": r[1], "total_qty": r[2], "total_amount": r[3]}
            for r in rows
        ]

    @staticmethod
    def low_stock_products():
        return ProductService.get_low_stock()

    @staticmethod
    def sales_by_status():
        return ReportService._invoice_totals_by_status('sale')

    @staticmethod
    def purchases_by_status():
        return ReportService._invoice_totals_by_status('purchase')

    @staticmethod
    def _invoice_totals_by_status(invoice_type):
        with db_session(commit=False) as c:
            c.execute('''
                SELECT status, COUNT(*), COALESCE(SUM(final_amount), 0)
                FROM invoices
                WHERE type=?
                GROUP BY status
            ''', (invoice_type,))
            rows = c.fetchall()
        return [{"status": r[0], "count": r[1], "total": r[2]} for r in rows]

    @staticmethod
    def top_customers(limit=10):
        with db_session(commit=False) as c:
            c.execute('''
                SELECT customer_name, COUNT(*) AS invoice_count, COALESCE(SUM(final_amount), 0) AS total
                FROM invoices
                WHERE type='sale' AND status='final'
                GROUP BY customer_name
                ORDER BY total DESC
                LIMIT ?
            ''', (limit,))
            rows = c.fetchall()
        return [{"name": r[0], "invoice_count": r[1], "total": r[2]} for r in rows]

    @staticmethod
    def daily_sales(date_str=None):
        """فروش نهایی یک روز (تاریخ شمسی YYYY/MM/DD)."""
        import jdatetime
        if not date_str:
            date_str = jdatetime.date.today().strftime("%Y/%m/%d")
        with db_session(commit=False) as c:
            c.execute(
                """
                SELECT code, customer_name, final_amount, paid_amount,
                       (final_amount - paid_amount) AS remaining, payment_type
                FROM invoices
                WHERE type='sale' AND status='final' AND date=?
                ORDER BY id DESC
                """,
                (date_str,),
            )
            rows = c.fetchall()
            c.execute(
                """
                SELECT COUNT(*), COALESCE(SUM(final_amount),0), COALESCE(SUM(paid_amount),0)
                FROM invoices
                WHERE type='sale' AND status='final' AND date=?
                """,
                (date_str,),
            )
            summary = c.fetchone()
        items = [
            {
                "code": r[0],
                "customer_name": r[1],
                "final_amount": r[2],
                "paid_amount": r[3],
                "remaining": r[4],
                "payment_type": r[5],
            }
            for r in rows
        ]
        return {
            "date": date_str,
            "count": summary[0] if summary else 0,
            "total": summary[1] if summary else 0,
            "paid": summary[2] if summary else 0,
            "items": items,
        }

    @staticmethod
    def debtors(limit=50):
        """مشتریانی که از فاکتور فروش مانده دارند.

        فاکتورهای لغوشده کنار گذاشته می‌شوند. پیش‌نویس و نهایی هر دو
        حساب می‌شوند تا اگر فاکتور هنوز نهایی نشده باشد هم در گزارش بیاید.
        """
        with db_session(commit=False) as c:
            c.execute(
                """
                SELECT customer_id, customer_name,
                       COALESCE(SUM(
                         CASE
                           WHEN type='sale' THEN (final_amount - COALESCE(paid_amount,0))
                           WHEN type='sale_return' THEN -(final_amount - COALESCE(paid_amount,0))
                           ELSE 0
                         END
                       ), 0) AS debt,
                       SUM(CASE WHEN type='sale' THEN 1 ELSE 0 END) AS inv_count
                FROM invoices
                WHERE type IN ('sale','sale_return')
                  AND IFNULL(status, 'draft') != 'canceled'
                GROUP BY customer_id, customer_name
                HAVING debt > 0
                ORDER BY debt DESC
                LIMIT ?
                """,
                (limit,),
            )
            rows = c.fetchall()
        return [
            {
                "customer_id": r[0],
                "name": r[1],
                "debt": r[2],
                "invoice_count": r[3],
            }
            for r in rows
        ]
