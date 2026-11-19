"""Pure warehouse-rule calculations using Supabase-provided configuration."""

from __future__ import annotations

import math
import re
from typing import Any, Iterable, Mapping


def delivery_method_number(value: Any) -> int | None:
    match = re.match(r"\s*(\d+)\s*\)?", str(value or ""))
    return int(match.group(1)) if match else None


def warehouse_region(warehouse: str) -> str:
    normalized = str(warehouse or "").strip().upper()
    return normalized.split("_", 1)[0] if normalized else ""


def _upper_values(values: Iterable[Any] | None) -> set[str]:
    return {str(value).strip().upper() for value in values or [] if str(value).strip()}


def is_local_warehouse(warehouse: str, policy: Mapping[str, Any]) -> bool:
    normalized = str(warehouse or "").strip().upper()
    local_regions = _upper_values(policy.get("local_regions"))
    return "_LOCAL_" in normalized or warehouse_region(normalized) in local_regions


def required_warehouse_suffix(delivery_method: Any, policy: Mapping[str, Any]) -> str | None:
    number = delivery_method_number(delivery_method)
    if number is None:
        return None
    pickup_numbers = {int(value) for value in policy.get("pickup_method_numbers", [])}
    suffixes = policy.get("warehouse_suffixes") or {}
    suffix = suffixes.get("pickup" if number in pickup_numbers else "sale")
    return str(suffix or "").strip().upper() or None


def warehouse_delivery_compatible(
    warehouse: str,
    delivery_method: Any,
    policy: Mapping[str, Any],
) -> bool:
    normalized = str(warehouse or "").strip().upper()
    if not normalized or delivery_method_number(delivery_method) is None:
        return False
    if is_local_warehouse(normalized, policy):
        return True
    suffix = required_warehouse_suffix(delivery_method, policy)
    return bool(suffix and normalized.endswith(suffix))


def warehouse_for_region(
    region: str,
    delivery_method: Any,
    policy: Mapping[str, Any],
) -> str:
    normalized_region = str(region or "").strip().upper()
    if normalized_region in _upper_values(policy.get("local_regions")):
        local_names = policy.get("local_warehouse_names") or {}
        configured = local_names.get(normalized_region)
        if configured:
            return str(configured).strip().upper()
        raise ValueError(f"No local warehouse is configured for {normalized_region}.")
    suffix = required_warehouse_suffix(delivery_method, policy)
    if not suffix:
        raise ValueError("Delivery method number is required.")
    return f"{normalized_region}{suffix}"


def _distance_miles(origin: tuple[float, float], destination: tuple[float, float]) -> float:
    lat1, lon1, lat2, lon2 = map(math.radians, (*origin, *destination))
    angle = 2 * math.asin(
        math.sqrt(
            math.sin((lat2 - lat1) / 2) ** 2
            + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
        )
    )
    return 3958.8 * angle


def recommend_warehouse_regions(
    candidates: Iterable[Mapping[str, Any]],
    *,
    customer_state: str | None,
    preferred_regions: Iterable[str] = (),
    locations: Mapping[str, Mapping[str, Any]],
    state_centers: Mapping[str, Iterable[float]] | None = None,
) -> list[dict[str, Any]]:
    """Rank regions using explicit preference, stock, then configured distance."""
    state = str(customer_state or "").strip().upper()
    origin_values = (state_centers or {}).get(state)
    origin = tuple(origin_values) if origin_values else None
    preferences = [str(region).strip().upper() for region in preferred_regions]
    ranked = []
    for candidate in candidates:
        region = str(candidate.get("region") or "").strip().upper()
        location = locations.get(region)
        if not location or bool(location.get("is_local")):
            continue
        available = float(candidate.get("available") or 0)
        coordinates = (location.get("latitude"), location.get("longitude"))
        has_coordinates = all(value is not None for value in coordinates)
        distance = (
            _distance_miles(origin, (float(coordinates[0]), float(coordinates[1])))
            if origin and has_coordinates
            else None
        )
        ranked.append(
            {
                **dict(candidate),
                "region": region,
                "city": location.get("city"),
                "state": location.get("state"),
                "distance_miles": round(distance) if distance is not None else None,
                "preference_rank": preferences.index(region) if region in preferences else len(preferences),
            }
        )
    return sorted(
        ranked,
        key=lambda row: (
            row["preference_rank"],
            0 if float(row.get("available") or 0) > 0 else 1,
            row["distance_miles"] if row["distance_miles"] is not None else float("inf"),
        ),
    )
