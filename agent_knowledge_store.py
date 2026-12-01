"""Supabase boundary for editable Agent knowledge and business rules."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from supabase import Client
else:
    Client = Any


def normalize_sku_family(sku: str) -> str:
    """Return the SKU family portion without package and flavor markers."""
    value = str(sku or "").strip().upper()
    value = re.sub(r"^[BC]-", "", value)
    return value.split("-", 1)[0]


class AgentKnowledgeStore:
    """Read editable business rules from Supabase instead of source code."""

    def __init__(self, client: Client):
        self.client = client

    def list_active_rules(self, rule_type: str) -> list[dict[str, Any]]:
        response = (
            self.client.table("agent_knowledge_rules")
            .select("*")
            .eq("rule_type", rule_type)
            .eq("is_active", True)
            .order("priority")
            .order("canonical_name")
            .execute()
        )
        return list(response.data or [])

    def find_allocation_product_family(self, sku: str) -> dict[str, Any] | None:
        family = normalize_sku_family(sku)
        for rule in self.list_active_rules("allocation_product_family"):
            prefixes = {
                str(prefix).strip().upper()
                for prefix in rule.get("sku_prefixes") or []
            }
            if family in prefixes:
                return rule
        return None

    def load_warehouse_delivery_config(self) -> dict[str, Any]:
        """Build deterministic warehouse policy from active Supabase rules."""
        policy_rules = self.list_active_rules("warehouse_delivery_policy")
        if len(policy_rules) != 1:
            raise ValueError(
                "Exactly one active warehouse delivery policy is required in Supabase."
            )
        policy = dict(policy_rules[0].get("rule_value") or {})
        required_fields = {
            "pickup_method_numbers",
            "standard_regions",
            "local_regions",
            "warehouse_suffixes",
            "ignored_markers",
        }
        missing = sorted(required_fields - set(policy))
        if missing:
            raise ValueError(
                "Warehouse delivery policy is missing: " + ", ".join(missing)
            )

        locations = {}
        for rule in self.list_active_rules("warehouse_location"):
            value = dict(rule.get("rule_value") or {})
            region = str(value.get("region") or rule.get("canonical_name") or "").strip().upper()
            if not region:
                continue
            value["region"] = region
            value["aliases"] = list(rule.get("aliases") or [])
            locations[region] = value
        if not locations:
            raise ValueError("No active warehouse locations were found in Supabase.")

        policy["locations"] = locations
        policy["local_warehouse_names"] = {
            region: str(location.get("warehouse_name") or "").strip().upper()
            for region, location in locations.items()
            if bool(location.get("is_local")) and location.get("warehouse_name")
        }
        return policy
