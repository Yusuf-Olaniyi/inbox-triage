from inbox_triage.data import CATEGORIES, URGENCIES, load_emails, load_split


def test_all_labels_are_valid_and_ids_unique():
    emails = load_emails()
    assert len(emails) == 299
    assert {e.category for e in emails} <= CATEGORIES
    assert {e.urgency for e in emails} <= URGENCIES


def test_every_email_is_in_exactly_one_split():
    emails = load_emails()
    split = load_split()
    assert set(split) == {e.id for e in emails}
    assert set(split.values()) == {"dev", "test"}


def test_test_split_contains_urgent_emails():
    split = load_split()
    urgent_test = [e for e in load_emails() if e.urgency == "urgent" and split[e.id] == "test"]
    assert len(urgent_test) >= 5
