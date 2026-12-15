"""Keyword rules: cheap, explainable, and they win when they fire strongly."""
from __future__ import annotations

import re
from dataclasses import dataclass

DEFAULT_RULES: dict[str, list[str]] = {
    "refund": [r"\brefund(ed|s)?\b", r"\bmoney back\b", r"\breturn(ing)? (the|my|this) (item|order|product)\b"],
    "shipping": [r"\bnot (yet )?(arrived|delivered|received)\b", r"\btracking\b", r"\bwhere is my (order|package|parcel)\b", r"\bdelivery\b"],
    "billing": [r"\bcharged twice\b", r"\bdouble charge", r"\binvoice\b", r"\bbilling\b", r"\bgst\b"],
    "account": [r"\b(reset|forgot) (my )?password\b", r"\bcan'?t (log ?in|sign ?in)\b", r"\blocked out\b", r"\b2fa\b|\botp\b"],
    "product_question": [r"\bwarranty\b", r"\b(back )?in stock\b", r"\bavailable in\b", r"\b(bigger|larger|smaller) size\b", r"\bdoes (it|the [\w ]{2,20}) (work|come)\b"],
    "cancellation": [r"\bcancel(l?ation)? (my )?(order|subscription|plan)\b", r"\bunsubscribe from (the )?plan\b"],
}

URGENT = [r"\burgent(ly)?\b", r"\basap\b", r"\bimmediately\b", r"\btoday\b", r"\bstill (waiting|not)\b", r"\bthird time\b|\b3rd time\b"]
ESCALATE = [r"\blawyer\b|\blegal action\b|\bconsumer court\b", r"\bchargeback\b", r"\bfraud(ulent)?\b", r"\bdata breach\b", r"\bsocial media\b|\btwitter\b|\breview everywhere\b"]


@dataclass
class RuleHit:
    category: str
    score: int
    matches: list[str]


def _compile(pats):
    return [re.compile(p, re.I) for p in pats]


class RuleSet:
    def __init__(self, rules: dict[str, list[str]] | None = None):
        self.rules = {k: _compile(v) for k, v in (rules or DEFAULT_RULES).items()}
        self.urgent = _compile(URGENT)
        self.escalate = _compile(ESCALATE)

    def classify(self, text: str) -> RuleHit | None:
        best: RuleHit | None = None
        for cat, pats in self.rules.items():
            found = [m.group(0) for p in pats for m in [p.search(text)] if m]
            if found and (best is None or len(found) > best.score):
                best = RuleHit(cat, len(found), found)
        return best

    def urgency_signals(self, text: str) -> list[str]:
        return [m.group(0).lower() for p in self.urgent for m in [p.search(text)] if m]

    def escalation_signals(self, text: str) -> list[str]:
        return [m.group(0).lower() for p in self.escalate for m in [p.search(text)] if m]
