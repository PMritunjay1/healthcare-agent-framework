# Healthcare Agent Framework

[Open the Streamlit demo](https://healthcare-agent-iiit.streamlit.app/)

A Python teaching project for exploring health information, scheduling sample visits and managing fictional notes in one chat. It does not connect to a hospital, accept real bookings or diagnose conditions. Use invented details only.

## Try a complete workflow

1. Choose **Study hypertension** to see a source-linked answer. Type `topics` to list the supported topics.
2. Enter `summary for Sarah Tancredi` to inspect a fictional note.
3. Enter `schedule an appointment`. Supply a fictional name, a future date in YYYY-MM-DD format and a fictional clinic. Type `cancel` to leave the flow.
4. Use `get appointments for Alex Ray` with the name you entered. **Reset demo** clears the session and restores the samples.

Note commands use the full fictional name. For example:

```text
enter note: Alex Ray, 2001-07-25, Follow-up requested
update note for Alex Ray: Visit completed
delete notes for Alex Ray
```

Updates affect the latest note. Deletion requires a separate confirmation. The web app keeps one in-memory SQLite workspace per Streamlit session. A new connection can start a fresh workspace. The CLI instead uses a local demo.sqlite3 file.

## How requests flow

```mermaid
flowchart LR
  UI[Streamlit or CLI] --> R[Python orchestrator]
  R --> N[Note handler]
  R --> S[Booking state machine]
  N --> D[(SQLite)]
  S --> D
  R --> Q[Study question handler]
  Q --> T[Curated topic retrieval]
  T --> A[Source summary]
  T -. opt in .-> G[OpenAI explanation]
  Q -. local research option .-> M[MiniLM and FAISS over MedQA]
```

Explicit commands control writes. A language model cannot choose a database operation. The default study library matches topic names and aliases against seven summaries with [WHO fact sheet links](data/topics.json). It returns a fixed summary for a recognized topic and asks for clarification on ambiguous or unsupported topics. This small library cannot cover every question. Safety filters are limited and do not provide clinical triage.

## Run locally

Use Python 3.12 or newer in a virtual environment. From the project root:

```sh
python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
# macOS or Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Run `python main.py` for the CLI or `python -m unittest discover -s tests -v` for workflow and Streamlit tests. The tests mock generation and require no paid calls.

## Optional research modes

- **Generated explanations.** Set `HEALTHCARE_GENERATE=1` and `OPENAI_API_KEY` in the process environment or the hosting secrets manager. Billing may apply. The prompt uses a matched library title, a preset focus and its source summary. Raw chat and records are excluded. Generated answers may contain mistakes. Provider failures fall back to the summary.
- **MedQA retrieval.** For local experiments install `requirements-local.txt`, run `python download_medqa.py` and set `HEALTHCARE_MEDQA=1`. An unmatched study question can load the training split and MiniLM on demand. FAISS ranks normalized vectors by inner product. A qualifying match displays the example and its dataset answer. This is a separate retrieval experiment. No training or benchmark accuracy is implied. Check dataset terms and allow space for model and data downloads.
- **Mock EMR.** The optional Selenium WebAgent targets the local HTML fixture only. The hosted app saves demo notes directly in its workspace. The legacy Ollama retrieval experiment in retrieval_system.py is separate from the hosted flow.

## Deployment

Streamlit Community Cloud uses branch `main`, entry point `app.py` and `requirements.txt`. No secrets, vector cache, downloaded dataset or browser driver are required to boot. An inactive deployment may need to wake before it responds.
