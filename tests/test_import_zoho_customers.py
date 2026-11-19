import unittest

from import_zoho_customers import clean_text, iso_value


class ImportZohoCustomersTests(unittest.TestCase):
    def test_null_text_is_missing(self):
        self.assertIsNone(clean_text(" null "))

    def test_customer_id_remains_text(self):
        self.assertEqual(clean_text("2928657000006493239"), "2928657000006493239")

    def test_plain_text_is_trimmed(self):
        self.assertEqual(iso_value(" active "), "active")


if __name__ == "__main__":
    unittest.main()
