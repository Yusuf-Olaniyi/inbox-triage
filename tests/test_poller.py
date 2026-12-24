from email.message import EmailMessage

from inbox_triage.poller import labels_for, parse_message, run, slack_message


def raw_email(body="I was charged twice for order 4471", subject="Double charge", html=False):
    msg = EmailMessage()
    msg["From"] = "Ada <ada@example.com>"
    msg["Subject"] = subject
    msg["Message-ID"] = "<abc123@example.com>"
    if html:
        msg.set_content("<p>Hello <b>there</b></p><style>p{}</style>", subtype="html")
    else:
        msg.set_content(body + "\n\n> On Monday you wrote:\n> old quoted text")
    return bytes(msg)


class FakeImap:
    def __init__(self, messages):
        self.messages = messages          # {uid: raw bytes}
        self.labelled = {}

    def select(self, box):
        return "OK", [b"1"]

    def uid(self, command, *args):
        if command == "SEARCH":
            return "OK", [b" ".join(self.messages)]
        if command == "FETCH":
            return "OK", [(b"header", self.messages[args[0]])]
        if command == "STORE":
            self.labelled[args[0]] = args[2]
            return "OK", [b""]
        raise AssertionError(command)


URGENT = {"category": "billing", "urgency": "urgent", "rule_reasons": ["money"], "llm_urgency": "urgent",
          "checklist_question": 2, "llm_used": True, "note": None}
NORMAL = dict(URGENT, urgency="normal", rule_reasons=[], llm_urgency="normal", checklist_question=8)


def test_parse_drops_quoted_reply_and_keeps_sender():
    mail = parse_message(b"1", raw_email())
    assert mail.sender == "ada@example.com" and mail.subject == "Double charge"
    assert "old quoted text" not in mail.body and "charged twice" in mail.body
    assert mail.triage_text().startswith("Subject: Double charge")


def test_parse_html_only_email():
    assert parse_message(b"1", raw_email(html=True)).body == "Hello there"


def test_labels():
    assert labels_for(URGENT) == ["triaged", "Triage/Billing", "Triage/Urgent"]
    assert labels_for(NORMAL) == ["triaged", "Triage/Billing"]


def test_urgent_email_is_labelled_and_alerted():
    imap, posts = FakeImap({b"7": raw_email()}), []
    counts = run(imap, "https://x", "https://hooks", triage_fn=lambda u, t: URGENT,
                 post_fn=lambda url, payload, timeout: posts.append(payload))
    assert counts == {"new": 1, "triaged": 1, "urgent": 1, "failed": 0}
    assert '"Triage/Urgent"' in imap.labelled[b"7"] and len(posts) == 1


def test_normal_email_is_labelled_without_alert():
    imap, posts = FakeImap({b"7": raw_email("Where is my parcel?")}), []
    run(imap, "https://x", "https://hooks", triage_fn=lambda u, t: NORMAL,
        post_fn=lambda *a: posts.append(a))
    assert b"7" in imap.labelled and posts == []


def test_failed_triage_leaves_email_for_next_run():
    def broken(url, text):
        raise TimeoutError
    imap = FakeImap({b"7": raw_email()})
    counts = run(imap, "https://x", None, triage_fn=broken)
    assert counts["failed"] == 1 and imap.labelled == {}


def test_slack_message_escapes_email_content():
    mail = parse_message(b"1", raw_email(subject="<!channel> hi & bye"))
    text = slack_message(mail, URGENT)["text"]
    assert "<!channel>" not in text and "&lt;!channel&gt; hi &amp; bye" in text
    assert "rfc822msgid:abc123@example.com" in text
