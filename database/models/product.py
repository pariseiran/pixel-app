from database.connection import db_session


class Product:
    """
    مانند Category، این مدل هم فقط از طریق db_session (کانکشن‌منیجر واحد)
    با دیتابیس کار می‌کند و از cursor مشترک برای شرکت در تراکنش‌های
    بزرگ‌تر (مثلاً کم/زیادشدن موجودی هنگام ثبت فاکتور) پشتیبانی می‌کند.
    """

    def __init__(self, id=None, name="", buy_price=0, sell_price=0, stock=0, min_stock=0, category_id=None, description="", created_at=None):
        self.id = id
        self.name = name
        self.buy_price = buy_price
        self.sell_price = sell_price
        self.stock = stock
        self.min_stock = min_stock
        self.category_id = category_id
        self.description = description
        self.created_at = created_at
        self.category_name = ""

    def _save(self, cursor):
        if self.id:
            cursor.execute('SELECT id FROM products WHERE id=?', (self.id,))
            exists = cursor.fetchone()
            if exists:
                cursor.execute('''
                    UPDATE products 
                    SET name=?, buy_price=?, sell_price=?, stock=?, min_stock=?, category_id=?, description=?
                    WHERE id=?
                ''', (self.name, self.buy_price, self.sell_price, self.stock, self.min_stock, self.category_id, self.description, self.id))
            else:
                cursor.execute('''
                    INSERT INTO products (id, name, buy_price, sell_price, stock, min_stock, category_id, description)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ''', (self.id, self.name, self.buy_price, self.sell_price, self.stock, self.min_stock, self.category_id, self.description))
        else:
            cursor.execute('''
                INSERT INTO products (name, buy_price, sell_price, stock, min_stock, category_id, description)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (self.name, self.buy_price, self.sell_price, self.stock, self.min_stock, self.category_id, self.description))
            self.id = cursor.lastrowid

    def save(self, cursor=None):
        if cursor is not None:
            self._save(cursor)
            return self.id
        with db_session() as c:
            self._save(c)
        return self.id

    @staticmethod
    def _row_to_product(cls, row):
        product = cls(
            id=row[0], name=row[1], buy_price=row[2], sell_price=row[3],
            stock=row[4], min_stock=row[5], category_id=row[6], description=row[7], created_at=row[8]
        )
        product.category_name = row[9] if len(row) > 9 else ""
        return product

    @classmethod
    def get_all(cls, cursor=None):
        query = '''
            SELECT p.*, c.name as category_name 
            FROM products p
            LEFT JOIN categories c ON p.category_id = c.id
            ORDER BY p.id
        '''
        if cursor is not None:
            cursor.execute(query)
            rows = cursor.fetchall()
        else:
            with db_session(commit=False) as c:
                c.execute(query)
                rows = c.fetchall()
        return [cls._row_to_product(cls, row) for row in rows]

    @classmethod
    def search(cls, keyword, category_id=None, cursor=None):
        query = '''
            SELECT p.*, c.name as category_name 
            FROM products p
            LEFT JOIN categories c ON p.category_id = c.id
            WHERE p.name LIKE ? OR p.id LIKE ? 
        '''
        params = [f'%{keyword}%', f'%{keyword}%']
        if category_id:
            query += ' AND p.category_id = ?'
            params.append(category_id)
        query += ' ORDER BY p.id'

        if cursor is not None:
            cursor.execute(query, params)
            rows = cursor.fetchall()
        else:
            with db_session(commit=False) as c:
                c.execute(query, params)
                rows = c.fetchall()
        return [cls._row_to_product(cls, row) for row in rows]

    @classmethod
    def get_by_id(cls, id, cursor=None):
        query = '''
            SELECT p.*, c.name as category_name 
            FROM products p
            LEFT JOIN categories c ON p.category_id = c.id
            WHERE p.id=?
        '''
        if cursor is not None:
            cursor.execute(query, (id,))
            row = cursor.fetchone()
        else:
            with db_session(commit=False) as c:
                c.execute(query, (id,))
                row = c.fetchone()
        return cls._row_to_product(cls, row) if row else None

    @classmethod
    def get_next_id(cls, cursor=None):
        def _run(c):
            c.execute('SELECT id FROM products ORDER BY id')
            return [row[0] for row in c.fetchall()]

        if cursor is not None:
            existing_ids = _run(cursor)
        else:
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
            c.execute('DELETE FROM products WHERE id=?', (self.id,))

        if cursor is not None:
            _run(cursor)
        else:
            with db_session() as c:
                _run(c)
        return True
