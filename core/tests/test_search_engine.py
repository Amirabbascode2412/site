import unittest
from types import SimpleNamespace as P
from core import search as s

def prod(name, desc="", tags=""):
    return P(name=name, description=desc, hashtags=tags)

CATALOG = [
    prod("یخچال سفید ۱۸ فوت", "یخچال دو درب با کیفیت بالا #یخچال #سفید #خانه", ""),
    prod("ماشین لباسشویی ال جی", "لباسشویی ۸ کیلویی #لباسشویی #ال_جی", "لباسشویی, ال‌جی"),
    prod("جاروبرقی کم‌صدا", "جاروبرقی قدرتمند برای خانه #جاروبرقی", ""),
    prod("قابلمه فلزی", "قابلمه ضد چسب برای آشپزخانه", "آشپزخانه قابلمه"),
    prod("سرویس قاشق و چنگال", "سرویس ۲۴ پارچه برای جهیزیه", "جهیزیه"),
]

class Engine(unittest.TestCase):
    def names(self, q):
        r = s.search(CATALOG, q); return [p.name for p in r["items"]], r
    def test_normalize(self):
        self.assertEqual(s.normalize("يخچال"), "یخچال")
        self.assertEqual(s.normalize("۱۸ فوت"), "18 فوت")
        self.assertEqual(s.normalize("فاطمه‌زهرا"), "فاطمه زهرا")
    def test_hashtag_extraction_from_caption(self):
        self.assertEqual(s.extract_hashtags("خوب #یخچال #سفید_سفید"), ["یخچال", "سفید سفید"])
    def test_hashtag_search_finds_product(self):
        names, r = self.names("#جاروبرقی")
        self.assertEqual(names[0], "جاروبرقی کم‌صدا"); self.assertFalse(r["approximate"])
    def test_word_in_caption_search(self):
        names, _ = self.names("آشپزخانه")
        self.assertIn("قابلمه فلزی", names)
    def test_partial_word_search(self):
        names, _ = self.names("یخچ")
        self.assertEqual(names, ["یخچال سفید ۱۸ فوت"])
    def test_persian_arabic_yeh_matches(self):
        names, _ = self.names("يخچال")
        self.assertEqual(names, ["یخچال سفید ۱۸ فوت"])
    def test_multiword_and_ranking(self):
        names, r = self.names("سفید یخچال")
        self.assertEqual(names, ["یخچال سفید ۱۸ فوت"]); self.assertFalse(r["approximate"])
    def test_partial_match_is_flagged_approximate(self):
        names, r = self.names("سفید جاروبرقی")
        self.assertTrue(r["approximate"]); self.assertTrue(names)
    def test_typo_suggestion(self):
        names, r = self.names("یخچار")
        self.assertEqual(names, []); self.assertEqual(r["suggestion"], "یخچال")
    def test_empty_and_junk_query(self):
        self.assertEqual(self.names("   ")[0], [])
        self.assertEqual(self.names("#!!!")[0], [])
    def test_token_limit_and_dedupe(self):
        self.assertEqual(s.tokenize("الف الف ب"), ["الف", "ب"])
        self.assertLessEqual(len(s.tokenize(" ".join(str(i) for i in range(50)))), s.MAX_TOKENS)
    def test_manual_tag_field_without_hash(self):
        self.assertIn("ال جی", s.product_tags(CATALOG[1]))
        names, _ = self.names("جهیزیه")
        self.assertIn("سرویس قاشق و چنگال", names)

