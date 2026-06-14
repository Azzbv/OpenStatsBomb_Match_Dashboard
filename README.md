# Match Analysis Dashboard

A high-performance football analytics platform built with Streamlit and Python. This dashboard provides deep tactical insights using StatsBomb event data, focusing on match flow, spatial topology, and player performance metrics.

## Key Features

- **Match Flow & xG Timeline**: Real-time cumulative xG visualization and match statistics comparison.
- **Spatial Topology**: Interactive shot maps and activity heatmaps for teams and individual players.
- **Tactical Metrics**: Field Tilt analysis, PPDA (Passes Per Defensive Action) proxies, and progressive pass identification.
- **Automated Insights**: Rule-based coaching takeaways and player impact scores.
- **Sector Analysis**: Zonal control and turnover heatmaps using pitch discretization.

## Technical Architecture

The project follows a modular design pattern for scalability and maintainability:

- **`app.py`**: Main entrypoint and UI orchestration.
- **`src/config.py`**: Runtime configuration (data source + API location).
- **`src/data_loader.py`**: Data access layer; switches between `statsbombpy` and the REST API.
- **`src/api_client.py`**: Football Data Platform API client + StatsBomb payload adapter (WIP).
- **`src/metrics.py`**: Core business logic for advanced football metrics calculation.
- **`src/visuals.py`**: Data visualization layer leveraging `Plotly` and `mplsoccer`.
- **`src/insights.py`**: Analytical engine for generating automated tactical reviews.
- **`src/style.py`**: Minimalist design system (CSS + match-header component).
- **`src/translations.py`**: UI string table.

## Installation

1. **Clone the repository**:
   ```bash
   git clone https://github.com/your-username/match-analysis-dashboard.git
   cd match-analysis-dashboard
   ```

2. **Set up virtual environment**:
   ```bash
   python -m venv .venv
   source .venv/bin/activate  # Windows: .venv\Scripts\activate
   ```

3. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

## Usage

Launch the dashboard locally:
```bash
streamlit run app.py
```

Navigate through the sidebar to select competitions, seasons, and specific matches. Use the **Mode** selector to switch between Team Analysis, Player Profiles, Comparison views, and Post-Match Reviews.

## Data Source

By default the dashboard reads StatsBomb open data via `statsbombpy`. It can
instead source data from the Football Data Platform REST API (see `api.md`).

> **⚠️ API support is a work in progress.** The default and supported backend is
> StatsBomb open data (`FDP_DATA_SOURCE=statsbomb`). API mode is functional but
> not yet production-ready — it depends on the API providing an indexed equality
> filter on `match_id` for raw events (see note below), and has only been
> validated against mocked/sample data. Use it for evaluation only.

The backend is selected by configuration — environment variables or
`.streamlit/secrets.toml` — so it can be pointed at a deployed server without
code changes:

| Setting             | Default                 | Purpose                                            |
|---------------------|-------------------------|----------------------------------------------------|
| `FDP_DATA_SOURCE`   | `statsbomb`             | `statsbomb` (open data) or `api` (REST API)        |
| `FDP_API_BASE_URL`  | `http://localhost:8000` | API base URL — change for the localhost→server move |
| `FDP_API_TIMEOUT`   | `30`                    | Per-request timeout in seconds                     |

```bash
# Example: use the API on a deployed host
export FDP_DATA_SOURCE=api
export FDP_API_BASE_URL=https://fdp.example.com
streamlit run app.py
```

In API mode, rich event fields (xG, pass outcomes, locations, positions,
tactics) are read from the raw StatsBomb payloads under `/api/raw/statsbomb`
and flattened to the same shape `statsbombpy` produces, so all dashboard
features are preserved. This relies on the API supporting an indexed equality
filter on `match_id` for raw events.

## Testing & Security

The project includes a suite of unit and security tests.

Run tests:
```bash
$env:PYTHONPATH="."; pytest
```
