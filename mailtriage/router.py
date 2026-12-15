"""Combine rules, model and entity extraction into one routing decision per email."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field

from .extract import Entities, clean_body, extract_entities, parse_email
from .model import TextModel
from .rules import RuleSet
from .synth import generate

DEFAULT_QUEUES = {
    "refund": "returns",
    "shipping": "logistics",
    "billing": "finance",
    "account": "tech_support",
    "cancellation": "orders",
    "product_question": "presales",
}


@dataclass
class TriageConfig:
    queues: dict[str, str] = field(default_factory=lambda: dict(DEFAULT_QUEUES))
    min_model_confidence: float = 0.55
    vip_domains: list[str] = field(default_factory=list)
    human_queue: str = "needs_human"
    escalation_queue: str = "escalations"


@dataclass
class Decision:
    category: str
    queue: str
    priority: str
    confidence: float
    source: str
    reasons: list[str]
    entities: Entities

    def to_dict(self) -> dict:
        return asdict(self)


class Triage:
    def __init__(self, config: TriageConfig | None = None, rules: RuleSet | None = None, model: TextModel | None = None):
        self.config = config or TriageConfig()
        self.rules = rules or RuleSet()
        if model is None:
            rows = generate()
            model = TextModel().fit([t for t, _ in rows], [l for _, l in rows])
        self.model = model

    def triage_text(self, text: str, sender: str = "", subject: str = "") -> Decision:
        body = clean_body(text)
        full = f"{subject}\n{body}".strip()
        ents = extract_entities(full)
        reasons: list[str] = []

        hit = self.rules.classify(full)
        if hit and hit.score >= 2:
            category, confidence, source = hit.category, 0.95, "rules"
            reasons.append(f"rules matched: {', '.join(hit.matches)}")
        else:
            label, prob, words = self.model.predict(full)
            if hit and hit.category == label:
                prob = max(prob, 0.8)
                reasons.append(f"rule and model agree ({hit.matches[0]})")
            category, confidence, source = label, round(prob, 3), "model"
            if words:
                reasons.append(f"model keywords: {', '.join(words)}")

        queue = self.config.queues.get(category, self.config.human_queue)
        if source == "model" and confidence < self.config.min_model_confidence:
            queue = self.config.human_queue
            reasons.append(f"low confidence {confidence:.2f} < {self.config.min_model_confidence}")

        priority = "normal"
        urgent = self.rules.urgency_signals(full)
        if urgent:
            priority = "high"
            reasons.append(f"urgency: {', '.join(urgent)}")
        domain = sender.rsplit("@", 1)[-1] if "@" in sender else ""
        if domain and domain in self.config.vip_domains:
            priority = "high"
            reasons.append(f"VIP sender domain {domain}")
        escalate = self.rules.escalation_signals(full)
        if escalate:
            priority, queue = "critical", self.config.escalation_queue
            reasons.append(f"escalation: {', '.join(escalate)}")
        if category in ("refund", "shipping", "cancellation") and not ents.order_ids:
            reasons.append("no order ID found: ask the customer for it")

        return Decision(category, queue, priority, confidence, source, reasons, ents)

    def triage_raw(self, raw: str) -> Decision:
        p = parse_email(raw)
        return self.triage_text(p.body, sender=p.sender, subject=p.subject)
