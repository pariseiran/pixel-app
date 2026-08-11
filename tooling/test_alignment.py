import os, sys
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from utils.table_helpers import create_center_item
item = create_center_item(123)
print('created', item.text(), item.textAlignment())
