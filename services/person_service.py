import logging

from database.connection import db_session
from database.models import Person
from utils.events import events

logger = logging.getLogger(__name__)


class PersonService:
    @staticmethod
    def get_all():
        """دریافت همه اشخاص"""
        try:
            persons = Person.get_all()
            logger.info("PersonService.get_all returned persons", extra={"count": len(persons)})
            return persons
        except Exception:
            logger.exception("Error in PersonService.get_all")
            return []

    @staticmethod
    def get_by_id(person_id):
        try:
            return Person.get_by_id(person_id)
        except Exception:
            logger.exception("Error in PersonService.get_by_id")
            return None

    @staticmethod
    def search(keyword):
        """جستجو در نام و تلفن با SQL (نه فیلتر در حافظه)."""
        try:
            keyword = (keyword or "").strip()
            if not keyword:
                return PersonService.get_all()
            like = f"%{keyword}%"
            with db_session(commit=False) as c:
                c.execute(
                    """
                    SELECT * FROM persons
                    WHERE name LIKE ? OR IFNULL(phone, '') LIKE ?
                    ORDER BY id
                    """,
                    (like, like),
                )
                rows = c.fetchall()
            return [Person._from_row(row) for row in rows]
        except Exception:
            logger.exception("Error in PersonService.search")
            return []

    @staticmethod
    def delete(person_id):
        try:
            person = Person.get_by_id(person_id)
            if not person:
                return False, "شخص پیدا نشد"

            with db_session(commit=False) as c:
                c.execute(
                    "SELECT COUNT(*) FROM invoices WHERE customer_id=?",
                    (person_id,),
                )
                used = c.fetchone()[0]

            if used:
                return False, "این شخص در فاکتور استفاده شده است و قابل حذف نیست!"

            person.delete()
            events.person_changed.emit()
            return True, "حذف با موفقیت انجام شد"
        except Exception as e:
            logger.exception("Error in PersonService.delete")
            return False, f"خطا در حذف: {str(e)}"

    @staticmethod
    def get_all_customers():
        try:
            with db_session(commit=False) as c:
                c.execute(
                    "SELECT * FROM persons WHERE type IN ('customer', 'both') ORDER BY id"
                )
                rows = c.fetchall()
            return [Person._from_row(row) for row in rows]
        except Exception:
            logger.exception("Error in PersonService.get_all_customers")
            return []

    @staticmethod
    def get_all_suppliers():
        """اشخاصی که می‌توانند طرف فاکتور خرید باشند (تامین‌کننده)."""
        try:
            with db_session(commit=False) as c:
                c.execute(
                    "SELECT * FROM persons WHERE type IN ('supplier', 'both') ORDER BY id"
                )
                rows = c.fetchall()
            return [Person._from_row(row) for row in rows]
        except Exception:
            logger.exception("Error in PersonService.get_all_suppliers")
            return []

    @staticmethod
    def get_by_type(person_type):
        """دریافت اشخاص بر اساس نوع - 'customer' یا 'supplier'."""
        if person_type == "supplier":
            return PersonService.get_all_suppliers()
        return PersonService.get_all_customers()

    @staticmethod
    def create_customer(name, phone, email, address):
        try:
            person = Person()
            person.id = Person.get_next_id()
            person.name = name
            person.phone = phone
            person.email = email
            person.address = address
            person.type = "customer"
            person.save()
            events.person_changed.emit()
            return person
        except Exception:
            logger.exception("Error in PersonService.create_customer")
            return None

    @staticmethod
    def create_supplier(name, phone, email, address):
        try:
            person = Person()
            person.id = Person.get_next_id()
            person.name = name
            person.phone = phone
            person.email = email
            person.address = address
            person.type = "supplier"
            person.save()
            events.person_changed.emit()
            return person
        except Exception:
            logger.exception("Error in PersonService.create_supplier")
            return None
