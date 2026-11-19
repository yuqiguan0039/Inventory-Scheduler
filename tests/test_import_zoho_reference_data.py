import unittest

from import_zoho_reference_data import clean


class ImportZohoReferenceDataTests(unittest.TestCase):
    def test_null_is_ignored(self):
        self.assertIsNone(clean("null"))

    def test_value_is_trimmed(self):
        self.assertEqual(clean("  ID_SALE "), "ID_SALE")


if __name__ == "__main__":
    unittest.main()
