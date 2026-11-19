import unittest

from sync_zoho_customers import apply_salesperson_links


class SyncZohoCustomersTests(unittest.TestCase):
    def test_existing_sales_link_wins_then_alias_resolves_new_customer(self):
        records = [
            {
                "customer_id": "1",
                "customer_owner_name": "Owner One",
                "salesperson_name": None,
            },
            {
                "customer_id": "2",
                "customer_owner_name": "Owner Two",
                "salesperson_name": None,
            },
        ]
        summary = apply_salesperson_links(
            records,
            [{"customer_id": "1", "salesperson_name": "Approved Sales"}],
            [
                {
                    "alias_name": "Owner One",
                    "salesperson_name": "Alias One",
                    "resolution_status": "confirmed",
                },
                {
                    "alias_name": "Owner Two",
                    "salesperson_name": "Alias Two",
                    "resolution_status": "exact",
                },
            ],
        )
        self.assertEqual(records[0]["salesperson_name"], "Approved Sales")
        self.assertEqual(records[1]["salesperson_name"], "Alias Two")
        self.assertEqual(summary["salesperson_links_preserved"], 1)
        self.assertEqual(summary["aliases_resolved"], 1)


if __name__ == "__main__":
    unittest.main()
