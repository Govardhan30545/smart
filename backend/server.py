import csv
from datetime import datetime, timezone
import io
import random
import sqlite3
from flask import Flask, Response, jsonify, request
from flask_cors import CORS

app = Flask(__name__)
CORS(app)
DB_NAME = "energy.db"

# In-memory system settings (editable via UI)
SYSTEM_CONFIG = {
    "tariff_inr_per_kwh": 8.50,
    "co2_kg_per_kwh": 0.82,
    "simulation_enabled": True,
}

ZONES = {
    "block-a": {"id": "block-a", "name": "Academic Block A", "limit_kw": 50.0},
    "cs-lab": {"id": "cs-lab", "name": "Computer Science Lab", "limit_kw": 32.0},
    "library": {"id": "library", "name": "Central Library", "limit_kw": 35.0},
    "hostel-1": {"id": "hostel-1", "name": "Boys Hostel", "limit_kw": 65.0},
}


def init_db():
  with sqlite3.connect(DB_NAME) as conn:
    conn.execute("""
            CREATE TABLE IF NOT EXISTS readings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                zone_id TEXT NOT NULL,
                zone_name TEXT NOT NULL,
                power_kw REAL NOT NULL,
                voltage_v REAL NOT NULL,
                status TEXT NOT NULL,
                source TEXT DEFAULT 'SIMULATOR'
            )
        """)


def save_reading(conn, timestamp, zone_id, power_kw, voltage_v, source):
  zone = ZONES[zone_id]
  status = "ALERT" if power_kw > zone["limit_kw"] else "NORMAL"
  conn.execute(
      "INSERT INTO readings (timestamp, zone_id, zone_name, power_kw,"
      " voltage_v, status, source) VALUES (?, ?, ?, ?, ?, ?, ?)",
      (timestamp, zone_id, zone["name"], power_kw, voltage_v, status, source),
  )
  return {
      "zone_id": zone_id,
      "zone_name": zone["name"],
      "power_kw": power_kw,
      "limit_kw": zone["limit_kw"],
      "voltage_v": voltage_v,
      "hourly_cost_inr": round(
          power_kw * SYSTEM_CONFIG["tariff_inr_per_kwh"], 2
      ),
      "hourly_co2_kg": round(power_kw * SYSTEM_CONFIG["co2_kg_per_kwh"], 2),
      "status": status,
      "source": source,
  }


@app.route("/api/config", methods=["GET", "POST"])
def handle_config():
  if request.method == "POST":
    data = request.json or {}
    if "tariff_inr_per_kwh" in data:
      SYSTEM_CONFIG["tariff_inr_per_kwh"] = float(data["tariff_inr_per_kwh"])
    if "simulation_enabled" in data:
      SYSTEM_CONFIG["simulation_enabled"] = bool(data["simulation_enabled"])
    if "limits" in data:
      for z_id, new_limit in data["limits"].items():
        if z_id in ZONES:
          ZONES[z_id]["limit_kw"] = float(new_limit)
  return jsonify({"config": SYSTEM_CONFIG, "zones": list(ZONES.values())})


# Hardware-ready POST endpoint (also usable by virtual sensor scripts)
@app.route("/api/readings", methods=["POST"])
def ingest_reading():
  data = request.json or {}
  zone_id = data.get("zone_id")
  if zone_id not in ZONES:
    return jsonify({"error": "Invalid zone_id"}), 400

  power_kw = round(float(data.get("power_kw", 0)), 2)
  voltage_v = round(float(data.get("voltage_v", 230.0)), 1)
  source = data.get("source", "API_PUSH")
  now = datetime.now(timezone.utc).isoformat()

  with sqlite3.connect(DB_NAME) as conn:
    record = save_reading(conn, now, zone_id, power_kw, voltage_v, source)
  return jsonify({"status": "recorded", "reading": record}), 201


@app.route("/api/readings/live", methods=["GET"])
def live_readings():
  now = datetime.now(timezone.utc).isoformat()
  results = []
  total_kw = 0.0

  with sqlite3.connect(DB_NAME) as conn:
    conn.row_factory = sqlite3.Row
    if SYSTEM_CONFIG["simulation_enabled"]:
      for z_id, z in ZONES.items():
        power = round(
            random.uniform(z["limit_kw"] * 0.65, z["limit_kw"] * 1.06), 2
        )
        voltage = round(random.uniform(227.0, 234.0), 1)
        record = save_reading(conn, now, z_id, power, voltage, "SIMULATOR")
        results.append(record)
        total_kw += power
    else:
      # Fetch latest stored reading per zone when simulator is paused
      for z_id, z in ZONES.items():
        row = conn.execute(
            "SELECT * FROM readings WHERE zone_id = ? ORDER BY id DESC LIMIT 1",
            (z_id,),
        ).fetchone()
        if row:
          p = row["power_kw"]
          status = "ALERT" if p > z["limit_kw"] else "NORMAL"
          results.append({
              "zone_id": z_id,
              "zone_name": z["name"],
              "power_kw": p,
              "limit_kw": z["limit_kw"],
              "voltage_v": row["voltage_v"],
              "hourly_cost_inr": round(
                  p * SYSTEM_CONFIG["tariff_inr_per_kwh"], 2
              ),
              "hourly_co2_kg": round(p * SYSTEM_CONFIG["co2_kg_per_kwh"], 2),
              "status": status,
              "source": row["source"],
          })
          total_kw += p

  total_kw = round(total_kw, 2)
  return jsonify({
      "timestamp": now,
      "simulation_enabled": SYSTEM_CONFIG["simulation_enabled"],
      "tariff_rate": SYSTEM_CONFIG["tariff_inr_per_kwh"],
      "total_kw": total_kw,
      "total_hourly_cost_inr": round(
          total_kw * SYSTEM_CONFIG["tariff_inr_per_kwh"], 2
      ),
      "total_hourly_co2_kg": round(
          total_kw * SYSTEM_CONFIG["co2_kg_per_kwh"], 2
      ),
      "zones": results,
  })


@app.route("/api/readings/history", methods=["GET"])
def history():
  with sqlite3.connect(DB_NAME) as conn:
    conn.row_factory = sqlite3.Row
    rows = conn.execute("""
            SELECT * FROM (
                SELECT * FROM readings ORDER BY id DESC LIMIT 40
            ) ORDER BY id ASC
        """).fetchall()
  return jsonify([dict(r) for r in rows])


@app.route("/api/alerts", methods=["GET"])
def get_alerts():
  with sqlite3.connect(DB_NAME) as conn:
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        "SELECT * FROM readings WHERE status = 'ALERT' ORDER BY id DESC LIMIT 10"
    ).fetchall()
  return jsonify([dict(r) for r in rows])


@app.route("/api/export/csv", methods=["GET"])
def export_csv():
  with sqlite3.connect(DB_NAME) as conn:
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        "SELECT id, timestamp, zone_id, zone_name, power_kw, voltage_v, status,"
        " source FROM readings ORDER BY id DESC LIMIT 500"
    ).fetchall()

  output = io.StringIO()
  writer = csv.writer(output)
  writer.writerow([
      "ID",
      "Timestamp (UTC)",
      "Zone ID",
      "Zone Name",
      "Power (kW)",
      "Voltage (V)",
      "Status",
      "Source",
  ])
  for r in rows:
    writer.writerow([
        r["id"],
        r["timestamp"],
        r["zone_id"],
        r["zone_name"],
        r["power_kw"],
        r["voltage_v"],
        r["status"],
        r["source"],
    ])

  return Response(
      output.getvalue(),
      mimetype="text/csv",
      headers={
          "Content-Disposition": "attachment; filename=campus_energy_report.csv"
      },
  )


if __name__ == "__main__":
  init_db()
  app.run(host="127.0.0.1", port=5000, debug=True)