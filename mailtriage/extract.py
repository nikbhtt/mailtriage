"""Parse raw emails, strip quoted replies and signatures, and pull out the IDs an agent needs."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from email import message_from_string, policy
from email.utils import parseaddr

ORDER_RE = re.compile(r"\b(?:order|ord|order\s*(?:no|number|#))[\s#:.-]*([A-Z]{0,3}-?\d{5,10})\b", re.I)
HASH_ID_RE = re.compile(r"#\s?(\d{5,10})\b")
INVOICE_RE = re.compile(r"\b(?:invoice|inv)[\s#:.-]*(INV-?\d{4,10}|\d{5,10})\b", re.I)
TRACKING_RE = re.compile(r"\b(1Z[0-9A-Z]{16}|[A-Z]{2}\d{9}[A-Z]{2})\b")
AMOUNT_RE = re.compile(r"(?:₹|Rs\.?|INR|\$|USD|€|EUR|£)\s?(\d{1,3}(?:,\d{2,3})*(?:\.\d{1,2})?|\d+(?:\.\d{1,2})?)", re.I)

QUOTE_MARKERS = [
    re.compile(r"^On .{5,200} wrote:\s*$", re.M),
    re.compile(r"^-{2,}\s*Original Message\s*-{2,}", re.M | re.I),
    re.compile(r"^From: .+$\n^(Sent|Date): ", re.M),
]
SIGNATURE_MARKERS = [re.compile(r"^-- ?$", re.M), re.compile(r"^Sent from my (iPhone|Android|phone)", re.M | re.I)]


@dataclass
class Entities:
    order_ids: list[str] = field(default_factory=list)
    invoice_ids: list[str] = field(default_factory=list)
    tracking_numbers: list[str] = field(default_factory=list)
    amounts: list[str] = field(default_factory=list)


@dataclass
class ParsedEmail:
    sender: str
    subject: str
    body: str


def _unique(items):
    seen, out = set(), []
    for i in items:
        if i not in seen:
            seen.add(i)
            out.append(i)
    return out


def clean_body(body: str) -> str:
    """Return only the new text the customer wrote: drop quoted replies, '>' lines and signatures."""
    cut = len(body)
    for rx in QUOTE_MARKERS + SIGNATURE_MARKERS:
        m = rx.search(body)
        if m:
            cut = min(cut, m.start())
    lines = [ln for ln in body[:cut].splitlines() if not ln.lstrip().startswith(">")]
    return "\n".join(lines).strip()


def extract_entities(text: str) -> Entities:
    orders = [m.upper() for m in ORDER_RE.findall(text)] + HASH_ID_RE.findall(text)
    invoices = [m.upper() for m in INVOICE_RE.findall(text)]
    orders = [o for o in orders if o not in invoices and "INV" not in o]
    return Entities(
        order_ids=_unique(orders),
        invoice_ids=_unique(invoices),
        tracking_numbers=_unique(TRACKING_RE.findall(text)),
        amounts=_unique(AMOUNT_RE.findall(text)),
    )


def parse_email(raw: str) -> ParsedEmail:
    """Parse an RFC 822 message (.eml text). Plain text without headers is treated as the body."""
    if not re.match(r"^[A-Za-z-]+: ", raw):
        return ParsedEmail(sender="", subject="", body=raw)
    msg = message_from_string(raw, policy=policy.default)
    part = msg.get_body(preferencelist=("plain", "html"))
    body = part.get_content() if part is not None else ""
    if part is not None and part.get_content_type() == "text/html":
        body = re.sub(r"<[^>]+>", " ", body)
    return ParsedEmail(sender=parseaddr(msg.get("From", ""))[1].lower(), subject=str(msg.get("Subject", "")), body=body)
