<div align="center">
  <img src="assets/auralytix-cover.svg" alt="AURALYTIX research desk" width="100%">
</div>

# AURALYTIX

Search the web and YouTube for every question, inspect public GitHub repositories, and get a source-linked research brief. News and local weather are added when a question calls for them, with hourly Open-Meteo forecasts, current-affairs maps, and optional Plotly charts.

## Run locally on Windows

**Requirements:** Node.js 20 or newer, npm, and Python 3.10 or newer.

1. Copy `backend/.env.example` to `backend/.env` and add a reasoning provider key if you want generated answers. Keep real keys in `.env`.
2. Double-click **Start AURALYTIX.bat**, or open PowerShell in the project folder and run:

   ```powershell
   npm run dev
   ```

The launcher prepares missing dependencies, starts the backend, checks its health, starts the frontend, and opens the app. Keep its terminal open while using AURALYTIX. Press Ctrl+C to stop both services.

| Local service | Address |
| --- | --- |
| Research desk | <http://localhost:3000> |
| Backend health | <http://localhost:8010/health> |
| API reference | <http://localhost:8010/docs> |

In the search field, **Enter** submits the question and **Shift+Enter** adds a line break.

## Vercel deployment

The root vercel.json defines two services: the FastAPI API at /api/* and the Vite frontend at /. In Vercel project settings, set the project framework to Services. The frontend rewrites preserve React Router deep links, while /assets/* and /favicon.svg are served from the Vite build.

Run vercel dev -L from the repository root to exercise the service routing locally. Set backend provider secrets in the Vercel project environment; do not commit .env files. Complete the public-launch requirements below before promoting a deployment.

## What it does

- Searches the full question and related topic terms, then ranks retrieved pages against the complete request.
- Retrieves and displays related YouTube videos for every query when the public video provider has results, with a direct search link as a fallback.
- Adds current news or weather data when relevant.
- Uses Open-Meteo geocoding and forecast data for current conditions and the next 24 hourly temperatures.
- Shows a Natural Earth country map for current-affairs questions, with only source-grounded and geocoded event markers.
- Offers an optional chart recommendation after each answer. Chart data is checked against retrieved evidence/API data and charts use Plotly.
- Builds the answer from retrieved evidence in the same API request, so serverless requests do not depend on an in-memory background task. If the reasoning provider times out, the app returns source excerpts and marks the timeout separately from a search failure.
- If reasoning is unavailable, the source-based brief, links, and excerpts remain available.
- Reviews public GitHub repositories using their metadata and a small set of text files. Repository code is never executed.
- Supports voice input through the configured speech provider or a locally installed Whisper model.
- Keeps follow-up context in local SQLite storage. Conversation text expires after 24 hours.

The public search, news, weather, and video fallbacks are free to use and do not require paid API subscriptions. Their availability and response time depend on the providers. Search and reasoning calls have bounded network waits so one slow provider does not hold a request indefinitely.

## Request path

```mermaid
flowchart LR
    Q[Question] --> R[Web and video retrieval]
    Q --> C{Question needs live data?}
    C -->|News| N[News providers]
    C -->|Weather| W[Weather provider]
    C -->|Public GitHub URL| G[Repository review]
    R --> E[Deduplicated source evidence]
    N --> E
    W --> E
    G --> E
    E --> A[Grounded answer]
    A --> D[Brief, sources, and relevant visualizations]
```

## Project map

| Path | Purpose |
| --- | --- |
| `frontend/` | React and Vite research desk |
| `backend/` | FastAPI API, retrieval providers, reasoning, speech, and local session history |
| `dev.mjs` | One-command local service launcher |
| `Start AURALYTIX.bat` | Double-click Windows launcher |
| `DESIGN_AND_LAUNCH_GATES.md` | Product design rules and public-launch requirements |

## Provider setup

Set `LLM_PROVIDER` and the matching key in `backend/.env` for OpenRouter, Groq, OpenAI, or a local Ollama instance. Without a configured reasoning provider, AURALYTIX still returns retrieved sources and a source-based response. Optional paid search integrations remain off unless `ENABLE_PAID_APIS=true`; public fallbacks are used by default.

Chart recommendations and current-affairs event extraction use local Ollama through `OLLAMA_BASE_URL` and `OLLAMA_MODEL`; start Ollama and make the selected model available to use those optional features. Weather, search, source cards, and the neutral country map remain available when Ollama is offline.

Every query is sent to web and YouTube search; news, weather, and repository-specific retrieval are added when relevant. Request diagnostics distinguish provider connection failures and timeouts from a successful search with no matches. Follow-up context is stored in the local SQLite database for up to 24 hours. Review the provider settings and retention behavior before using this project with sensitive queries.

## Public launch requirements

A GitHub repository is source code, not website hosting. Complete and verify the custom domain, favicon, hosting-badge removal, privacy policy, terms and conditions, operator identity, support contact, governing law, and actual provider and retention disclosures before deploying the website. The current legal pages still need their operator-specific details. See [DESIGN_AND_LAUNCH_GATES.md](DESIGN_AND_LAUNCH_GATES.md).
