"""mailtriage: sort customer support emails into queues, pull out order IDs, flag urgent ones."""
from .extract import Entities, clean_body, extract_entities, parse_email
from .router import Decision, Triage, TriageConfig

__all__ = ["Entities", "clean_body", "extract_entities", "parse_email", "Decision", "Triage", "TriageConfig"]
__version__ = "0.1.0"
