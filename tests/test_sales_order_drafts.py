from datetime import date
from decimal import Decimal
import unittest

from mock_zoho_books import MockZohoBooksProvider
from sales_order_drafts import (
    build_sales_order_drafts,
    normalize_allocations,
    validate_sales_order_draft,
)


class SalesOrderDraftTests(unittest.TestCase):
    def test_allocations_are_grouped_by_warehouse_and_sku(self):
        rows = [
            {"Warehouse": "TX_SALE", "Order SKU": "C-ONE", "Quantity": 1},
            {"Warehouse": "TX_SALE", "Order SKU": "c-one", "Quantity": 0.5},
            {"Warehouse": "IL_SALE", "Order SKU": "C-TWO", "Quantity": 2},
        ]

        self.assertEqual(
            normalize_allocations(rows),
            [
                {
                    "warehouse": "TX_SALE",
                    "delivery_method": "",
                    "sku": "C-ONE",
                    "quantity": Decimal("1.5"),
                },
                {
                    "warehouse": "IL_SALE",
                    "delivery_method": "",
                    "sku": "C-TWO",
                    "quantity": Decimal("2"),
                },
            ],
        )

    def test_builder_creates_one_draft_per_warehouse(self):
        provider = MockZohoBooksProvider()
        drafts = build_sales_order_drafts(
            [
                {"Warehouse": "TX_SALE", "Order SKU": "C-ONE", "Quantity": 1},
                {"Warehouse": "IL_SALE", "Order SKU": "C-TWO", "Quantity": 2},
            ],
            provider=provider,
            salesperson_name="Alex Chen",
            customer_name="Demo customer",
            reference_number="PO-1001",
            delivery_method="Delivery",
            order_date=date(2026, 11, 15),
            shipment_date=date(2026, 11, 18),
        )

        self.assertEqual(len(drafts), 2)
        self.assertEqual(
            {draft.warehouse for draft in drafts},
            {"TX_SALE", "IL_SALE"},
        )
        self.assertEqual(len({draft.order_group_id for draft in drafts}), 1)
        self.assertTrue(all(draft.reference_number == "PO-1001" for draft in drafts))
        self.assertTrue(all(draft.salesperson_name == "Alex Chen" for draft in drafts))
        self.assertTrue(all(draft.delivery_method == "Delivery" for draft in drafts))
        self.assertTrue(all(draft.shipment_date == "2026-11-18" for draft in drafts))
        self.assertTrue(all(not validate_sales_order_draft(draft) for draft in drafts))

    def test_same_warehouse_with_two_delivery_methods_creates_two_drafts(self):
        drafts = build_sales_order_drafts(
            [
                {
                    "Warehouse": "ID_PICK_UP",
                    "Delivery Method": "1) Customer Pickup",
                    "Order SKU": "C-ONE",
                    "Quantity": 1,
                },
                {
                    "Warehouse": "ID_PICK_UP",
                    "Delivery Method": "2) Other Pickup",
                    "Order SKU": "C-TWO",
                    "Quantity": 1,
                },
            ],
            provider=MockZohoBooksProvider(),
            salesperson_name="Alex Chen",
            customer_name="Demo customer",
        )
        self.assertEqual(len(drafts), 2)
        self.assertEqual(
            {draft.delivery_method for draft in drafts},
            {"1) Customer Pickup", "2) Other Pickup"},
        )

    def test_mock_creation_is_idempotent(self):
        provider = MockZohoBooksProvider()
        draft = build_sales_order_drafts(
            [{"Warehouse": "TX_SALE", "Order SKU": "C-ONE", "Quantity": 1}],
            provider=MockZohoBooksProvider(),
            salesperson_name="Alex Chen",
            customer_name="Demo customer",
            reference_number="PO-1001",
            delivery_method="Delivery",
        )[0]

        first = provider.create_sales_order_draft(draft)
        second = provider.create_sales_order_draft(draft)

        self.assertEqual(first["salesorder_id"], second["salesorder_id"])
        self.assertFalse(first["already_existed"])
        self.assertTrue(second["already_existed"])

    def test_mock_provider_uses_selected_supabase_customer(self):
        customer = {
            "customer_id": "2928657000006493239",
            "customer_name": "VYPE VAPOR",
            "pricebook_id": "VIP-NV",
            "payment_terms": 45,
            "payment_terms_label": "Net 45",
            "shipping_address": {"address": "6676 Escondido St Unit 5"},
        }
        draft = build_sales_order_drafts(
            [{"Warehouse": "ID_SALE", "Order SKU": "C-ONE", "Quantity": 1}],
            provider=MockZohoBooksProvider(customer=customer),
            customer_name="VYPE VAPOR",
            salesperson_name="Xiaowen Wu_(Aven)",
            reference_number="PO-1002",
            delivery_method="8) Any Truck Delivery By BOL",
        )[0]

        self.assertEqual(draft.customer_id, customer["customer_id"])
        self.assertEqual(draft.pricebook_id, "VIP-NV")
        self.assertEqual(draft.payment_terms, 45)
        self.assertEqual(
            draft.shipping_address["address"],
            "6676 Escondido St Unit 5",
        )

    def test_customer_is_required(self):
        with self.assertRaisesRegex(ValueError, "Customer name is required"):
            build_sales_order_drafts(
                [{"Warehouse": "TX_SALE", "Order SKU": "C-ONE", "Quantity": 1}],
                provider=MockZohoBooksProvider(),
                customer_name="",
            )

    def test_sales_and_delivery_method_are_required(self):
        base = {
            "allocation_rows": [
                {"Warehouse": "TX_SALE", "Order SKU": "C-ONE", "Quantity": 1}
            ],
            "provider": MockZohoBooksProvider(),
            "customer_name": "Demo customer",
            "salesperson_name": "Alex Chen",
            "reference_number": "PO-1001",
            "delivery_method": "Delivery",
        }
        for field, message in (
            ("salesperson_name", "Sales name is required"),
            ("delivery_method", "Delivery method is required"),
        ):
            values = dict(base)
            values[field] = ""
            with self.subTest(field=field):
                with self.assertRaisesRegex(ValueError, message):
                    build_sales_order_drafts(**values)

    def test_reference_is_optional(self):
        drafts = build_sales_order_drafts(
            [{"Warehouse": "TX_SALE", "Order SKU": "C-ONE", "Quantity": 1}],
            provider=MockZohoBooksProvider(),
            customer_name="Demo customer",
            salesperson_name="Alex Chen",
            reference_number="",
            delivery_method="Delivery",
        )
        self.assertEqual(drafts[0].reference_number, "")
        self.assertEqual(validate_sales_order_draft(drafts[0]), [])


if __name__ == "__main__":
    unittest.main()
