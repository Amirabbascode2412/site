from django.test import TestCase

from core import import_rules, services
from core.models import Product


class CatalogTests(TestCase):
    def test_default_file_imports_hidden_then_publishes(self):
        rows = import_rules.parse_xlsx(import_rules.build_template_xlsx())
        items, errors = import_rules.validate_rows(rows)
        self.assertEqual(errors, [])
        services.save_products(items)
        self.assertFalse(Product.objects.filter(is_active=True).exists())
        for row in rows:
            row["نمایش"] = "بله"
        services.save_products(import_rules.validate_rows(rows)[0], update_prices=True)
        self.assertFalse(Product.objects.filter(is_active=False).exists())
