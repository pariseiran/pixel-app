import logging

from database.connection import db_session

logger = logging.getLogger(__name__)


class AuditService:
    """گزارش تغییرات کاربران - از db_session (کانکشن‌منیجر واحد) استفاده می‌کند."""

    ACTION_LABELS = {
        "create": "ثبت",
        "update": "ویرایش",
        "delete": "حذف",
        "login": "ورود",
        "status_change": "تغییر وضعیت",
    }

    @staticmethod
    def log(username, action, entity, details=""):
        try:
            with db_session() as c:
                c.execute('''
                    INSERT INTO audit_log (username, action, entity, details)
                    VALUES (?, ?, ?, ?)
                ''', (username or "-", action, entity, details))
        except Exception:
            # ثبت گزارش هرگز نباید باعث شکست عملیات اصلی کاربر شود
            logger.exception("Error in AuditService.log")

    @staticmethod
    def get_all(limit=300, username=None):
        with db_session(commit=False) as c:
            if username:
                c.execute('''
                    SELECT id, username, action, entity, details, created_at
                    FROM audit_log WHERE username=? ORDER BY id DESC LIMIT ?
                ''', (username, limit))
            else:
                c.execute('''
                    SELECT id, username, action, entity, details, created_at
                    FROM audit_log ORDER BY id DESC LIMIT ?
                ''', (limit,))
            rows = c.fetchall()
        return [
            {"id": r[0], "username": r[1], "action": r[2], "entity": r[3],
             "details": r[4], "created_at": r[5]}
            for r in rows
        ]
