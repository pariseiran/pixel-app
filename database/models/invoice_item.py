from database.connection import db_session


class InvoiceItem:
    def __init__(self, id=None, invoice_id=None, product_id=None,
                 product_name="", quantity=0, unit_price=0, 
                 total_price=0, description="", created_at=None, cost_price=0):
        self.id = id
        self.invoice_id = invoice_id
        self.product_id = product_id
        self.product_name = product_name
        self.quantity = quantity
        self.unit_price = unit_price
        self.total_price = total_price
        self.description = description
        self.created_at = created_at
        self.cost_price = cost_price

    def _save(self, cursor):
        if self.id:
            cursor.execute('''
                UPDATE invoice_items 
                SET invoice_id=?, product_id=?, product_name=?,
                    quantity=?, unit_price=?, total_price=?, description=?, cost_price=?
                WHERE id=?
            ''', (self.invoice_id, self.product_id, self.product_name,
                  self.quantity, self.unit_price, self.total_price,
                  self.description, self.cost_price, self.id))
        else:
            cursor.execute('''
                INSERT INTO invoice_items 
                (invoice_id, product_id, product_name, quantity, 
                 unit_price, total_price, description, cost_price)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', (self.invoice_id, self.product_id, self.product_name,
                  self.quantity, self.unit_price, self.total_price,
                  self.description, self.cost_price))
            self.id = cursor.lastrowid

    def save(self, cursor=None):
        if cursor is not None:
            self._save(cursor)
            return self.id
        with db_session() as c:
            self._save(c)
        return self.id

    def delete(self, cursor=None):
        if not self.id:
            return False

        def _run(c):
            c.execute('DELETE FROM invoice_items WHERE id=?', (self.id,))

        if cursor is not None:
            _run(cursor)
        else:
            with db_session() as c:
                _run(c)
        return True

    @staticmethod
    def _from_row(row):
        return InvoiceItem(
            id=row[0], invoice_id=row[1], product_id=row[2],
            product_name=row[3], quantity=row[4],
            unit_price=row[5], total_price=row[6],
            description=row[7], created_at=row[8],
            cost_price=(row[9] if len(row) > 9 and row[9] else 0)
        )

    @classmethod
    def get_by_invoice(cls, invoice_id, cursor=None):
        if cursor is not None:
            cursor.execute('SELECT * FROM invoice_items WHERE invoice_id=?', (invoice_id,))
            rows = cursor.fetchall()
        else:
            with db_session(commit=False) as c:
                c.execute('SELECT * FROM invoice_items WHERE invoice_id=?', (invoice_id,))
                rows = c.fetchall()
        return [cls._from_row(row) for row in rows]

    @classmethod
    def get_by_product(cls, product_id, cursor=None):
        if cursor is not None:
            cursor.execute('SELECT * FROM invoice_items WHERE product_id=?', (product_id,))
            rows = cursor.fetchall()
        else:
            with db_session(commit=False) as c:
                c.execute('SELECT * FROM invoice_items WHERE product_id=?', (product_id,))
                rows = c.fetchall()
        return [cls._from_row(row) for row in rows]
