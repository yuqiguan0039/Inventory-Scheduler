import unittest

from warehouse_delivery_rules import (
    recommend_warehouse_regions,
    required_warehouse_suffix,
    warehouse_delivery_compatible,
    warehouse_for_region,
)

POLICY = {
    "pickup_method_numbers": [1, 2, 3, 4],
    "local_regions": ["LAS", "HOUSTON"],
    "local_warehouse_names": {
        "LAS": "LAS_LOCAL_SALE",
        "HOUSTON": "HOUSTON_LOCAL_SALE",
    },
    "warehouse_suffixes": {
        "pickup": "_PICK_UP",
        "sale": "_SALE",
        "storage": "_STORAGE",
    },
}

LOCATIONS = {
    "LAS": {"city": "Las Vegas", "state": "NV", "is_local": True},
    "IL": {"city": "Chicago", "state": "IL", "is_local": False},
    "ID": {"city": "Boise", "state": "ID", "is_local": False},
    "PHX": {"city": "Phoenix", "state": "AZ", "is_local": False},
}


class WarehouseDeliveryRulesTests(unittest.TestCase):
    def test_delivery_methods_one_to_four_require_pickup(self):
        for number in range(1, 5):
            self.assertEqual(required_warehouse_suffix(f"{number}) Method", POLICY), "_PICK_UP")
            self.assertTrue(warehouse_delivery_compatible("ID_PICK_UP", f"{number}) Method", POLICY))
            self.assertFalse(warehouse_delivery_compatible("ID_SALE", f"{number}) Method", POLICY))

    def test_delivery_methods_five_and_up_require_sale(self):
        self.assertEqual(required_warehouse_suffix("8) Any BOL", POLICY), "_SALE")
        self.assertTrue(warehouse_delivery_compatible("PHX_SALE", "8) Any BOL", POLICY))
        self.assertFalse(warehouse_delivery_compatible("PHX_PICK_UP", "8) Any BOL", POLICY))

    def test_local_warehouses_accept_all_numbered_methods(self):
        self.assertTrue(warehouse_delivery_compatible("LAS_LOCAL_SALE", "1) Pickup", POLICY))
        self.assertTrue(warehouse_delivery_compatible("HOUSTON_LOCAL_SALE", "8) Any BOL", POLICY))

    def test_region_is_converted_to_delivery_compatible_warehouse(self):
        self.assertEqual(warehouse_for_region("ID", "1) Pickup", POLICY), "ID_PICK_UP")
        self.assertEqual(warehouse_for_region("PHX", "8) Any BOL", POLICY), "PHX_SALE")

    def test_recommendation_honors_explicit_priority_before_distance(self):
        result = recommend_warehouse_regions(
            [
                {"region": "IL", "available": 10},
                {"region": "ID", "available": 10},
                {"region": "PHX", "available": 10},
                {"region": "LAS", "available": 100},
            ],
            customer_state="IL",
            preferred_regions=["ID", "PHX"],
            locations=LOCATIONS,
        )
        self.assertEqual([row["region"] for row in result], ["ID", "PHX", "IL"])


if __name__ == "__main__":
    unittest.main()
