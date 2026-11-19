"""One-time import of ignored JSONL order history into evaluation_cases."""

from __future__ import annotations

import argparse
import json
import tomllib
from pathlib import Path

from evaluation_store import EvaluationStore


def load_json_lines(path: Path) -> list[dict]:
    rows = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSON on line {line_number} of {path.name}.") from exc
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("history", type=Path)
    parser.add_argument("--secrets", required=True, type=Path)
    args = parser.parse_args()
    with args.secrets.open("rb") as handle:
        settings = tomllib.load(handle)["supabase"]
    store = EvaluationStore.from_settings(settings)
    inserted = 0
    skipped = 0
    for row in load_json_lines(args.history):
        raw_input = str(row.get("order_detail") or "")
        record_id = str(row.get("record_id") or "").strip()
        if not raw_input.strip() or not record_id:
            skipped += 1
            continue
        existing = store.find_imported_case(
            raw_input,
            dataset="local_order_history",
            external_id=record_id,
        )
        if existing:
            skipped += 1
            continue
        store.create_case(
            raw_input,
            source_type="text",
            ai_enabled=bool(row.get("use_ai")),
            status="pending",
            input_metadata={
                "dataset": "local_order_history",
                "external_id": record_id,
                "original_submitted_at_utc": row.get("submitted_at_utc"),
            },
        )
        inserted += 1
    print(f"Imported {inserted} order-history rows; skipped {skipped}.")


if __name__ == "__main__":
    main()
