import os, sys
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
	sys.path.insert(0, PROJECT_ROOT)

from services.person_service import PersonService
from services.product_service import ProductService

print('persons', len(PersonService.get_all()))
print('customers', len(PersonService.get_all_customers()))
print('products', len(ProductService.get_all_products()))
print('categories', len(ProductService.get_categories()))
