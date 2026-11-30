# AURALYTIX AI change log

## Reliability and routing upgrade

- Fixed bare-query routing by adding [backend/intent.py](./backend/intent.py):
  bare `Pune` is general knowledge, while `weather in Pune` is weather.
- Moved routing before retrieval in [backend/agent.py](./backend/agent.py).
- Provider calls now follow the route decision; YouTube is not called for every query.
- Added validated route metadata to `plan.intent` and `dashboard_data.route`.
- Increased the default request budget and synthesis timeout through environment variables.
- Corrected Groq to use the OpenAI-compatible chat-completions endpoint.
- Fixed the root backend launcher path in [package.json](./package.json).
- Removed tracked `backend/.env`; credentials previously stored there must be rotated.

## Dashboard and visualization

- Added weather statistical summaries computed from retrieved hourly points.
- Added bar, pie, scatter, area, and line chart selection to the existing Chart.js renderer.
- Removed unused Plotly dependencies from the frontend.
- Preserved Leaflet, news, video, history, and validated dashboard plan behavior.

## Existing completed features

- Open-Meteo weather connector with normalized current and hourly data.
- Pydantic dashboard-plan validation and schema tests.
- Optional Ollama routing and Chroma context memory.
- Session-scoped SQLite history with list, open, and delete endpoints.
- React History screen and responsive dashboard renderer.

## Known limitations

- Public search, news feeds, and model providers remain dependent on network availability,
  rate limits, and provider configuration.
- Chroma memory is intentionally disabled unless Ollama is the configured runtime, or
  `CHROMA_FORCE=true` is explicitly set.
- The frontend production build still reports a non-blocking Vite chunk-size warning.
- Privacy and Terms still require operator identity, contact, jurisdiction, and deployment
  details before public launch.
