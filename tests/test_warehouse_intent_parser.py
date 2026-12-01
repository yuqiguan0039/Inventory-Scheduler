import unittest

from warehouse_intent_parser import parse_warehouse_intent_locally


POLICY = {
    "standard_regions": ["TX", "PHX", "ID", "IL"],
    "local_regions": ["LAS", "HOUSTON"],
    "default_allow_split": True,
    "locations": {
        "TX": {"city": "Dallas", "aliases": []},
        "PHX": {"city": "Phoenix", "aliases": []},
        "ID": {"city": "Boise", "aliases": []},
        "IL": {"city": "Chicago", "aliases": []},
        "LAS": {"city": "Las Vegas", "aliases": [], "is_local": True},
        "HOUSTON": {"city": "Houston", "aliases": ["HOU"], "is_local": True},
    },
}


class WarehouseIntentParserTests(unittest.TestCase):
    def parse(self, text):
        return parse_warehouse_intent_locally(text, POLICY)

    def test_no_requirement_recommends_and_asks_with_split_allowed(self):
        result = self.parse("FC\nJC Northwest\nNexa Ultra II 1 each")
        self.assertEqual(result.preferred_regions, [])
        self.assertEqual(result.allowed_regions, ["TX", "PHX", "ID", "IL"])
        self.assertEqual(result.confirmation_regions, ["TX", "PHX", "ID", "IL"])
        self.assertTrue(result.recommendation_required)
        self.assertTrue(result.confirmation_required)
        self.assertTrue(result.allow_split)

    def test_ordered_preference_and_other_warehouses_require_confirmation(self):
        result = self.parse("ID, PHX优先，其他仓库需确认")
        self.assertEqual(result.preferred_regions, ["ID", "PHX"])
        self.assertEqual(result.confirmation_regions, ["TX", "IL"])
        self.assertTrue(result.allow_split)

    def test_excluded_warehouse_is_not_allowed(self):
        result = self.parse("ID优先，PHX、TX都可，不要IL")
        self.assertEqual(result.preferred_regions, ["ID", "PHX", "TX"])
        self.assertEqual(result.excluded_regions, ["IL"])
        self.assertNotIn("IL", result.allowed_regions)

    def test_any_warehouse_uses_only_standard_non_local_regions(self):
        result = self.parse("Any warehouse is fine")
        self.assertEqual(result.allowed_regions, ["TX", "PHX", "ID", "IL"])
        self.assertNotIn("LAS", result.allowed_regions)
        self.assertNotIn("HOUSTON", result.allowed_regions)

    def test_city_and_short_aliases_resolve_to_regions(self):
        result = self.parse("Boise first, Phoenix second, HOU needs confirmation")
        self.assertEqual(result.preferred_regions, ["ID", "PHX"])
        self.assertEqual(result.confirmation_regions, ["HOUSTON", "TX", "IL"])

    def test_explicit_special_warehouse_is_preserved(self):
        result = self.parse("warehouse: ID_CENTRAL_FOR_SALE")
        self.assertEqual(result.explicit_warehouses, ["ID_CENTRAL_FOR_SALE"])
        self.assertEqual(result.preferred_regions, ["ID"])
        self.assertFalse(result.confirmation_required)

    def test_split_can_be_explicitly_disabled(self):
        result = self.parse("TX仓，不要拆仓")
        self.assertEqual(result.preferred_regions, ["TX"])
        self.assertFalse(result.allow_split)


if __name__ == "__main__":
    unittest.main()
