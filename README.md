# mailtriage

Sort customer support emails into the right queue, pull out the order and invoice numbers an agent needs, and flag the messages that can't wait.

Small online shops and SaaS teams often run support from one shared inbox. Every morning someone reads each email, decides whether it is a refund, a delivery problem or a billing issue, hunts for the order number, and forwards it on. Angry customers threatening a chargeback sit in the same pile as "is this lamp waterproof?". mailtriage does that first pass in milliseconds and explains every decision.

## What it does

For each email it:

1. **Parses** `.eml` files (plain text or HTML) or rows from a CSV export, and keeps only the text the customer actually wrote: quoted replies, `>` lines and signatures are dropped, so an old order number in the thread is never picked up.
2. **Extracts** order IDs (`ORD-482913`, `#774120`), invoice numbers, courier tracking numbers and amounts (₹, Rs, $, €, £).
3. **Classifies** into refund, shipping, billing, account, cancellation or product question. Keyword rules decide when two or more match. Otherwise a TF-IDF + logistic regression model decides, and reports the words that drove it.
4. **Routes** to a queue (`returns`, `logistics`, `finance`, `tech_support`, `orders`, `presales`). Low-confidence model guesses go to `needs_human` instead of the wrong team.
5. **Prioritises**: urgency words ("third time", "urgently") or a VIP sender domain make it `high`. Chargeback, legal or fraud threats make it `critical` and send it to `escalations`.
6. **Flags** refund, shipping and cancellation emails with no order ID, so the agent asks for it in the first reply.

Every decision carries a `reasons` list, for example:

```
CRITICAL 03_chargeback.eml: rule and model agree (Charged twice); model keywords: twice, charged, rs; escalation: chargeback
```

## Quick start

```bash
pip install -e ".[api]"

# a folder of .eml / .txt files
mailtriage triage examples/inbox

# a helpdesk CSV export (id,from,subject,body) with VIP domains and a confidence threshold
mailtriage triage examples/emails.csv --config examples/config.json --out decisions.json

# fail a cron job or pipeline when something critical arrives
mailtriage triage examples/inbox --fail-on-critical

# accuracy on held-out synthetic emails
mailtriage evaluate

# HTTP endpoint
uvicorn mailtriage.api:app --reload
curl -X POST localhost:8000/triage -H 'content-type: application/json' \
  -d '{"sender": "a@b.com", "subject": "late", "body": "Where is my order ORD-123456?"}'
```

`examples/config.json`:

```json
{"vip_domains": ["bigclient.example"], "min_model_confidence": 0.5}
```

Queues can be renamed with a `queues` mapping in the same file.

## Design decisions

- **Rules first, model second.** Support leads can read and edit a keyword list; they can't audit a model. Rules handle the clear cases, and the model only covers what they miss.
- **Wrong queue is worse than no queue.** A low-confidence guess goes to `needs_human` rather than to a team that will bounce it back.
- **Only the new text counts.** Quoted history is stripped before extraction and classification, which removes the most common source of wrong order IDs.
- **Escalation overrides category.** A chargeback threat about a double charge is still a billing issue, but it goes to the escalations queue first.
- **No customer data in the repo.** Training and test emails come from `mailtriage/synth.py`, a seeded generator.

## Measured

| Metric | Value | Source |
| --- | --- | --- |
| Automated tests | 17 | `pytest`, GitHub Actions on Python 3.10 and 3.12 |
| Categories | 6 | `mailtriage/rules.py`, `mailtriage/synth.py` |
| Accuracy on 150 held-out synthetic emails | 1.00 | `mailtriage evaluate` (different seed, same templates) |

The accuracy figure only shows the pipeline works end to end. The held-out emails come from the same templates as the training set. On a real inbox, retrain the model on a few hundred labelled emails from that helpdesk and set `min_model_confidence` from a validation sample.

## Project layout

```
mailtriage/extract.py   email parsing, reply/signature stripping, ID extraction
mailtriage/rules.py     keyword, urgency and escalation rules
mailtriage/model.py     TF-IDF + logistic regression with keyword explanations
mailtriage/router.py    combines everything into a Decision
mailtriage/cli.py       triage and evaluate commands
mailtriage/api.py       FastAPI endpoint
mailtriage/synth.py     seeded synthetic emails
```

## License

MIT
