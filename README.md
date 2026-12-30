# NSE Stock Watchlist MCP Agent

A Chrome plugin whose agent (Gemini or Ollama) uses local stock tools and my own MCP server.

## Architecture

![Architecture diagram](docs/architecture.svg)

## Tools

| MCP tool (my server) | Type | What it does |
|---|---|---|
| `research_company` | Internet | NSE price (Yahoo Finance) and news (GNews) |
| `manage_watchlist` | File CRUD | Targets and notes in `research_data/watchlist.json` |
| `show_watchlist_dashboard` | Prefab UI | Builds the dashboard |

Local tools in the backend: `find_nse_symbol`, `get_stock_price`, `get_stock_news`,
`analyze_news_price_impact`, `create_price_alert`.

## Dashboard (Prefab)

Summary figures, a searchable and sortable comparison table, a tab per stock, progress towards
each target, a movement chart, news with sources and dates, and warnings for saved news.
It is a read-only snapshot: ask the agent to show it again after a change.

## Setup (Python 3.11+, Chrome)

    python -m venv .venv
    .venv\Scripts\activate
    pip install -r backend/requirements.txt -r requirements-mcp.txt
    copy .env.example .env

Add `GEMINI_API_KEY` and `GNEWS_API_KEY` to `.env`. To keep it elsewhere, set `STOCK_AGENT_ENV`
to its full path in both command windows. Ollama is optional.

## Run (two windows, venv active)

    python -m mcp_server.server                      (window 1, project folder)
    cd backend && python -m uvicorn main:app --port 8000     (window 2)

In `chrome://extensions`, turn on Developer mode, "Load unpacked", select `extension`.

## Demo prompt (all three MCP tools)

"Research Infosys. Add it to my watchlist with a target price 5% above the current price and a
note summarising the latest news. Then show my watchlist dashboard."

Click "Open watchlist dashboard". The page includes the Prefab renderer, so it does not load it from a CDN.
CRUD follow-ups: "Show my watchlist", "Change the Infosys note to ...", "Remove Infosys".

## Safety demos (restart the MCP server after each change)

| Setting | Effect |
|---|---|
| `set MCP_READ_ONLY=true` | Add, update and delete return `PERMISSION_DENIED` |
| `set SIMULATE_FAILURE=news` | News fails; saved news is used with its original date |
| `set SIMULATE_FAILURE=price` | Price fails; saved data is used, if any |

Clear with `set NAME=`. Values you `set` take priority over lines in `.env`.
Read-only is a server-wide mode, not per-user login.

## Error handling

Tool failures tell the model what to do next. Also handled: MCP server not running, damaged
`watchlist.json` or cache, duplicate or missing entries, out-of-range targets, unclear company
names and empty updates.

## Contract tests (no LLM, no internet)

    python -m pytest -v

They cover the three tools, CRUD, read-only refusal, path traversal, news and price failures,
damaged files, a stopped MCP server and dashboard output.

## Limits
NSE only.
Data may be delayed. News is limited to a few GNews articles. Not investment advice.
