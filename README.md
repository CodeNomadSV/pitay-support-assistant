# Pitay Support Assistant

A Persian support assistant that answers from an organizational knowledge base and records unanswered questions for human review. The bundled content uses **simulated Pitay policies** for a portfolio demo.

## Demo

| سؤال نمونه | خروجی مورد انتظار |
| --- | --- |
| زمان ارسال سفارش چقدر است؟ | متن بخش زمان ارسال با ارجاع `shipping#1` |
| حداقل تعداد سفارش عمده چقدر است؟ | حداقل تعداد در داده آزمایشی با ارجاع `products#2` |
| آیا کارت هدیه بین‌المللی دارید؟ | ثبت تیکت و نمایش کد پیگیری |

## Run locally

Requires Python 3.11 or newer. Offline demo mode requires no API key.

```bash
python -m venv .venv
```

Activate the environment in PowerShell with `.\.venv\Scripts\Activate.ps1` or on macOS/Linux with `source .venv/bin/activate`. You can also use the virtual environment's Python directly.

```bash
python -m pip install .
python -m uvicorn support.api:app --host 127.0.0.1 --port 8000
```

- Persian interface at [localhost:8000](http://127.0.0.1:8000/)
- OpenAPI documentation at [localhost:8000/docs](http://127.0.0.1:8000/docs)
- Latest human handoffs in the operator's terminal via `python -m support.tickets`

## Architecture

```mermaid
flowchart TD
    U["Persian UI or API client"] --> A["FastAPI"]
    A --> R["Persian lexical retrieval"]
    R --> E["Evidence selection"]
    E -->|Evidence found| C["Quoted answer and citation"]
    E -->|Missing evidence or model error| T["SQLite handoff queue"]
    T --> O["Operator CLI"]
```

- **Retrieval.** Markdown level-two headings define searchable sections. The index normalizes Persian/Arabic letters, digits and half-spaces, then ranks relevant sections using term and document frequency.
- **Evidence.** Offline mode returns the selected section verbatim. Optional LLM mode asks the model to choose a source and exact excerpt. The application returns the excerpt only if it appears in the cited section.
- **Handoff.** A question without sufficient evidence goes into a SQLite queue. Reusing a ticket request ID with the same question returns the existing ticket. Reusing it for a different question after a ticket exists returns HTTP 409.
- **Integration.** An n8n HTTP Request node or another client can call the same API and branch on `status`. A CRM or notification connector can consume the handoff result in a later integration.

## HTTP API

Example request to `POST /api/v1/questions` with `Content-Type: application/json`:

```json
{
  "question": "زمان ارسال سفارش چقدر است؟",
  "request_id": "a16caeb4-48a2-4f3d-9c8e-d71e4b9aac90"
}
```

An `answered` response includes `answer` and `source` (`ref`, `heading`). A `handoff` response includes `ticket_id` and `reason`. Supply a UUID when the client needs to retry ticket creation. `GET /health` reports the application mode.

## Optional model and custom documents

Set both `SUPPORT_LLM_MODEL` and `SUPPORT_LLM_API_KEY` in your shell environment and restart the application. Choose a model that supports Chat Completions JSON mode. Keep secrets in your own environment. Model mode transmits questions and retrieved passages to the configured provider.

| Environment variable | Default |
| --- | --- |
| `SUPPORT_LLM_BASE_URL` | `https://api.openai.com/v1` |
| `SUPPORT_LLM_MODEL` | empty (offline mode) |
| `SUPPORT_LLM_API_KEY` | empty |
| `SUPPORT_KNOWLEDGE_DIR` | bundled demo documents |
| `SUPPORT_TICKET_DB` | `data/support.sqlite3` |

To use private business documents locally, set `SUPPORT_KNOWLEDGE_DIR` to a directory outside the repository. Add UTF-8 Markdown files with short `##` sections and restart to rebuild the index.

## Tests and scope

```bash
python -m unittest discover -s tests -v
```

Tests cover the served UI, Persian normalization, grounded responses, handoff persistence and duplicate requests, validation, and provider failure. Model tests use a simulated provider response.

This portfolio MVP runs on localhost and uses simulated documents. Lexical retrieval can miss Persian paraphrases or match a section that answers only part of a question. The excerpt check verifies provenance, while semantic relevance still depends on retrieval and model selection. Tickets are stored locally and read by an operator through the CLI. Before using with real customer data, add authentication, retention controls and a protected operator workflow.
