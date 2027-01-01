"""ساخت زیپ امن برای تحویل کد:
دیتابیس، .env واقعی، venv، media، __pycache__ و فایل‌های لاگ داخل آن نمی‌رود.
"""
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent

# پوشه‌های اصلی کد
FOLDERS = ("core", "jahizsara", "deploy", "branding")

# فایل‌های ریشه که باید داخل ریلیز باشند
FILES = (
    "manage.py",
    "requirements.txt",
    ".env.example",
    ".gitignore",
    "README.md",
    "CHANGELOG_SECURITY.md",
    "run.bat",
    "security_check.bat",
    "backup_monthly.bat",
    "setup_windows.bat",
    "make_release.py",
)

# پسوندها و نام‌هایی که هرگز نباید داخل زیپ بروند
SKIP_SUFFIXES = {".sqlite3", ".log", ".enc", ".pyc", ".pyo", ".pyd"}
SKIP_DIR_NAMES = {
    "__pycache__",
    "venv",
    ".venv",
    "env",
    "media",
    "staticfiles",
    "backups",
    "site_src",
    ".git",
    "node_modules",
}

def should_skip(path: Path) -> bool:
    if any(part in SKIP_DIR_NAMES for part in path.parts):
        return True
    if path.suffix.lower() in SKIP_SUFFIXES:
        return True
    # فایل .env واقعی (نه .env.example)
    if path.name == ".env":
        return True
    return False

paths = []
for name in FOLDERS:
    folder = ROOT / name
    if not folder.is_dir():
        continue
    for p in folder.rglob("*"):
        if p.is_file() and not should_skip(p):
            paths.append(p)

for name in FILES:
    p = ROOT / name
    if p.is_file() and not should_skip(p):
        paths.append(p)

# حذف تکراری و مرتب‌سازی برای خروجی پایدار
paths = sorted(set(paths), key=lambda x: x.as_posix())

out = ROOT / "release.zip"
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
    for path in paths:
        archive.write(path, path.relative_to(ROOT).as_posix())

print(f"release.zip ساخته شد: {len(paths)} فایل")
print(f"مسیر: {out}")
