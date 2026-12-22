import csv
from dataclasses import dataclass
from pathlib import Path

CATEGORIES = {"order", "delivery", "billing", "refund", "account", "contact", "feedback"}
URGENCIES = {"urgent", "normal", "low"}
LABELS_DIR = Path(__file__).resolve().parents[2] / "labels"  # <repo>/labels
LABEL_FILES = ("emails.csv", "handwritten.csv")


@dataclass(frozen=True)
class Email:
    id: str
    source: str
    text: str
    category: str
    urgency: str


def load_emails(labels_dir: Path = LABELS_DIR) -> list[Email]:
    """Every labelled email, checked: an unknown label or a duplicate id stops everything."""
    emails: list[Email] = []
    for name in LABEL_FILES:
        with open(labels_dir / name, encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                email = Email(
                    id=row["id"].strip(),
                    source=row["source"].strip(),
                    text=row["text"].strip(),
                    category=row["category"].strip().lower(),
                    urgency=row["urgency"].strip().lower(),
                )
                if email.category not in CATEGORIES:
                    raise ValueError(f"{name} {email.id}: unknown category {email.category!r}")
                if email.urgency not in URGENCIES:
                    raise ValueError(f"{name} {email.id}: unknown urgency {email.urgency!r}")
                emails.append(email)
    ids = [e.id for e in emails]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate email ids across label files")
    return emails


def load_split(labels_dir: Path = LABELS_DIR) -> dict[str, str]:
    """Map email id to 'dev' or 'test', from labels/split.csv."""
    with open(labels_dir / "split.csv", encoding="utf-8", newline="") as f:
        return {row["id"]: row["split"] for row in csv.DictReader(f)}
