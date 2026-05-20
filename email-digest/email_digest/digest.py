from __future__ import annotations

import csv
import hashlib
import re
import sys
from dataclasses import dataclass
from email import policy
from email.message import EmailMessage, Message
from email.parser import BytesParser
from email.utils import parsedate_to_datetime
from pathlib import Path

from email_digest.ai import EmailAnalysis, analyze_email


CATEGORY_KEYWORDS = {
    "finance": {"invoice", "payment", "receipt", "amount due", "purchase order", "po number"},
    "support": {"issue", "error", "bug", "unable", "failed", "not working", "ticket"},
    "sales": {"proposal", "demo", "pricing", "quote", "renewal", "contract value"},
    "recruiting": {"resume", "interview", "candidate", "role", "job", "cv"},
    "legal": {"agreement", "nda", "clause", "termination", "legal", "signature"},
}


@dataclass
class EmailRow:
    message_id: str
    sent_at: str
    sender: str
    subject: str
    category: str
    priority: str
    attachment_count: int
    amount: str
    reference: str
    summary: str
    next_action: str
    analysis_model: str
    preview: str


@dataclass
class AttachmentRow:
    message_id: str
    category: str
    original_name: str
    saved_path: str
    content_type: str
    size_bytes: int


def read_message(path: Path) -> EmailMessage:
    with path.open("rb") as handle:
        return BytesParser(policy=policy.default).parse(handle)


def body_text(message: Message) -> str:
    if message.is_multipart():
        parts = []
        for part in message.walk():
            if part.get_content_disposition() == "attachment":
                continue
            if part.get_content_type() == "text/plain":
                parts.append(safe_payload(part))
        return "\n".join(parts).strip()

    return safe_payload(message).strip()


def safe_payload(part: Message) -> str:
    try:
        payload = part.get_content()
    except LookupError:
        raw = part.get_payload(decode=True) or b""
        payload = raw.decode("utf-8", errors="ignore")
    return payload if isinstance(payload, str) else str(payload)


def clean_date(value: str | None) -> str:
    if not value:
        return ""
    try:
        return parsedate_to_datetime(value).isoformat()
    except (TypeError, ValueError, OverflowError):
        return value


def stable_message_id(message: Message, source_path: Path) -> str:
    existing = message.get("Message-ID")
    if existing:
        return existing.strip("<>")

    fingerprint = hashlib.sha1(source_path.read_bytes()).hexdigest()
    return f"local-{fingerprint[:16]}"


def categorize_email(subject: str, text: str) -> str:
    haystack = f"{subject}\n{text}".lower()
    scores = {
        category: sum(1 for keyword in keywords if keyword in haystack)
        for category, keywords in CATEGORY_KEYWORDS.items()
    }
    best_category, best_score = max(scores.items(), key=lambda item: item[1])
    return best_category if best_score else "general"


def extract_amount(text: str) -> str:
    match = re.search(r"(?:amount due|total|invoice amount)[:\s$]*([0-9,]+(?:[.][0-9]{2})?)", text, re.I)
    return match.group(1).replace(",", "") if match else ""


def extract_reference(text: str) -> str:
    patterns = [
        r"(?:invoice number|invoice no|\binv\b)[:\s#-]*([A-Z0-9-]+)",
        r"(?:po number|purchase order)[:\s#-]*([A-Z0-9-]+)",
        r"(?:ticket|case)[:\s#-]*([A-Z0-9-]+)",
    ]
    for pattern in patterns:
        match = re.search(pattern, text, re.I)
        if match:
            return match.group(1)
    return ""


def fallback_analysis(subject: str, text: str) -> EmailAnalysis:
    return EmailAnalysis(
        category=categorize_email(subject, text),
        amount=extract_amount(text),
        reference=extract_reference(text),
        priority="normal",
        summary=" ".join(text.split())[:120],
        next_action="Review and route to owner.",
        model="local-rules",
    )


def safe_file_name(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", name).strip("._")
    return cleaned or "attachment.bin"


def save_attachments(message: Message, message_id: str, category: str, output_dir: Path) -> list[AttachmentRow]:
    rows: list[AttachmentRow] = []
    attachment_dir = output_dir / "attachments" / category
    attachment_dir.mkdir(parents=True, exist_ok=True)

    for index, part in enumerate(message.walk(), start=1):
        if part.get_content_disposition() != "attachment":
            continue

        original_name = part.get_filename() or f"attachment_{index}.bin"
        payload = part.get_payload(decode=True) or b""
        saved_name = f"{message_id[:12]}_{safe_file_name(original_name)}"
        saved_path = attachment_dir / saved_name
        saved_path.write_bytes(payload)

        rows.append(
            AttachmentRow(
                message_id=message_id,
                category=category,
                original_name=original_name,
                saved_path=str(saved_path),
                content_type=part.get_content_type(),
                size_bytes=len(payload),
            )
        )

    return rows


def process_mailbox(mailbox_dir: Path, output_dir: Path) -> tuple[list[EmailRow], list[AttachmentRow]]:
    output_dir.mkdir(parents=True, exist_ok=True)
    email_rows: list[EmailRow] = []
    attachment_rows: list[AttachmentRow] = []

    for source_path in sorted(mailbox_dir.glob("*.eml")):
        message = read_message(source_path)
        text = body_text(message)
        subject = message.get("Subject", "")
        sender = message.get("From", "")
        analysis = analyze_email(subject, sender, text) or fallback_analysis(subject, text)
        message_id = stable_message_id(message, source_path)
        saved_attachments = save_attachments(message, message_id, analysis.category, output_dir)

        email_rows.append(
            EmailRow(
                message_id=message_id,
                sent_at=clean_date(message.get("Date")),
                sender=sender,
                subject=subject,
                category=analysis.category,
                priority=analysis.priority,
                attachment_count=len(saved_attachments),
                amount=analysis.amount,
                reference=analysis.reference,
                summary=analysis.summary,
                next_action=analysis.next_action,
                analysis_model=analysis.model,
                preview=" ".join(text.split())[:180],
            )
        )
        attachment_rows.extend(saved_attachments)

    return email_rows, attachment_rows


def write_csv(path: Path, rows: list[object]) -> None:
    if not rows:
        path.write_text("")
        return

    fieldnames = list(rows[0].__dataclass_fields__.keys())
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row.__dict__)


def write_summary(path: Path, emails: list[EmailRow]) -> None:
    counts: dict[str, dict[str, int]] = {}
    for row in emails:
        bucket = counts.setdefault(row.category, {"email_count": 0, "attachment_count": 0})
        bucket["email_count"] += 1
        bucket["attachment_count"] += row.attachment_count

    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["category", "email_count", "attachment_count"])
        writer.writeheader()
        for category, values in sorted(counts.items()):
            writer.writerow({"category": category, **values})


def main() -> int:
    if len(sys.argv) != 3:
        print("usage: python -m email_digest.digest <mailbox_dir> <output_dir>")
        return 2

    mailbox_dir = Path(sys.argv[1])
    output_dir = Path(sys.argv[2])
    emails, attachments = process_mailbox(mailbox_dir, output_dir)

    write_csv(output_dir / "email_index.csv", emails)
    write_csv(output_dir / "attachment_index.csv", attachments)
    write_summary(output_dir / "category_summary.csv", emails)

    print(f"processed {len(emails)} emails and saved {len(attachments)} attachments into {output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
