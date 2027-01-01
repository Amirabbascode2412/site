import io
import tempfile
from pathlib import Path

from django.core.management import call_command
from django.test import TransactionTestCase, override_settings

from core.crypto import keyed_hash
from core.models import Category, Product, User

OTHER_KEY = "Y2hlY2stb25seS1rZXktMzItYnl0ZXMtbG9uZy0wMDA="


class BackupRestoreTests(TransactionTestCase):
    def test_full_backup_can_be_restored_with_a_new_key(self):
        with tempfile.TemporaryDirectory() as tmp:
            media, backups = Path(tmp, "media"), Path(tmp, "backups")
            media.mkdir()
            (media / "a.jpg").write_bytes(b"image")
            with override_settings(MEDIA_ROOT=media, BACKUP_DIR=str(backups)):
                User.objects.create_user_by_phone("09121111111", "علی", "رضایی")
                Product.objects.create(category=Category.objects.create(name="خانه"), name="دیگ", price=1000)
                call_command("full_backup", stdout=io.StringIO())
                backup = next(backups.glob("full-*.bin"))
                self.assertNotIn("دیگ".encode(), backup.read_bytes())
                from django.conf import settings
                old_key = settings.FIELD_ENCRYPTION_KEY
                (media / "a.jpg").unlink()
                Product.objects.all().delete()
                with override_settings(FIELD_ENCRYPTION_KEY=OTHER_KEY):
                    call_command("restore_backup", str(backup), "--yes", "--key", old_key, stdout=io.StringIO())
                    user = User.objects.get(phone_hash=keyed_hash("09121111111"))
                    self.assertEqual(user.first_name, "علی")
                    self.assertEqual(Product.objects.get().name, "دیگ")
                self.assertEqual((media / "a.jpg").read_bytes(), b"image")
