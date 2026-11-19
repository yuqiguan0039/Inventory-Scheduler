"""Re-run confirmed Supabase cases through the current local parser."""

from __future__ import annotations

import argparse
import collections
import json
import tomllib
from pathlib import Path

from evaluation_store import EvaluationStore
from run_parser_regressions import load_parser_namespace


PROJECT_DIR = Path(__file__).resolve().parent


def fetch_all(table, columns, page_size=500):
    rows = []
    start = 0
    while True:
        page = (
            table.select(columns)
            .range(start, start + page_size - 1)
            .execute()
            .data
            or []
        )
        rows.extend(page)
        if len(page) < page_size:
            return rows
        start += page_size


def aggregate(rows, sku_key, quantity_key):
    totals = collections.defaultdict(float)
    for row in rows:
        sku = str(row.get(sku_key) or "").strip().upper()
        try:
            quantity = float(row.get(quantity_key) or 0)
        except (TypeError, ValueError):
            continue
        if sku and quantity > 0:
            totals[sku] += quantity
    return dict(totals)


def evaluate(include_details=False):
    with (PROJECT_DIR / ".streamlit" / "secrets.toml").open("rb") as handle:
        settings = tomllib.load(handle)["supabase"]
    store = EvaluationStore.from_settings(settings)
    cases = fetch_all(
        store.client.table("evaluation_cases"),
        "id,status,raw_input,input_metadata,created_at",
    )
    items = fetch_all(
        store.client.table("evaluation_items"),
        "case_id,line_number,confirmed_sku,confirmed_quantity",
    )
    confirmed_cases = {
        str(case["id"]): case
        for case in cases
        if case.get("status") == "confirmed"
    }
    expected_by_case = collections.defaultdict(list)
    for item in items:
        case_id = str(item.get("case_id"))
        if case_id in confirmed_cases and item.get("confirmed_sku"):
            expected_by_case[case_id].append(item)

    parser = load_parser_namespace()
    catalog, catalog_error = parser["load_product_catalog"](
        str(parser["DEFAULT_PRODUCT_CATALOG_PATH"])
    )
    if catalog_error:
        raise RuntimeError(catalog_error)

    results = []
    totals = collections.Counter()
    for case_id, expected_items in expected_by_case.items():
        case = confirmed_cases[case_id]
        expected = aggregate(
            expected_items,
            "confirmed_sku",
            "confirmed_quantity",
        )
        rows, parser_name, review_rows = parser["parse_demand_with_local_fallback"](
            str(case.get("raw_input") or ""),
            catalog,
        )
        predicted = aggregate(rows, "SKU", "Quantity")
        expected_skus = set(expected)
        predicted_skus = set(predicted)
        correct_skus = expected_skus & predicted_skus
        quantity_correct = {
            sku
            for sku in correct_skus
            if abs(expected[sku] - predicted[sku]) < 1e-9
        }
        exact = expected == predicted
        totals.update(
            cases=1,
            exact_cases=int(exact),
            expected_skus=len(expected_skus),
            predicted_skus=len(predicted_skus),
            correct_skus=len(correct_skus),
            quantity_correct=len(quantity_correct),
        )
        if include_details and not exact:
            metadata = case.get("input_metadata") or {}
            results.append(
                {
                    "case_id": case_id,
                    "title": metadata.get("title"),
                    "dataset": metadata.get("dataset"),
                    "parser": parser_name,
                    "missing": sorted(expected_skus - predicted_skus),
                    "extra": sorted(predicted_skus - expected_skus),
                    "quantity_wrong": sorted(correct_skus - quantity_correct),
                    "review_count": sum(
                        bool(row.get("Need Review")) for row in review_rows
                    ),
                }
            )

    summary = {
        "confirmed_cases": totals["cases"],
        "expected_unique_sku_items": totals["expected_skus"],
        "predicted_unique_sku_items": totals["predicted_skus"],
        "correct_sku_items": totals["correct_skus"],
        "quantity_correct_items": totals["quantity_correct"],
        "sku_recall": (
            totals["correct_skus"] / totals["expected_skus"]
            if totals["expected_skus"]
            else 0
        ),
        "sku_precision": (
            totals["correct_skus"] / totals["predicted_skus"]
            if totals["predicted_skus"]
            else 0
        ),
        "sku_quantity_accuracy": (
            totals["quantity_correct"] / totals["expected_skus"]
            if totals["expected_skus"]
            else 0
        ),
        "exact_cases": totals["exact_cases"],
        "exact_case_accuracy": (
            totals["exact_cases"] / totals["cases"] if totals["cases"] else 0
        ),
    }
    return {"summary": summary, "failed_cases": results}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--details",
        action="store_true",
        help="Include missing, extra, and quantity-error details for failed cases.",
    )
    args = parser.parse_args()
    print(json.dumps(evaluate(include_details=args.details), indent=2))


if __name__ == "__main__":
    main()
