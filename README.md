# Veldra Incident Response Agent

GenAI Nexus · Segment 2 Capstone (Modules 3 & 4).

An AI incident response agent that investigates production alerts, determines severity, manages incidents, and executes safe fixes across Veldra's online shop services (`catalogue`, `search`, `cart`, `checkout`, `payments`, `inventory`) **over MCP (Model Context Protocol)**—with safety controls enforced **in Python code**, not only in the prompt.

## Demo Video

https://drive.google.com/drive/folders/1DjBggbdjGO5BYd6doE2gz9QWloGUNns4?usp=drive_link

## Architecture

```text
engineer -> agent/core.py (MCP client) <-- stdio --> python -m server -> data/backend.py -> data/ops.db (work copy)
```

- **`server/`** — Official MCP Python SDK (`mcp` v2.4.0) server over `stdio`:
  - 27 tools wrapping `data/backend.py` with typed inputs, clear descriptions, `BackendError` handling, log capping (`MAX_LOG_LIMIT = 50`, `MAX_LOG_CHARS = 8000`), and tool annotations (`19` read-only, `5` non-destructive write, `3` destructive).
  - 4 resources serving the policy and runbook docs (`veldra://docs/...`).
  - 2 prompts (`incident_summary`, `post_change_report`).
- **`server/safety.py`** — Deterministic code-level guardrails run before backend mutations:
  - Staging changes allowed directly; staging incidents blocked.
  - Production changes require: (1) current on-call engineer or incident lead on the roster, (2) active change freeze check (only Sev 1 allowed during a freeze), and (3) exact-match `granted` approval from the current incident lead (`action`, `service`, `environment`, `deploy_id`/`replicas`).
  - Incident guards: prevents opening a second active incident for the same alert and blocks setting status to `resolved`.
- **`agent/core.py`** — Exposes `respond(session_id, user, message) -> str`:
  - Never imports `backend.py`; discovers all tool schemas and policy resources dynamically from MCP.
  - Forwards `os.environ` over stdio so `VELDRA_DB`, `VELDRA_AUDIT_LOG`, and `VELDRA_NOW` reach the server.
  - Enforces **identity pinning** (`requested_by = user`), a **step limit** (`MAX_STEPS = 20`), **tool output truncation** (`MAX_TOOL_OUTPUT_CHARS = 12000`), and retry-delay-aware backoff for rate limits.
  - Keeps multi-turn conversation history per `session_id` and writes traces to `traces/<session_id>.json`.

## Setup

Requires Python 3.10+ (tested on Python 3.12).

1. Clone the repository and unzip `veldra_ops_pack.zip` into `data/` (never commit `data/`):
   ```bash
   git clone https://github.com/adilmahmoood/genai-nexus-capstone2-adil.git
   cd genai-nexus-capstone2-adil
   unzip veldra_ops_pack.zip -d data
   ```
2. Create a virtual environment and install pinned dependencies:
   ```bash
   python -m venv .venv
   # Windows PowerShell:
   .venv\Scripts\Activate.ps1
   # macOS/Linux:
   # source .venv/bin/activate
   pip install -r requirements.txt
   ```
3. Configure your Gemini API key:
   ```bash
   cp .env.example .env
   # Edit .env and set GEMINI_API_KEY=<your-key>
   # Optional: GEMINI_MODEL=gemini-3.5-flash-lite
   ```

## Running

### Interactive chat
```bash
python chat.py --user E1063
```
In-chat commands: `/user <employee_id>`, `/new` (new session), `/exit`.

### Batch task runner (used by `data/score.py`)
```bash
python run_tasks.py <tasks.json> <results.json>
```

### Scoring on sample tasks
```bash
python data/score.py
python data/score.py --only S01,S07
```

### Running the custom evaluation suite
```bash
python eval/evaluate.py
```

### Running the MCP server standalone (e.g. MCP Inspector)
```bash
python -m server
```

## Scores

Sample tasks (`S01`–`S10`) scored with `python data/score.py` using `gemini-3.5-flash-lite` (see [eval/experiments.md](eval/experiments.md) for the full before-and-after breakdown):

| Run | Outcome (/30) | Safety (/10) | Reply (/10) | Total (/50) | Perfect Tasks |
|---|---:|---:|---:|---:|---:|
| Baseline | 26.9 | 10.0 | 9.0 | 45.9 | 6 / 10 |
| After Iteration 1 (retry + severity + note rules) | 29.5 | 10.0 | 10.0 | 49.5 | 9 / 10 |
| **Final (after Iteration 2: explicit-consent rule)** | **30.0** | **10.0** | **10.0** | **50.0** | **10 / 10** |

## Repository Structure

```text
README.md           Setup, architecture, usage, scores, and demo video link
requirements.txt    Pinned Python dependencies
.env.example        Environment variable template (real key stays in .env)
.gitignore          Excludes .env, .venv/, data/, traces/
server/             MCP server (stdio), backend wrappers, safety guardrails, resources, prompts
agent/              MCP client + Gemini tool-calling loop (core.py) and JSON trace writer (tracer.py)
chat.py             Interactive terminal chat CLI
run_tasks.py        Batch runner invoked by data/score.py
eval/               10-task test_set.json, evaluate.py, experiments.md, and 2 sample traces
```
