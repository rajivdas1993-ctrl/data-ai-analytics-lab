from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd


POSITIVE_WORDS = {"great", "fast", "love", "helpful", "easy", "excellent"}
NEGATIVE_WORDS = {"slow", "broken", "bad", "confusing", "late", "poor"}


def quick_sentiment(text: str) -> str:
    words = {part.strip(".,!?").lower() for part in text.split()}
    score = len(words & POSITIVE_WORDS) - len(words & NEGATIVE_WORDS)
    if score > 0:
        return "positive"
    if score < 0:
        return "negative"
    return "neutral"


def tag_topic(text: str) -> str:
    lower = text.lower()
    if any(word in lower for word in ["ship", "delivery", "late"]):
        return "delivery"
    if any(word in lower for word in ["price", "refund", "bill"]):
        return "billing"
    if any(word in lower for word in ["app", "login", "site"]):
        return "digital"
    return "general"


def enrich_reviews(frame: pd.DataFrame) -> pd.DataFrame:
    df = frame.copy()
    df["review_text"] = df["review_text"].fillna("")
    df["sentiment"] = df["review_text"].map(quick_sentiment)
    df["topic"] = df["review_text"].map(tag_topic)
    return df


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: python -m review_lens.score <reviews_csv>")
        return 2

    source = Path(sys.argv[1])
    output = source.with_name("reviews_scored.csv")
    enrich_reviews(pd.read_csv(source)).to_csv(output, index=False)
    print(f"wrote scored reviews to {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
