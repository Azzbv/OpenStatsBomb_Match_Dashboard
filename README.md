# Match Analysis Dashboard

A high-performance football analytics platform built with Streamlit and Python. This dashboard provides deep tactical insights using StatsBomb event data, focusing on match flow, spatial topology, and player performance metrics.

## Key Features

- **Match Flow & xG Timeline**: Real-time cumulative xG visualization and match statistics comparison.
- **Spatial Topology**: Interactive shot maps and activity heatmaps for teams and individual players.
- **Tactical Metrics**: Field Tilt analysis, PPDA (Passes Per Defensive Action) proxies, and progressive pass identification.
- **Automated Insights**: Rule-based coaching takeaways and player impact scores.
- **Sector Analysis**: Zonal control and turnover heatmaps using pitch discretization.
- **Multi-language Support**: Full localization for English (EN) and Polish (PL).

## Technical Architecture

The project follows a modular design pattern for scalability and maintainability:

- **`app.py`**: Main entrypoint and UI orchestration.
- **`src/data_loader.py`**: Data access layer interfacing with the `statsbombpy` API.
- **`src/metrics.py`**: Core business logic for advanced football metrics calculation.
- **`src/visuals.py`**: Data visualization layer leveraging `Plotly` and `mplsoccer`.
- **`src/insights.py`**: Analytical engine for generating automated tactical reviews.
- **`src/translations.py`**: Internationalization (i18n) management.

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

## Testing & Security

The project includes a suite of unit and security tests.

Run tests:
```bash
$env:PYTHONPATH="."; pytest
```
