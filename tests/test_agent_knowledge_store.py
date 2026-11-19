import unittest

from agent_knowledge_store import normalize_sku_family


class AgentKnowledgeStoreTests(unittest.TestCase):
    def test_normalize_case_and_box_skus(self):
        self.assertEqual(normalize_sku_family("C-GBPX250-BRI"), "GBPX250")
        self.assertEqual(normalize_sku_family("B-YNGBMP60-MM"), "YNGBMP60")

    def test_normalize_plain_family(self):
        self.assertEqual(normalize_sku_family(" PEGBPX25-WI "), "PEGBPX25")


if __name__ == "__main__":
    unittest.main()
