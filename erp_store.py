"""Supabase persistence boundary for ERP sales-order drafts."""

from __future__ import annotations

from typing import Any, Mapping

from supabase import Client

from sales_order_drafts import SalesOrderDraft


class ErpDraftStore:
    def __init__(self, client: Client):
        self.client = client

    def save_created_draft(
        self,
        draft: SalesOrderDraft,
        result: Mapping[str, Any],
    ) -> str:
        """Upsert one order group, draft, its lines, and an audit event."""
        self.client.table("erp_order_groups").upsert(
            {
                "id": draft.order_group_id,
                "customer_id": draft.customer_id,
                "customer_name": draft.customer_name,
                "reference_number": draft.reference_number or None,
                "order_date": draft.order_date,
                "salesperson_name": draft.salesperson_name,
                "delivery_method": draft.delivery_method,
                "shipment_date": draft.shipment_date,
                "notes": draft.notes or None,
                "status": "created_in_mock_zoho",
            },
            on_conflict="id",
        ).execute()

        response = self.client.table("erp_sales_order_drafts").upsert(
            {
                "order_group_id": draft.order_group_id,
                "provider": draft.provider,
                "organization_id": draft.organization_id,
                "warehouse": draft.warehouse,
                "location_id": draft.location_id,
                "customer_id": draft.customer_id,
                "customer_name": draft.customer_name,
                "reference_number": draft.reference_number or None,
                "order_date": draft.order_date,
                "salesperson_name": draft.salesperson_name,
                "delivery_method": draft.delivery_method,
                "shipment_date": draft.shipment_date,
                "notes": draft.notes or None,
                "currency_code": draft.currency_code,
                "pricebook_id": draft.pricebook_id or None,
                "payment_terms": draft.payment_terms,
                "payment_terms_label": draft.payment_terms_label,
                "status": str(result.get("status", "draft")),
                "subtotal": float(draft.subtotal),
                "tax_total": float(draft.tax_total),
                "total": float(draft.total),
                "idempotency_key": draft.idempotency_key,
                "external_salesorder_id": result.get("salesorder_id"),
                "external_salesorder_number": result.get("salesorder_number"),
                "payload_snapshot": draft.to_dict(),
            },
            on_conflict="idempotency_key",
        ).execute()
        draft_id = str(response.data[0]["id"])

        line_payload = [
            {
                "draft_id": draft_id,
                "line_number": index,
                "internal_sku": line.sku,
                "external_item_id": line.item_id,
                "quantity": float(line.quantity),
                "rate": float(line.rate),
                "tax_rate": float(line.tax_rate),
                "line_total": float(line.total),
            }
            for index, line in enumerate(draft.line_items, start=1)
        ]
        if line_payload:
            self.client.table("erp_sales_order_draft_items").upsert(
                line_payload,
                on_conflict="draft_id,line_number",
            ).execute()

        self.client.table("erp_sales_order_events").insert(
            {
                "draft_id": draft_id,
                "event_type": (
                    "mock_draft_reused"
                    if result.get("already_existed")
                    else "mock_draft_created"
                ),
                "event_data": {
                    "external_salesorder_id": result.get("salesorder_id"),
                    "external_salesorder_number": result.get("salesorder_number"),
                },
            }
        ).execute()
        return draft_id
