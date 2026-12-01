"""Provider-neutral sales-order draft models and allocation conversion."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Iterable, Mapping, Protocol
from uuid import uuid4


MONEY_QUANTUM = Decimal("0.01")


def money(value: Any) -> Decimal:
    """Return a currency-safe decimal rounded to cents."""
    return Decimal(str(value or 0)).quantize(MONEY_QUANTUM, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class SalesOrderLine:
    sku: str
    quantity: Decimal
    item_id: str
    rate: Decimal
    tax_rate: Decimal = Decimal("0")

    @property
    def subtotal(self) -> Decimal:
        return money(self.quantity * self.rate)

    @property
    def tax_total(self) -> Decimal:
        return money(self.subtotal * self.tax_rate / Decimal("100"))

    @property
    def total(self) -> Decimal:
        return money(self.subtotal + self.tax_total)


@dataclass
class SalesOrderDraft:
    order_group_id: str
    organization_id: str
    customer_id: str
    customer_name: str
    warehouse: str
    location_id: str
    order_date: str
    reference_number: str = ""
    salesperson_name: str = ""
    delivery_method: str = ""
    shipment_date: str = ""
    notes: str = ""
    currency_code: str = "USD"
    pricebook_id: str = ""
    payment_terms: int = 30
    payment_terms_label: str = "Net 30"
    shipping_address: Mapping[str, Any] = field(default_factory=dict)
    line_items: list[SalesOrderLine] = field(default_factory=list)
    provider: str = "mock_zoho_books"
    shipping_charge: Decimal = Decimal("0")

    @property
    def subtotal(self) -> Decimal:
        return money(sum((line.subtotal for line in self.line_items), Decimal("0")))

    @property
    def tax_total(self) -> Decimal:
        return money(sum((line.tax_total for line in self.line_items), Decimal("0")))

    @property
    def total(self) -> Decimal:
        return money(self.subtotal + self.tax_total + self.shipping_charge)

    @property
    def idempotency_key(self) -> str:
        """Identify the same logical warehouse draft across retries."""
        identity = {
            "organization_id": self.organization_id,
            "customer_id": self.customer_id,
            "reference_number": self.reference_number.strip().upper(),
            "order_date": self.order_date,
            "delivery_method": self.delivery_method.strip().upper(),
            "warehouse": self.warehouse.strip().upper(),
            **({"shipping_charge": str(self.shipping_charge)} if self.shipping_charge else {}),
            "items": sorted(
                (line.sku.strip().upper(), str(line.quantity))
                for line in self.line_items
            ),
        }
        payload = json.dumps(identity, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["shipping_charge"] = str(self.shipping_charge)
        for item in payload["line_items"]:
            for key in ("quantity", "rate", "tax_rate"):
                item[key] = str(item[key])
        payload.update(
            {
                "subtotal": str(self.subtotal),
                "tax_total": str(self.tax_total),
                "total": str(self.total),
                "idempotency_key": self.idempotency_key,
            }
        )
        return payload


class ZohoBooksDraftProvider(Protocol):
    organization_id: str

    def resolve_customer(self, customer_name: str) -> Mapping[str, Any]: ...

    def resolve_location(self, warehouse: str) -> Mapping[str, Any]: ...

    def resolve_item(self, sku: str, customer: Mapping[str, Any]) -> Mapping[str, Any]: ...

    def create_sales_order_draft(self, draft: SalesOrderDraft) -> Mapping[str, Any]: ...


def _positive_decimal(value: Any, *, field_name: str) -> Decimal:
    try:
        result = Decimal(str(value))
    except Exception as exc:
        raise ValueError(f"Invalid {field_name}: {value!r}") from exc
    if result <= 0:
        raise ValueError(f"{field_name} must be greater than zero.")
    return result


def normalize_allocations(rows: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Group rows by warehouse, delivery method, and final order SKU."""
    grouped: dict[tuple[str, str, str], Decimal] = {}
    for row in rows:
        warehouse = str(row.get("Warehouse", "") or "").strip()
        sku = str(row.get("Order SKU", "") or "").strip().upper()
        delivery_method = str(row.get("Delivery Method", "") or "").strip()
        if not warehouse or not sku:
            continue
        quantity = _positive_decimal(row.get("Quantity"), field_name="Quantity")
        key = (warehouse, delivery_method, sku)
        grouped[key] = grouped.get(key, Decimal("0")) + quantity
    return [
        {
            "warehouse": warehouse,
            "delivery_method": row_delivery_method,
            "sku": sku,
            "quantity": quantity,
        }
        for (warehouse, row_delivery_method, sku), quantity in grouped.items()
    ]


def build_sales_order_drafts(
    allocation_rows: Iterable[Mapping[str, Any]],
    *,
    provider: ZohoBooksDraftProvider,
    customer_name: str,
    salesperson_name: str = "",
    reference_number: str = "",
    delivery_method: str = "",
    order_date: date | str | None = None,
    shipment_date: date | str | None = None,
    notes: str = "",
    order_group_id: str | None = None,
    shipping_charge: Any = 0,
) -> list[SalesOrderDraft]:
    """Create one provider-neutral draft per warehouse."""
    customer_name = str(customer_name or "").strip()
    if not customer_name:
        raise ValueError("Customer name is required.")
    salesperson_name = str(salesperson_name or "").strip()
    if not salesperson_name:
        raise ValueError("Sales name is required.")
    reference_number = str(reference_number or "").strip()
    delivery_method = str(delivery_method or "").strip()

    normalized = normalize_allocations(allocation_rows)
    if not normalized:
        raise ValueError("No positive warehouse allocations are available.")
    if not delivery_method and any(not row["delivery_method"] for row in normalized):
        raise ValueError("Delivery method is required.")

    customer = provider.resolve_customer(customer_name)
    group_id = order_group_id or str(uuid4())
    date_value = order_date or date.today()
    order_date_text = date_value.isoformat() if hasattr(date_value, "isoformat") else str(date_value)
    shipment_date_value = shipment_date or date_value
    shipment_date_text = (
        shipment_date_value.isoformat()
        if hasattr(shipment_date_value, "isoformat")
        else str(shipment_date_value)
    )
    by_order: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for row in normalized:
        row_delivery_method = row["delivery_method"] or delivery_method
        if not row_delivery_method:
            raise ValueError("Delivery method is required for every allocation.")
        by_order.setdefault((row["warehouse"], row_delivery_method), []).append(row)

    drafts = []
    shipping_cents = int(money(shipping_charge) * 100)
    base_cents, remainder = divmod(shipping_cents, len(by_order))
    for index, ((warehouse, draft_delivery_method), warehouse_rows) in enumerate(sorted(by_order.items())):
        location = provider.resolve_location(warehouse)
        lines = []
        for row in warehouse_rows:
            item = provider.resolve_item(row["sku"], customer)
            lines.append(
                SalesOrderLine(
                    sku=row["sku"],
                    quantity=row["quantity"],
                    item_id=str(item["item_id"]),
                    rate=money(item["rate"]),
                    tax_rate=Decimal(str(item.get("tax_rate", 0))),
                )
            )
        drafts.append(
            SalesOrderDraft(
                order_group_id=group_id,
                organization_id=str(provider.organization_id),
                customer_id=str(customer["customer_id"]),
                customer_name=str(customer.get("customer_name", customer_name)),
                warehouse=warehouse,
                location_id=str(location["location_id"]),
                order_date=order_date_text,
                reference_number=reference_number,
                salesperson_name=salesperson_name,
                delivery_method=draft_delivery_method,
                shipment_date=shipment_date_text,
                notes=str(notes or "").strip(),
                currency_code=str(customer.get("currency_code", "USD")),
                pricebook_id=str(customer.get("pricebook_id", "")),
                payment_terms=int(customer.get("payment_terms", 30)),
                payment_terms_label=str(customer.get("payment_terms_label", "Net 30")),
                shipping_address=dict(customer.get("shipping_address") or {}),
                line_items=lines,
                shipping_charge=Decimal(base_cents + (index < remainder)) / 100,
            )
        )
    return drafts


def validate_sales_order_draft(draft: SalesOrderDraft) -> list[str]:
    """Return blocking validation errors for one draft."""
    errors = []
    required_values = {
        "organization": draft.organization_id,
        "customer": draft.customer_id,
        "warehouse location": draft.location_id,
        "order date": draft.order_date,
        "sales name": draft.salesperson_name,
        "delivery method": draft.delivery_method,
        "shipment date": draft.shipment_date,
    }
    for label, value in required_values.items():
        if not str(value or "").strip():
            errors.append(f"Missing {label}.")
    if not draft.line_items:
        errors.append("Draft has no line items.")
    for line in draft.line_items:
        if not line.item_id:
            errors.append(f"{line.sku}: missing Zoho item mapping.")
        if line.quantity <= 0:
            errors.append(f"{line.sku}: quantity must be greater than zero.")
        if line.rate <= 0:
            errors.append(f"{line.sku}: price must be greater than zero.")
    return errors
