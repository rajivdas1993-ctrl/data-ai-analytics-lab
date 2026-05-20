# email-digest

Email triage and reporting pipeline. It reads `.eml` files from a mailbox export,
categorizes each email, extracts useful tabular data, and saves attachments into
category-specific folders.

This is useful for finance ops, vendor support inboxes, recruitment inboxes, and shared
mailboxes where teams need a daily digest plus clean downstream data.

## Run locally

```bash
python -m email_digest.digest examples/mailbox output
```

By default it uses local rules so the demo works without credentials.

To use GPT:

```bash
export AI_PROVIDER=openai
export OPENAI_API_KEY=...
export OPENAI_MODEL=gpt-4o-mini
python -m email_digest.digest examples/mailbox output
```

To use Claude:

```bash
export AI_PROVIDER=anthropic
export ANTHROPIC_API_KEY=...
export ANTHROPIC_MODEL=claude-3-5-haiku-latest
python -m email_digest.digest examples/mailbox output
```

The run creates:

- `output/email_index.csv`
- `output/category_summary.csv`
- `output/attachment_index.csv`
- `output/attachments/<category>/...`

## Categories

The starter rules classify emails into:

- `finance`
- `support`
- `sales`
- `recruiting`
- `legal`
- `general`

The classifier is deliberately small and readable. In production, keep this local rule
layer as a fallback and use GPT or Claude for richer summaries, priorities, references,
and next actions.
