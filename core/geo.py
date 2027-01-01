"""استان‌ها و شهرهای ایران (منبع: github.com/sajaddp/list-of-cities-in-Iran)."""
import json
from pathlib import Path

IRAN_CITIES = json.loads((Path(__file__).parent / "iran_cities.json").read_text(encoding="utf-8"))
