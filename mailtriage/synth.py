"""Deterministic synthetic support emails for training and tests (no real customer data)."""
from __future__ import annotations

import random

TEMPLATES = {
    "refund": [
        "Hi, the {item} I got for order {oid} stopped working after two days. Can I get my money back?",
        "I would like a refund for order {oid}, the {item} is not what was shown on the site.",
        "Please process the return for order {oid}. The {item} came damaged and I want the amount credited back.",
        "The {item} does not fit. How do I send it back and get reimbursed? Order {oid}.",
    ],
    "shipping": [
        "My order {oid} was supposed to arrive on Monday and it has not come yet. Where is it?",
        "Tracking for order {oid} has said 'in transit' for six days. Is the parcel lost?",
        "The courier marked order {oid} delivered but nothing reached my address.",
        "Can you tell me when order {oid} will be dispatched? It still shows processing.",
    ],
    "billing": [
        "I was charged twice for order {oid}, two debits of {amt} on my card statement.",
        "The invoice for order {oid} has the wrong company name and GST number, please correct it.",
        "My card shows {amt} but the order total was lower. Please explain the difference.",
        "I need a tax invoice for order {oid} for my company accounts.",
    ],
    "account": [
        "I can't log in to my account, it keeps saying my password is wrong.",
        "The OTP never arrives on my phone so I cannot sign in.",
        "Please help, my account is locked after too many attempts.",
        "I want to change the email address on my account, I no longer use the old one.",
    ],
    "cancellation": [
        "Please cancel order {oid}, I ordered the wrong {item} by mistake.",
        "I want to stop my monthly plan from next month. How do I end it?",
        "Cancel my subscription please, I am not using it anymore.",
        "Can order {oid} still be stopped before it ships? I don't need it now.",
    ],
    "product_question": [
        "Does the {item} work with a 220V socket in India?",
        "Is the {item} available in a larger size, and when will it be back in stock?",
        "What is the warranty period on the {item}?",
        "Can the {item} be used outdoors in the rain?",
    ],
}
ITEMS = ["blender", "kettle", "jacket", "backpack", "phone case", "desk lamp", "water bottle", "headphones"]
OPENERS = ["", "Hello team,\n", "Hi,\n", "Dear support,\n"]
CLOSERS = ["", "\nThanks", "\nRegards,\nPriya", "\nThank you\nRahul", "\n-- \nSent from my phone"]


def generate(n_per_class: int = 40, seed: int = 7) -> list[tuple[str, str]]:
    rng = random.Random(seed)
    rows: list[tuple[str, str]] = []
    for label, temps in TEMPLATES.items():
        for _ in range(n_per_class):
            body = rng.choice(temps).format(
                oid=f"ORD-{rng.randint(100000, 999999)}", item=rng.choice(ITEMS), amt=f"Rs {rng.randint(300, 9000)}"
            )
            rows.append((rng.choice(OPENERS) + body + rng.choice(CLOSERS), label))
    rng.shuffle(rows)
    return rows
