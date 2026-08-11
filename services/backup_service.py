import logging
import os
import sqlite3
import shutil
from datetime import datetime

from database.connection import DB_PATH

logger = logging.getLogger(__name__)

BACKUP_DIR = os.path.join(os.path.dirname(DB_PATH), "backups")


class BackupService:
    """پشتیبان‌گیری/بازیابی امن با SQLite Backup API (سازگار با WAL)."""

    @staticmethod
    def list_backups():
        if not os.path.isdir(BACKUP_DIR):
            return []
        files = [f for f in os.listdir(BACKUP_DIR) if f.endswith(".db")]
        files.sort(reverse=True)
        return files

    @staticmethod
    def _sqlite_backup(src_path: str, dest_path: str):
        """Snapshot معتبر حتی وقتی journal_mode=WAL است."""
        dest_dir = os.path.dirname(os.path.abspath(dest_path))
        if dest_dir:
            os.makedirs(dest_dir, exist_ok=True)
        if os.path.exists(dest_path):
            os.remove(dest_path)
        src = sqlite3.connect(src_path, timeout=15)
        try:
            try:
                src.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            except Exception:
                pass
            dst = sqlite3.connect(dest_path, timeout=15)
            try:
                src.backup(dst)
                dst.commit()
            finally:
                dst.close()
        finally:
            src.close()

    @staticmethod
    def create_backup():
        try:
            if not os.path.exists(DB_PATH):
                return False, "فایل دیتابیس پیدا نشد"
            os.makedirs(BACKUP_DIR, exist_ok=True)
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_name = f"backup_{timestamp}.db"
            backup_path = os.path.join(BACKUP_DIR, backup_name)
            BackupService._sqlite_backup(DB_PATH, backup_path)
            logger.info("Database backup created", extra={"path": backup_path})
            return True, backup_path
        except Exception as e:
            logger.exception("Error in BackupService.create_backup")
            return False, str(e)

    @staticmethod
    def create_backup_to(dest_path: str):
        try:
            ok, internal = BackupService.create_backup()
            if not ok:
                return False, internal
            dest_dir = os.path.dirname(os.path.abspath(dest_path))
            if dest_dir:
                os.makedirs(dest_dir, exist_ok=True)
            shutil.copy2(internal, dest_path)
            return True, dest_path
        except Exception as e:
            logger.exception("Error in BackupService.create_backup_to")
            return False, str(e)

    @staticmethod
    def restore_backup(backup_filename_or_path):
        try:
            source = backup_filename_or_path
            if not os.path.isabs(source):
                source = os.path.join(BACKUP_DIR, source)

            if not os.path.exists(source):
                return False, "فایل پشتیبان پیدا نشد"

            BackupService.create_backup()

            for suffix in ("-wal", "-shm"):
                side = DB_PATH + suffix
                if os.path.exists(side):
                    try:
                        os.remove(side)
                    except OSError:
                        pass

            BackupService._sqlite_backup(source, DB_PATH)

            for suffix in ("-wal", "-shm"):
                side = DB_PATH + suffix
                if os.path.exists(side):
                    try:
                        os.remove(side)
                    except OSError:
                        pass

            logger.info("Database restored from backup", extra={"source": source})
            return True, "بازیابی با موفقیت انجام شد. لطفاً برنامه را ببندید و دوباره اجرا کنید."
        except Exception as e:
            logger.exception("Error in BackupService.restore_backup")
            return False, str(e)
