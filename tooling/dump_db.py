import os, sys
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from database.connection import get_connection

conn = get_connection()
cur = conn.cursor()
print('Persons:')
for row in cur.execute('SELECT id,name,phone,email,address,type,created_at FROM persons'):
    print(row)

print('\nProducts:')
for row in cur.execute('SELECT id,name,buy_price,sell_price,stock,min_stock,category_id,description,created_at FROM products'):
    print(row)

print('\nCategories:')
for row in cur.execute('SELECT id,name FROM categories'):
    print(row)

conn.close()
