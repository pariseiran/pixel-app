import logging
import sqlite3
import os
from contextlib import contextmanager

DB_PATH = os.path.join(os.path.dirname(__file__), "database.db")

logger = logging.getLogger(__name__)


def get_connection():
    """اتصال خام به دیتابیس (برای سازگاری با کدهای قدیمی‌تر حفظ شده است)."""
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.execute("PRAGMA foreign_keys = ON")
    # حالت WAL باعث می‌شود چند اتصال هم‌زمان (که در این برنامه زیاد پیش
    # می‌آید چون هر متد سرویس/مدل اتصال خودش را باز می‌کند) به‌جای خطای
    # فوری «database is locked» چند لحظه صبر کنند؛ busy_timeout هم یک
    # ضامن اضافه برای همین موضوع است.
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA busy_timeout = 8000")
    return conn


@contextmanager
def db_session(commit: bool = True):
    """
    Context manager امن برای اتصال به دیتابیس.

    - تضمین می‌کند اتصال همیشه بسته می‌شود (حتی در صورت بروز خطا).
    - در صورت بروز استثنا، تراکنش rollback می‌شود تا داده‌های نیمه‌کاره ذخیره نشوند.
    - جلوگیری از "کانکشن لیک" که در نسخهٔ قبلی به دلیل نبود try/finally وجود داشت.

    نمونه استفاده:
        with db_session() as cursor:
            cursor.execute("SELECT * FROM persons")
            rows = cursor.fetchall()
    """
    conn = get_connection()
    cursor = conn.cursor()
    try:
        yield cursor
        if commit:
            conn.commit()
    except Exception:
        conn.rollback()
        logger.exception("Database session rolled back due to an error")
        raise
    finally:
        conn.close()


# نسخهٔ ساختار فعلی کد — با هر migration جدید یکی زیاد شود
SCHEMA_VERSION = 3


def _column_exists(cursor, table, column):
    cursor.execute(f"PRAGMA table_info({table})")
    return any(row[1] == column for row in cursor.fetchall())


def _table_exists(cursor, table):
    cursor.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
        (table,),
    )
    return cursor.fetchone() is not None


def _get_schema_version(cursor) -> int:
    if not _table_exists(cursor, "settings"):
        return 0
    cursor.execute("SELECT value FROM settings WHERE key='schema_version'")
    row = cursor.fetchone()
    if not row or row[0] is None:
        return 0
    try:
        return int(row[0])
    except (TypeError, ValueError):
        return 0


def _set_schema_version(cursor, version: int):
    cursor.execute(
        "INSERT OR REPLACE INTO settings (key, value) VALUES ('schema_version', ?)",
        (str(version),),
    )


def _backup_before_migrate():
    """قبل از تغییر ساختار، یک کپی ایمنی از DB می‌گیرد (اگر فایل وجود داشته باشد)."""
    try:
        if not os.path.exists(DB_PATH):
            return
        from datetime import datetime
        import shutil

        backup_dir = os.path.join(os.path.dirname(DB_PATH), "backups")
        os.makedirs(backup_dir, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        dest = os.path.join(backup_dir, f"backup_before_migrate_{stamp}.db")
        shutil.copy2(DB_PATH, dest)
        logger.info("Pre-migration backup saved: %s", dest)
    except Exception:
        logger.exception("Pre-migration backup failed (continuing migration)")


def _migrate(cursor):
    """اعمال تغییرات تدریجی (migration) روی دیتابیس‌های قدیمی بدون از دست رفتن داده.

    فقط ADD COLUMN / CREATE TABLE — حذف ستون انجام نمی‌شود.
    """
    current = _get_schema_version(cursor)
    if current > SCHEMA_VERSION:
        logger.warning(
            "DB schema_version=%s newer than code=%s (بکاپ از نسخه بالاتر؟)",
            current, SCHEMA_VERSION,
        )
    if current < SCHEMA_VERSION and current > 0:
        logger.info(
            "Schema upgrade needed: db=%s code=%s", current, SCHEMA_VERSION
        )

    # فاکتورها باید نوع «فروش» یا «خرید» داشته باشند تا در یک جدول مشترک
    # مخلوط نشوند (قبلاً فاکتور خرید و فروش قابل تفکیک نبودند).
    if not _column_exists(cursor, "invoices", "type"):
        cursor.execute("ALTER TABLE invoices ADD COLUMN type TEXT DEFAULT 'sale'")
        cursor.execute("UPDATE invoices SET type='sale' WHERE type IS NULL")
        logger.info("Migration: added invoices.type column")

    # اطلاعات تسویه حساب فاکتور (نقد/چک/انتقال/نسیه، از/به کدام حساب، چقدر
    # پرداخت شده) - قبلاً هیچ ردی از نحوه‌ی تسویه فاکتور نگه‌داری نمی‌شد.
    if not _column_exists(cursor, "invoices", "tax_amount"):
        cursor.execute("ALTER TABLE invoices ADD COLUMN tax_amount INTEGER DEFAULT 0")
    if not _column_exists(cursor, "invoices", "payment_type"):
        cursor.execute("ALTER TABLE invoices ADD COLUMN payment_type TEXT DEFAULT 'cash'")
    if not _column_exists(cursor, "invoices", "account_id"):
        cursor.execute("ALTER TABLE invoices ADD COLUMN account_id INTEGER")
    if not _column_exists(cursor, "invoices", "paid_amount"):
        cursor.execute("ALTER TABLE invoices ADD COLUMN paid_amount INTEGER DEFAULT 0")

    # حساب پیش‌فرض اختیاری برای هر شخص (مطابق درخواست: این گزینه اختیاری است)
    if not _column_exists(cursor, "persons", "account_id"):
        cursor.execute("ALTER TABLE persons ADD COLUMN account_id INTEGER")

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS accounts (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            type TEXT DEFAULT 'cash',
            balance INTEGER DEFAULT 0,
            description TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # دفتر حساب (Ledger) - اصل بنیادین حسابداری: هیچ موجودی حسابی نباید
    # بی‌سروصدا تغییر کند؛ هر تغییر باید یک سند/تراکنش قابل ردیابی داشته
    # باشد. قبلاً موجودی حساب‌ها مستقیماً UPDATE می‌شد و هیچ تاریخچه‌ای
    # (صورت‌حساب/گردش حساب) نگه‌داری نمی‌شد.
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS account_transactions (
            id INTEGER PRIMARY KEY,
            account_id INTEGER NOT NULL,
            amount INTEGER NOT NULL,
            balance_after INTEGER NOT NULL,
            type TEXT,
            description TEXT,
            invoice_id INTEGER,
            cheque_id INTEGER,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    if not _column_exists(cursor, "invoice_items", "cost_price"):
        # اصل تطابق (Matching Principle): سود ناخالص باید بر مبنای بهای
        # تمام‌شدهٔ کالا «در لحظهٔ فروش» محاسبه شود، نه قیمت خرید فعلی آن
        # (که ممکن است بعداً تغییر کرده باشد). با ذخیرهٔ این مقدار برای هر
        # قلم فاکتور، سود واقعی هر فروش قابل محاسبهٔ دقیق می‌شود.
        cursor.execute("ALTER TABLE invoice_items ADD COLUMN cost_price INTEGER DEFAULT 0")
        logger.info("Migration: added invoice_items.cost_price column")

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS cheques (
            id INTEGER PRIMARY KEY,
            direction TEXT NOT NULL,
            person_id INTEGER,
            person_name TEXT,
            account_id INTEGER,
            amount INTEGER DEFAULT 0,
            due_date TEXT,
            cheque_number TEXT,
            bank_name TEXT,
            status TEXT DEFAULT 'pending',
            invoice_id INTEGER,
            description TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS audit_log (
            id INTEGER PRIMARY KEY,
            username TEXT,
            action TEXT,
            entity TEXT,
            details TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')


    # ---- Indexes (schema v3) ----
    index_sql = [
        "CREATE INDEX IF NOT EXISTS idx_invoice_items_invoice ON invoice_items(invoice_id)",
        "CREATE INDEX IF NOT EXISTS idx_invoice_items_product ON invoice_items(product_id)",
        "CREATE INDEX IF NOT EXISTS idx_invoices_customer ON invoices(customer_id)",
        "CREATE INDEX IF NOT EXISTS idx_invoices_type ON invoices(type)",
        "CREATE INDEX IF NOT EXISTS idx_invoices_status ON invoices(status)",
        "CREATE INDEX IF NOT EXISTS idx_invoices_date ON invoices(date)",
        "CREATE INDEX IF NOT EXISTS idx_invoices_type_status ON invoices(type, status)",
        "CREATE INDEX IF NOT EXISTS idx_acct_tx_account ON account_transactions(account_id)",
        "CREATE INDEX IF NOT EXISTS idx_cheques_invoice ON cheques(invoice_id)",
        "CREATE INDEX IF NOT EXISTS idx_cheques_person ON cheques(person_id)",
        "CREATE INDEX IF NOT EXISTS idx_cheques_account ON cheques(account_id)",
        "CREATE INDEX IF NOT EXISTS idx_products_category ON products(category_id)",
        "CREATE INDEX IF NOT EXISTS idx_invoices_code ON invoices(code)",
    ]
    for sql in index_sql:
        try:
            cursor.execute(sql)
        except Exception:
            pass

    # نسخهٔ ساختار را ثبت کن تا بکاپ/آپدیت بعدی قابل تشخیص باشد
    _set_schema_version(cursor, SCHEMA_VERSION)
    logger.info("Schema version set to %s", SCHEMA_VERSION)


def create_tables():
    # اگر DB از قبل هست و قرار است migrate شود، اول بکاپ ایمنی
    need_backup = os.path.exists(DB_PATH)
    if need_backup:
        try:
            conn_check = get_connection()
            cur = conn_check.cursor()
            # settings ممکن است هنوز نباشد
            try:
                ver = _get_schema_version(cur)
            except Exception:
                ver = 0
            conn_check.close()
            if ver < SCHEMA_VERSION:
                _backup_before_migrate()
        except Exception:
            logger.exception("Could not check schema version for pre-backup")

    conn = get_connection()
    cursor = conn.cursor()

    # جدول persons
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS persons (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            phone TEXT,
            email TEXT,
            address TEXT,
            type TEXT DEFAULT 'customer',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # جدول categories
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS categories (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL UNIQUE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # جدول products
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            buy_price INTEGER DEFAULT 0,
            sell_price INTEGER DEFAULT 0,
            stock INTEGER DEFAULT 0,
            min_stock INTEGER DEFAULT 0,
            category_id INTEGER,
            description TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (category_id) REFERENCES categories(id)
        )
    ''')

    # جدول invoices (فاکتورهای فروش و خرید - با ستون type از هم تفکیک می‌شوند)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS invoices (
            id INTEGER PRIMARY KEY,
            code TEXT UNIQUE NOT NULL,
            date TEXT NOT NULL,
            customer_id INTEGER,
            customer_name TEXT NOT NULL,
            total_amount INTEGER DEFAULT 0,
            discount INTEGER DEFAULT 0,
            final_amount INTEGER DEFAULT 0,
            description TEXT,
            status TEXT DEFAULT 'draft',
            type TEXT DEFAULT 'sale',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (customer_id) REFERENCES persons(id)
        )
    ''')

    # جدول invoice_items (آیتم‌های فاکتور)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS invoice_items (
            id INTEGER PRIMARY KEY,
            invoice_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            product_name TEXT NOT NULL,
            quantity INTEGER DEFAULT 1,
            unit_price INTEGER DEFAULT 0,
            total_price INTEGER DEFAULT 0,
            description TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (invoice_id) REFERENCES invoices(id) ON DELETE CASCADE,
            FOREIGN KEY (product_id) REFERENCES products(id)
        )
    ''')

    # جدول users (پیش‌تر کاربران فقط یک dict هاردکد در حافظه بودند و در UI
    # صفحهٔ «مدیریت کاربران» هم داده‌ی ساختگی/یتیم نمایش می‌داد؛ حالا کاربران
    # واقعاً در دیتابیس ذخیره می‌شوند)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY,
            username TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            salt TEXT NOT NULL,
            role TEXT DEFAULT 'user',
            is_active INTEGER DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # جدول settings (کلید-مقدار) برای تنظیمات سیستم مثل تم و مسیر پشتیبان
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT
        )
    ''')

    _migrate(cursor)

    conn.commit()
    conn.close()
    logger.info("Tables created successfully (schema v%s)", SCHEMA_VERSION)
