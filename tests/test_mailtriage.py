import json
from pathlib import Path

import pytest

from mailtriage import Triage, TriageConfig, clean_body, extract_entities, parse_email
from mailtriage.cli import main
from mailtriage.model import TextModel
from mailtriage.synth import generate

EX = Path(__file__).resolve().parent.parent / "examples"


@pytest.fixture(scope="module")
def triage():
    return Triage()


def test_extracts_order_invoice_tracking_and_amounts():
    e = extract_entities("Order ORD-482913 and #774120, invoice INV-20931, tracking 1Z999AA10123456784, paid Rs 4,499")
    assert e.order_ids == ["ORD-482913", "774120"]
    assert e.invoice_ids == ["INV-20931"]
    assert e.tracking_numbers == ["1Z999AA10123456784"]
    assert e.amounts == ["4,499"]


def test_invoice_number_is_not_reported_as_order():
    e = extract_entities("Please resend invoice 5512345")
    assert e.order_ids == [] and e.invoice_ids == ["5512345"]


def test_clean_body_drops_quoted_reply_and_signature():
    body = "Need help with order ORD-123456\n\nOn Mon, 14 Dec 2026 Support wrote:\n> old order ORD-999999\n"
    assert "ORD-999999" not in clean_body(body)
    assert clean_body("Hello\n-- \nPriya\nCEO") == "Hello"


def test_quoted_order_ids_are_ignored(triage):
    raw = (EX / "inbox" / "01_refund.eml").read_text()
    d = triage.triage_raw(raw)
    assert d.entities.order_ids == ["ORD-482913"]
    assert d.category == "refund" and d.queue == "returns"


def test_parse_email_headers_and_plain_text():
    p = parse_email((EX / "inbox" / "01_refund.eml").read_text())
    assert p.sender == "priya@example.com" and p.subject.startswith("Refund")
    assert parse_email("just text").body == "just text"


def test_urgency_raises_priority(triage):
    d = triage.triage_raw((EX / "inbox" / "02_where.eml").read_text())
    assert d.category == "shipping" and d.priority == "high"
    assert any("urgency" in r for r in d.reasons)


def test_chargeback_threat_goes_to_escalations(triage):
    d = triage.triage_raw((EX / "inbox" / "03_chargeback.eml").read_text())
    assert d.queue == "escalations" and d.priority == "critical"


def test_vip_domain_is_high_priority():
    t = Triage(TriageConfig(vip_domains=["bigclient.example"]))
    d = t.triage_text("Please cancel order ORD-660012", sender="meera@bigclient.example")
    assert d.priority == "high" and d.queue == "orders"


def test_low_confidence_goes_to_human(triage):
    d = triage.triage_text("hmm")
    assert d.queue == "needs_human" and d.source == "model"


def test_strong_rule_match_beats_model(triage):
    d = triage.triage_text("I need a GST invoice for my billing records")
    assert d.source == "rules" and d.category == "billing" and d.confidence == 0.95


def test_missing_order_id_is_flagged(triage):
    d = triage.triage_text("I want a refund, the item broke. Please give my money back")
    assert d.category == "refund"
    assert any("no order ID" in r for r in d.reasons)


def test_model_explains_with_keywords():
    rows = generate(n_per_class=20, seed=1)
    m = TextModel().fit([t for t, _ in rows], [l for _, l in rows])
    label, prob, words = m.predict("is the warranty valid outdoors")
    assert label == "product_question" and 0 < prob <= 1 and words


def test_synthetic_data_is_deterministic_and_balanced():
    a, b = generate(10, seed=3), generate(10, seed=3)
    assert a == b
    assert {l for _, l in a} == {"refund", "shipping", "billing", "account", "cancellation", "product_question"}


def test_cli_triage_csv_and_json_output(tmp_path, capsys):
    out = tmp_path / "d.json"
    rc = main(["triage", str(EX / "emails.csv"), "--config", str(EX / "config.json"), "--out", str(out)])
    assert rc == 0
    data = json.loads(out.read_text())
    assert [r["id"] for r in data] == ["T-1001", "T-1002", "T-1003"]
    assert "3 emails triaged" in capsys.readouterr().out


def test_cli_fail_on_critical(capsys):
    assert main(["triage", str(EX / "inbox"), "--fail-on-critical"]) == 1


def test_cli_evaluate_meets_threshold(capsys):
    assert main(["evaluate", "--min-accuracy", "0.9"]) == 0


def test_api_endpoint():
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from mailtriage.api import app

    r = TestClient(app).post("/triage", json={"body": "Where is my order ORD-123456? Tracking has not moved"})
    assert r.status_code == 200
    assert r.json()["queue"] == "logistics" and r.json()["entities"]["order_ids"] == ["ORD-123456"]
