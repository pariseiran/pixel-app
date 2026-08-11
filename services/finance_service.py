from database.connection import db_session


class FinanceService:
    """سرویس مالی - از db_session (کانکشن‌منیجر واحد) استفاده می‌کند."""

    @staticmethod
    def _sum(query, params=()):
        with db_session(commit=False) as c:
            c.execute(query, params)
            row = c.fetchone()
        return row[0] or 0

    @staticmethod
    def get_total_sales(final_only=True):
        """فروش خالص = فروش − برگشت از فروش."""
        query = """
            SELECT COALESCE(SUM(
                CASE
                    WHEN type='sale' THEN final_amount
                    WHEN type='sale_return' THEN -final_amount
                    ELSE 0
                END
            ), 0)
            FROM invoices
            WHERE type IN ('sale', 'sale_return')
        """
        if final_only:
            query += " AND status='final'"
        return FinanceService._sum(query)

    @staticmethod
    def get_total_purchases(final_only=True):
        query = "SELECT COALESCE(SUM(final_amount), 0) FROM invoices WHERE type='purchase'"
        if final_only:
            query += " AND status='final'"
        return FinanceService._sum(query)

    @staticmethod
    def get_profit(final_only=True):
        """شاخص سادهٔ جریان (فروش خالص منهای خرید) — نه سود حسابداری کامل."""
        return FinanceService.get_total_sales(final_only) - FinanceService.get_total_purchases(final_only)

    @staticmethod
    def get_gross_profit(final_only=True):
        """سود ناخالص: (فروش − بهای تمام‌شده) منهای اثر برگشت."""
        query = """
            SELECT COALESCE(SUM(
                CASE
                    WHEN i.type = 'sale' THEN (ii.unit_price - ii.cost_price) * ii.quantity
                    WHEN i.type = 'sale_return' THEN -((ii.unit_price - ii.cost_price) * ii.quantity)
                    ELSE 0
                END
            ), 0)
            FROM invoice_items ii
            JOIN invoices i ON i.id = ii.invoice_id
            WHERE i.type IN ('sale', 'sale_return')
        """
        if final_only:
            query += " AND i.status = 'final'"
        return FinanceService._sum(query)

    @staticmethod
    def get_receivables():
        """مطالبات از مشتریان = مانده فروش − اثر برگشت از فروش."""
        return FinanceService._sum("""
            SELECT COALESCE(SUM(
                CASE
                    WHEN type='sale' THEN (final_amount - COALESCE(paid_amount, 0))
                    WHEN type='sale_return' THEN -(final_amount - COALESCE(paid_amount, 0))
                    ELSE 0
                END
            ), 0)
            FROM invoices
            WHERE type IN ('sale', 'sale_return')
              AND IFNULL(status, 'draft') != 'canceled'
        """)

    @staticmethod
    def get_payables():
        """بدهی به تامین‌کنندگان."""
        return FinanceService._sum("""
            SELECT COALESCE(SUM(final_amount - COALESCE(paid_amount, 0)), 0)
            FROM invoices
            WHERE type='purchase'
              AND IFNULL(status, 'draft') != 'canceled'
        """)

    @staticmethod
    def get_total_account_balance():
        return FinanceService._sum("SELECT COALESCE(SUM(balance), 0) FROM accounts")

    @staticmethod
    def get_recent_transactions(limit=10):
        with db_session(commit=False) as c:
            c.execute("""
                SELECT code, date, customer_name, final_amount, type, status, payment_type, paid_amount
                FROM invoices
                ORDER BY id DESC
                LIMIT ?
            """, (limit,))
            rows = c.fetchall()

        result = []
        for code, date, person_name, amount, inv_type, status, payment_type, paid_amount in rows:
            result.append({
                "code": code,
                "date": date,
                "person_name": person_name,
                "amount": amount,
                "type": inv_type,
                "status": status,
                "payment_type": payment_type,
                "paid_amount": paid_amount,
            })
        return result

    @staticmethod
    def get_person_balance(person_id, as_supplier=False):
        """مانده طرف حساب.

        مشتری: مانده فروش − اثر برگشت فروش
        تامین‌کننده: مانده فاکتورهای خرید
        """
        if not person_id:
            return 0
        if as_supplier:
            return FinanceService._sum(
                "SELECT COALESCE(SUM(final_amount - COALESCE(paid_amount, 0)), 0) "
                "FROM invoices WHERE customer_id=? AND type='purchase' "
                "AND IFNULL(status,'draft')!='canceled'",
                (person_id,),
            )
        return FinanceService._sum(
            "SELECT COALESCE(SUM("
            "  CASE WHEN type='sale' THEN (final_amount - COALESCE(paid_amount,0)) "
            "       WHEN type='sale_return' THEN -(final_amount - COALESCE(paid_amount,0)) "
            "       ELSE 0 END"
            "), 0) FROM invoices WHERE customer_id=? "
            "AND type IN ('sale','sale_return') AND IFNULL(status,'draft')!='canceled'",
            (person_id,),
        )
