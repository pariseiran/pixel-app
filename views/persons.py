# views/persons.py
from PyQt6.QtWidgets import QTableWidgetItem
from PyQt6.QtCore import Qt
from widgets.crud_page import CrudPage
from database.models import Person
from services.person_service import PersonService
from utils.table_helpers import create_text_item, create_center_item
from views.persons_dialog import PersonDialog
from utils.events import events


class PersonsWidget(CrudPage):
    """ویجت مدیریت اشخاص"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("personsWidget")
        # رفرش خودکار: هر تغییری در اشخاص (از هرجای برنامه) این صفحه را
        # بدون نیاز به دکمه‌ی «به‌روزرسانی» یا ری‌استارت برنامه تازه می‌کند
        events.person_changed.connect(self.load_data)
    
    def get_service(self):
        return PersonService()
    
    def get_headers(self):
        return ["شناسه", "نام", "تلفن", "ایمیل", "آدرس", "نوع"]
    
    def get_column_widths(self):
        return [48, 140, 105, 120, 115, 75]
    
    def get_title(self):
        return "مدیریت اشخاص"
    
    def create_item(self, person, row):
        self.table.setItem(row, 0, create_center_item(person.id))
        self.table.setItem(row, 1, create_text_item(person.name))
        self.table.setItem(row, 2, create_text_item(person.phone or ""))
        self.table.setItem(row, 3, create_text_item(person.email or ""))
        self.table.setItem(row, 4, create_text_item(person.address or ""))
        
        type_text = {
            'customer': 'مشتری',
            'supplier': 'تامین‌کننده',
            'both': 'هر دو'
        }.get(person.type, person.type)
        self.table.setItem(row, 5, create_text_item(type_text))
    
    def get_add_dialog(self):
        return PersonDialog(self)
    
    def get_edit_dialog(self, person_id):
        person = Person.get_by_id(person_id)
        if person:
            return PersonDialog(self, person)
        return None
    
    def get_search_placeholder(self):
        return "جستجوی اشخاص..."