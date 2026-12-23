# inquiry-triage

A Python webhook that reads customer messages for a wine cooperative, classifies them with the Claude API and drafts a reply in the customer's language. A person reviews the draft: nothing is sent automatically.

## How it works

1. `POST /inquiries` receives a message, protected by a shared secret.
2. Claude returns a fixed structure: category, language, urgency, whether a human is needed, a summary and a draft reply.
3. Complaints and wholesale requests are always sent to a human. That rule is in code, not only in the prompt.
4. The result is added to a CSV file that opens in Excel.

## Run it

You need Python 3.10 or later and a [Claude API key](https://platform.claude.com).

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m pytest
```

The tests use a fake client, so they need no key. To run the real thing:

```bash
export ANTHROPIC_API_KEY="your-key"
export WEBHOOK_SECRET="choose-a-secret"
uvicorn app.main:app
```

In a second terminal:

```bash
curl -X POST http://127.0.0.1:8000/inquiries \
  -H "Content-Type: application/json" \
  -H "X-Webhook-Secret: choose-a-secret" \
  -d '{"message": "Llegaron dos botellas rotas"}'
```

## Evals

```bash
python -m evals.run_evals
```

This scores the real model on 20 labelled messages in Spanish, English, Portuguese and Chinese, including spam and a prompt injection attempt. The messages are invented, not real customer data. The run fails if any score is below 90%.

## Limits

- It is not connected to WhatsApp or the live shop.
- The CSV log suits one machine. A hosted version would need a database.
- The log contains customer messages, so it is excluded from Git.

Built with Claude as an AI coding assistant.
