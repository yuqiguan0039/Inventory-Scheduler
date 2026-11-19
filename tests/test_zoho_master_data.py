import unittest

from zoho_master_data import (
    customer_mock_profile,
    customer_option_label,
    payment_terms_days,
    search_customers,
)


class ZohoMasterDataTests(unittest.TestCase):
    def test_customer_label_disambiguates_with_company_and_id(self):
        self.assertEqual(
            customer_option_label(
                {
                    "display_name": "Shop A",
                    "company_name": "Shop A LLC",
                    "customer_id": "123",
                }
            ),
            "Shop A — Shop A LLC · 123",
        )

    def test_payment_terms_days(self):
        self.assertEqual(payment_terms_days("Net 45"), 45)
        self.assertEqual(payment_terms_days("Pre Pay"), 0)

    def test_customer_search_uses_entity_owner_and_display_name(self):
        customers = [
            {
                "customer_id": "1",
                "entity": "HM",
                "customer_owner_name": "Alice Chen",
                "display_name": "Sunrise Vape",
                "company_name": "Hidden Company",
            },
            {
                "customer_id": "2",
                "entity": "UA",
                "customer_owner_name": "Bob Li",
                "display_name": "Moon Market",
            },
        ]
        self.assertEqual(search_customers(customers, "HM Sunrise"), [customers[0]])
        self.assertEqual(search_customers(customers, "alice"), [customers[0]])
        self.assertEqual(search_customers(customers, "Hidden Company"), [])

    def test_customer_profile_uses_selected_price_list(self):
        profile = customer_mock_profile(
            {
                "customer_id": "123",
                "display_name": "Shop A",
                "payment_terms": "Net 30",
                "shipping_address": "1 Main St",
            },
            price_list_name="VIP",
        )
        self.assertEqual(profile["customer_id"], "123")
        self.assertEqual(profile["pricebook_id"], "VIP")
        self.assertEqual(profile["payment_terms"], 30)


if __name__ == "__main__":
    unittest.main()
