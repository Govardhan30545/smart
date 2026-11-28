# Smart Campus Energy Monitoring System

A full-stack IoT-ready energy monitoring platform built with Python (Flask), SQLite, and Chart.js. Designed to ingest real-time electrical telemetry from campus buildings (via built-in simulator, virtual IoT nodes, or ESP32 hardware), detect threshold overloads, estimate hourly electricity costs and carbon emissions, and export audit reports.

## Project Structure

    smart/
    ├── backend/
    │   ├── server.py          # Flask REST API, SQLite persistence, CSV export & config endpoints
    │   └── virtual_meter.py   # Standalone virtual IoT node simulating HTTP POST sensor packets
    ├── frontend/
    │   └── index.html         # Real-time dashboard with Chart.js trends, alerts & threshold controls
    ├── .gitignore
    ├── README.md
    └── requirements.txt

## Quick Start (Windows)

1. **Create & activate virtual environment:**

        python -m venv venv
        venv\Scripts\activate
        pip install -r requirements.txt

2. **Start the backend API server:**

        cd backend
        python server.py

3. **Launch the dashboard:**
   Open `frontend/index.html` in any modern web browser.

4. **(Optional) Run the Virtual IoT Meter Node:**
   Toggle **Simulator: ON** to **PAUSED** on the dashboard, open a second terminal with `(venv)` active, and run:

        cd backend
        python virtual_meter.py

## REST API Endpoints

- `GET /api/readings/live` — Fetch latest campus load, hourly cost (₹), CO2 rate, and zone statuses.
- `POST /api/readings` — Ingest real or virtual sensor data (`zone_id`, `power_kw`, `voltage_v`, `source`).
- `GET /api/readings/history` — Retrieve recent chronological readings for trend charts.
- `GET /api/alerts` — List recent threshold breach events.
- `GET /api/config` & `POST /api/config` — Read or update tariff rate, zone kW limits, and simulator state.
- `GET /api/export/csv` — Download historical readings as `campus_energy_report.csv`.
