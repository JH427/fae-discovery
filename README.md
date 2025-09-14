# Fully Automated Enterprises LLC — Discovery AI Agent (Textual TUI)

Find and prioritize CURRENT work opportunities (jobs, RFPs, partner/vendor requests, tenders) for Fully Automated Enterprises LLC. The app is a Textual TUI that orchestrates a LangGraph workflow, searches the web via pluggable providers, scrapes pages, extracts structured leads with OpenAI, scores them for fit/urgency, and saves to SQLite. A Monitor tab streams live logs while the agent runs.

## Highlights

- Textual TUI with live monitoring
  - Monitor tab streams logs line‑by‑line (no buffering), shows a stage progress bar and spinner.
  - Inputs: niche/keywords, location, search provider, results per query, time range (any/week/month/3 months).
  - Actions: Run, Cancel (cooperative between stages), Refresh Saved, Open URL.
- “Current” focused prompts
  - The workflow passes today’s date and current year to the LLM to bias queries/extraction/scoring toward fresh items (e.g., “RFP 2025”, “apply by”, “hiring now”).
- Search providers with recency filters
  - SerpAPI (Google) with time filtering (`tbs=qdr:w/m/m3`).
  - Serper.dev (Google) with time filtering via `tbs`.
  - Exa.ai (semantic web search; minimal integration).
  - Tavily with `time_range` when supported.
  - DuckDuckGo Instant Answer as a keyless fallback.
- Storage and scoring
  - SQLite database at `data/leads.db` with fields for company, role, contact, URL, title, notes, date_posted, score, timestamps.
  - LLM‑based scoring favors recent, clearly open opportunities.
- Logging and observability
  - Console + file logs (`logs/fae.log`) and mirrored to the Monitor tab in the UI.

## Install

PowerShell (Windows):

```powershell
cd fae-discovery
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Configure

Copy `.env.example` to `.env` and set the following variables (all are read at runtime):

- `OPENAI_API_KEY` (required): for query generation, extraction, and scoring.
- `TAVILY_API_KEY` (optional): better results than the keyless fallback.
- `SERPAPI_API_KEY` (optional): Google search with date filters.
- `SERPER_API_KEY` (optional): Alternative Google SERP provider.
- `EXA_API_KEY` (optional): Exa.ai search.
- `RESULTS_PER_QUERY` (default 6): per query result count.
- `MAX_PAGES` (default 12): pages fetched from combined search results.
- `TIME_RANGE` (any|week|month|3months; default month): recency filter for providers that support it.
- `DATABASE_PATH` (default `./data/leads.db`): SQLite path.
- `LOG_FILE` (default `./logs/fae.log`): log file path.

## Run

```powershell
python run_tui.py
```

Keyboard shortcuts:

- `r` Run discovery
- `c` Cancel (cooperative; takes effect at stage boundaries)
- `s` Refresh saved leads
- `o` Open selected lead URL in your browser
- `q` Quit

## How It Works (Architecture)

- TUI (`fae_discovery/tui/textual_app.py:1`)
  - Sidebar form → kicks off a run and streams logs to the Monitor tab.
  - New Leads and Saved tabs show structured leads with scores and dates.
- Workflow (`fae_discovery/graph.py:1`) — LangGraph state machine
  1) Generate Queries (LLM; includes today’s date/year for “current” bias)
  2) Search Web (provider with recency filters)
  3) Fetch Pages (httpx + BeautifulSoup)
  4) Extract Leads (LLM JSON → company/role/contact/url/title/notes/date_posted)
  5) Score & Save (LLM scoring 0‑100; persists to SQLite)
- Providers (`fae_discovery/search/*.py`)
  - `serpapi.py`, `tavily.py`, `duckduckgo.py`; auto‑select if provider empty.
- LLM helpers (`fae_discovery/llm.py:1`)
  - Uses Chat Completions; requests JSON mode where available; robust JSON parsing fallback.
- Storage (`fae_discovery/db.py:1`)
  - Creates `data/leads.db` on first run; sorts by score then recency.
- Scraping (`fae_discovery/scraping.py:1`)
  - Follows redirects, extracts title and visible text.
- Logging (`fae_discovery/logging_util.py:1`)
  - Unified “fae” logger → console, file, and Monitor tab.

## Troubleshooting

- Monitor is quiet or logs appear late
  - Ensure you’re on the Monitor tab; logs stream line‑by‑line. If still empty, check `logs/fae.log` for errors.
- No results or few leads
  - Add `TAVILY_API_KEY` or `SERPAPI_API_KEY` in `.env`; DuckDuckGo fallback is limited.
  - Try a broader niche, adjust `TIME_RANGE` to `week` or `month`.
- OPENAI errors
  - Confirm `OPENAI_API_KEY` is set; your account has access to the chosen model (`gpt-4o-mini` by default).
- Cancel doesn’t stop immediately
  - Cancel is cooperative; it stops at the next stage boundary.

## Notes & Limits

- Respect site terms and robots; this fetches public pages for analysis.
- The agent is synchronous per run; for massive crawls, consider a job queue.
- Default model is set in code (`fae_discovery/llm.py:1`). If you want a different model, change it there.

## Roadmap Ideas

- Add a “Debug” toggle in the UI to switch log levels.
- Provider mix: Bing/News APIs; RSS ingestion for RFP/job feeds.
- Export leads (CSV/JSON) and quick outreach templates.

## GitHub Setup

- Initialize and push:
  ```powershell
  cd fae-discovery
  git init
  git add .
  git commit -m "Initial commit: FAE Discovery TUI"
  git branch -M main
  git remote add origin https://github.com/<your-org-or-user>/fae-discovery.git
  git push -u origin main
  ```
- Secrets: Never commit `.env`. Copy `.env.example` and keep your local `.env` out of git (already in `.gitignore`). If you add workflows that need API keys, store them in GitHub Actions Secrets (Settings → Secrets and variables → Actions): `OPENAI_API_KEY`, `SERPAPI_API_KEY`, `SERPER_API_KEY`, `TAVILY_API_KEY`, `EXA_API_KEY`.
- CI: A basic GitHub Actions workflow is included at `.github/workflows/ci.yml` to install deps and syntax-check the code on push/PR.
