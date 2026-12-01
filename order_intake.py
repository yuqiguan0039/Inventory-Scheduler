"""Read order documents and resolve conservative header prefills."""

import re
from html import unescape
from io import BytesIO


def read_order_pdf(data):
    from pypdf import PdfReader

    text = "\n".join(page.extract_text() or "" for page in PdfReader(BytesIO(data)).pages)
    if not text.strip():
        raise ValueError("This PDF has no text layer. Upload its pages as images for OCR.")
    return text


def extract_order_header(source, master):
    lines = [line.strip() for line in unescape(source).splitlines() if line.strip()]
    customers = master["customers"]
    entities = {row["entity"].casefold() for row in customers if row.get("entity")}
    def value(labels):
        match = re.search(rf"(?im)^\s*(?:{labels})\s*[:：]\s*(.+)$", source)
        return match.group(1).strip() if match else ""

    entity = value("entity|ou|主体").casefold()
    if not entity:
        codes = {line.casefold() for line in lines if line.casefold() in entities}
        entity = next(iter(codes)) if len(codes) == 1 else ""
    scoped = [row for row in customers if not entity or str(row.get("entity")).casefold() == entity]
    customer_hint = value("customer(?: name)?|客户")
    candidates = [customer_hint] if customer_hint else list(dict.fromkeys(lines[:6] + lines[-6:]))
    matches = [
        row for row in scoped
        if row.get("display_name") and any(
            hint.casefold() == row["display_name"].casefold() for hint in candidates
        )
    ]
    if not matches:
        matches = [
            row for row in scoped if row.get("display_name") and any(
                len(hint) >= 3 and row["display_name"].casefold().startswith(hint.casefold() + " ")
                for hint in candidates
            )
        ]
    dm = value("delivery method|dm|配送方式")
    if not dm:
        numbered_dm = re.search(r"(?im)^\s*(?:delivery method|dm|配送方式)\s+(\d+)\b", source)
        if numbered_dm:
            dm = numbered_dm.group(1)
    if not dm:
        dm = next((phrase for phrase in ("any bol", "old dominion", "customer provide bol")
                   if re.search(r"(?i)\b" + phrase + r"\b", source)), "")
    number = re.match(r"^\d+\b", dm)
    methods = [
        row["display_label"] for row in master["delivery_methods"]
        if dm and (dm.casefold() in row["display_label"].casefold()
                   or (number and str(row["method_number"]) == number.group()
                       and not dm[number.end():].strip(" )")))
    ]
    if dm.casefold() == "any bol":
        methods = [row["display_label"] for row in master["delivery_methods"]
                   if "any truck delivery by bol" in row["display_label"].casefold()]
    price = value("price list|price|价格")
    if not price and re.search(r"(?i)(?<![a-z0-9])vip(?![a-z0-9])", source):
        price = "VIP"
    prices = [row["price_list_name"] for row in master["price_lists"]
              if price and row["price_list_name"].casefold() == price.casefold()]
    sales_hint = value("sales person|salesperson|sales name|销售")
    salespeople = [row["salesperson_name"] for row in master["salespersons"]
                   if sales_hint.casefold() == row["salesperson_name"].casefold()]
    shipping = re.search(r"(?im)^\s*(?:shipping charge|shipping|运费)\s*[:：]?\s*\$?(\d+(?:\.\d+)?)\s*$", source)
    return {
        "customer_id": str(matches[0]["customer_id"]) if len(matches) == 1 else None,
        "delivery_method": methods[0] if len(methods) == 1 else None,
        "reference_number": value("reference(?: number)?|customer po|po"),
        "price_list": prices[0] if len(prices) == 1 else None,
        "salesperson": salespeople[0] if len(salespeople) == 1 else None,
        "shipping_charge": float(shipping.group(1)) if shipping else
        (0.0 if re.search(r"无运费|(?i:no shipping charge|free shipping)", source) else None),
    }
