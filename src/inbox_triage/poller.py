"""Poll a Gmail inbox, triage new emails through the live API, label them, alert Slack.

Standard library only, so the scheduled GitHub Actions job starts in seconds:
    PYTHONPATH=src python3 -m inbox_triage.poller

Environment variables (GitHub Actions secrets and variables):
    GMAIL_ADDRESS, GMAIL_APP_PASSWORD   the demo inbox (an app password, not the account password)
    TRIAGE_URL                          e.g. https://inbox-triage-frbl.onrender.com
    SLACK_WEBHOOK_URL                   incoming webhook for the alerts channel

Each run handles at most MAX_PER_RUN emails. An email is marked done with the `triaged`
label only after the API answered, so an email that failed is simply tried again next run.
Emails are left unread: a person still has to read them; triage only puts them in order.

The repository is public and so are its Actions logs, so this script never prints
email text, subjects or addresses: only counts and outcomes.
"""

import email
import imaplib
import json
import os
import re
import sys
import urllib.request
from dataclasses import dataclass
from email.message import EmailMessage
from email.policy import default as default_policy
from email.utils import parseaddr

MAX_PER_RUN = 10
MAX_CHARS = 5000                      # the API's limit
DONE_LABEL = "triaged"
SEARCH = f'in:inbox -label:{DONE_LABEL} newer_than:3d'


@dataclass(frozen=True)
class InboxEmail:
    uid: bytes
    message_id: str
    sender: str
    subject: str
    body: str

    def triage_text(self) -> str:
        return f"Subject: {self.subject}\n\n{self.body}"[:MAX_CHARS]


def _plain_text(msg: EmailMessage) -> str:
    part = msg.get_body(preferencelist=("plain", "html"))
    if part is None:
        return ""
    text = part.get_content()
    if part.get_content_type() == "text/html":
        text = re.sub(r"<(script|style).*?</\1>", " ", text, flags=re.S | re.I)
        text = re.sub(r"<[^>]+>", " ", text)
    # Drop quoted earlier messages in a reply ("> ..." lines), then tidy whitespace.
    lines = [line for line in text.splitlines() if not line.lstrip().startswith(">")]
    return re.sub(r"\s+", " ", " ".join(lines)).strip()


def parse_message(uid: bytes, raw: bytes) -> InboxEmail:
    msg = email.message_from_bytes(raw, policy=default_policy)
    return InboxEmail(
        uid=uid,
        message_id=str(msg.get("Message-ID", "")).strip(),
        sender=parseaddr(str(msg.get("From", "")))[1],
        subject=str(msg.get("Subject", "")).strip(),
        body=_plain_text(msg),
    )


def fetch_new(imap) -> list[InboxEmail]:
    """Emails in the inbox from the last 3 days that do not have the `triaged` label yet."""
    imap.select("INBOX")
    status, data = imap.uid("SEARCH", "X-GM-RAW", f'"{SEARCH}"')
    if status != "OK":
        raise RuntimeError(f"IMAP search failed: {status}")
    uids = data[0].split()[:MAX_PER_RUN]
    found = []
    for uid in uids:
        # BODY.PEEK reads the email without marking it as read.
        status, parts = imap.uid("FETCH", uid, "(BODY.PEEK[])")
        if status == "OK" and parts and isinstance(parts[0], tuple):
            found.append(parse_message(uid, parts[0][1]))
    return found


def labels_for(result: dict) -> list[str]:
    labels = [DONE_LABEL, f"Triage/{result['category'].capitalize()}"]
    if result["urgency"] == "urgent":
        labels.append("Triage/Urgent")
    return labels


def apply_labels(imap, uid: bytes, labels: list[str]) -> None:
    """Gmail's IMAP extension: add labels (created automatically if they do not exist)."""
    quoted = " ".join(f'"{label}"' for label in labels)
    status, _ = imap.uid("STORE", uid, "+X-GM-LABELS", f"({quoted})")
    if status != "OK":
        raise RuntimeError(f"could not label email: {status}")


def post_json(url: str, payload: dict, timeout: float) -> dict | None:
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), method="POST",
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        body = resp.read().decode()
    return json.loads(body) if body.strip().startswith("{") else None


def triage(api_url: str, text: str) -> dict:
    # 120 s: on Render's free tier the first request after a quiet spell wakes the server.
    return post_json(f"{api_url.rstrip('/')}/triage", {"text": text}, timeout=120)


def _slack_escape(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def slack_message(mail: InboxEmail, result: dict) -> dict:
    reasons = ", ".join(result["rule_reasons"]) or "none"
    llm = (f"{result['llm_urgency']} (checklist question {result['checklist_question']})"
           if result["llm_used"] else f"not used ({result['note']})")
    preview = mail.body[:300] + ("…" if len(mail.body) > 300 else "")
    link = f"https://mail.google.com/mail/u/0/#search/rfc822msgid:{mail.message_id.strip('<>')}"
    text = (
        f":rotating_light: *Urgent {result['category']} email*\n"
        f"*From:* {_slack_escape(mail.sender)}\n*Subject:* {_slack_escape(mail.subject) or '(none)'}\n"
        f">{_slack_escape(preview)}\n"
        f"Rules: {reasons}  ·  LLM: {_slack_escape(llm)}\n<{link}|Open in Gmail>"
    )
    return {"text": text}


def run(imap, api_url: str, slack_url: str | None, triage_fn=triage, post_fn=post_json) -> dict:
    counts = {"new": 0, "triaged": 0, "urgent": 0, "failed": 0}
    for mail in fetch_new(imap):
        counts["new"] += 1
        try:
            result = triage_fn(api_url, mail.triage_text())
        except Exception as err:          # API down or slow: leave it for the next run
            counts["failed"] += 1
            print(f"triage failed ({type(err).__name__}); will retry next run")
            continue
        if result["urgency"] == "urgent":
            counts["urgent"] += 1
            if slack_url:
                post_fn(slack_url, slack_message(mail, result), 15)
        # Label last: if the alert failed with an exception, the email is tried again.
        apply_labels(imap, mail.uid, labels_for(result))
        counts["triaged"] += 1
    return counts


def main() -> int:
    missing = [k for k in ("GMAIL_ADDRESS", "GMAIL_APP_PASSWORD", "TRIAGE_URL") if not os.environ.get(k)]
    if missing:
        print(f"missing environment variables: {', '.join(missing)}")
        return 1
    imap = imaplib.IMAP4_SSL("imap.gmail.com")
    try:
        imap.login(os.environ["GMAIL_ADDRESS"], os.environ["GMAIL_APP_PASSWORD"])
        counts = run(imap, os.environ["TRIAGE_URL"], os.environ.get("SLACK_WEBHOOK_URL"))
    finally:
        try:
            imap.logout()
        except Exception:
            pass
    print(" ".join(f"{k}={v}" for k, v in counts.items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
