import random
import time
import urllib.request
import json

API_URL = "http://127.0.0.1:5000/api/readings"
ZONES = ["block-a", "cs-lab", "library", "hostel-1"]

print("Starting Virtual IoT Smart Meter Node... Press Ctrl+C to stop.")
while True:
  for zone in ZONES:
    payload = json.dumps({
        "zone_id": zone,
        "power_kw": round(random.uniform(22.0, 68.0), 2),
        "voltage_v": round(random.uniform(228.0, 233.0), 1),
        "source": "VIRTUAL_ESP32_NODE",
    }).encode("utf-8")

    req = urllib.request.Request(
        API_URL, data=payload, headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req) as resp:
      print(f"Sent {zone} -> HTTP {resp.status}")
  time.sleep(4)