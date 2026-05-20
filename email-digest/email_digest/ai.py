from __future__ import annotations

import json
import os
from dataclasses import dataclass


ALLOWED_CATEGORIES = {"finance", "support", "sales", "recruiting", "legal", "general"}


@dataclass
class EmailAnalysis:
    category: str
    amount: str
    reference: str
    priority: str
    summary: str
    next_action: str
    model: str


def analyze_email(subject: str, sender: str, text: str) -> EmailAnalysis | None:
    provider = os.getenv("AI_PROVIDER", "local").lower()
    if provider == "openai":
        return analyze_with_openai(subject, sender, text)
    if provider == "anthropic":
        return analyze_with_anthropic(subject, sender, text)
    return None


def prompt_for(subject: str, sender: str, text: str) -> str:
    clipped = text[:6000]
    return f"""
You are classifying operational emails for a shared business inbox.

Return only valid JSON with these fields:
- category: one of finance, support, sales, recruiting, legal, general
- amount: invoice or payment amount as a plain number string, otherwise empty string
- reference: invoice number, PO number, ticket number, candidate id, or contract id, otherwise empty string
- priority: low, normal, or high
- summary: one sentence under 30 words
- next_action: short operational next step under 20 words

Sender: {sender}
Subject: {subject}
Body:
{clipped}
""".strip()


def analyze_with_openai(subject: str, sender: str, text: str) -> EmailAnalysis:
    from openai import OpenAI

    model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    client = OpenAI()
    response = client.chat.completions.create(
        model=model,
        temperature=0,
        messages=[
            {"role": "system", "content": "Return only JSON. Do not include markdown."},
            {"role": "user", "content": prompt_for(subject, sender, text)},
        ],
    )
    content = response.choices[0].message.content or "{}"
    return parse_analysis(content, model)


def analyze_with_anthropic(subject: str, sender: str, text: str) -> EmailAnalysis:
    import anthropic

    model = os.getenv("ANTHROPIC_MODEL", "claude-3-5-haiku-latest")
    client = anthropic.Anthropic()
    response = client.messages.create(
        model=model,
        max_tokens=500,
        temperature=0,
        system="Return only JSON. Do not include markdown.",
        messages=[{"role": "user", "content": prompt_for(subject, sender, text)}],
    )
    content = response.content[0].text if response.content else "{}"
    return parse_analysis(content, model)


def parse_analysis(raw: str, model: str) -> EmailAnalysis:
    data = json.loads(raw)
    category = str(data.get("category", "general")).lower()
    if category not in ALLOWED_CATEGORIES:
        category = "general"

    priority = str(data.get("priority", "normal")).lower()
    if priority not in {"low", "normal", "high"}:
        priority = "normal"

    return EmailAnalysis(
        category=category,
        amount=str(data.get("amount", "") or ""),
        reference=str(data.get("reference", "") or ""),
        priority=priority,
        summary=str(data.get("summary", "") or ""),
        next_action=str(data.get("next_action", "") or ""),
        model=model,
    )
