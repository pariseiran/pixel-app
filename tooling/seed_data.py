import os, sys
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from database.connection import get_connection
from database.models import Category, Product, Person

conn = get_connection()
cur = conn.cursor()

# Update NULL person types to 'customer'
cur.execute("UPDATE persons SET type='customer' WHERE type IS NULL")
updated = conn.total_changes
print('updated person type rows:', updated)
conn.commit()

# Ensure at least one category
cur.execute('SELECT COUNT(*) FROM categories')
cat_count = cur.fetchone()[0]
if cat_count == 0:
    c = Category()
    c.name = 'نمونه'
    c.save()
    print('inserted sample category')

# Ensure at least one product
cur.execute('SELECT COUNT(*) FROM products')
prod_count = cur.fetchone()[0]
if prod_count == 0:
    # get a category id
    cur.execute('SELECT id FROM categories LIMIT 1')
    cat_row = cur.fetchone()
    cat_id = cat_row[0] if cat_row else None
    p = Product()
    p.name = 'نمونه کالا'
    p.buy_price = 100000
    p.sell_price = 150000
    p.stock = 10
    p.min_stock = 1
    p.category_id = cat_id
    p.save()
    print('inserted sample product')

conn.commit()
conn.close()
