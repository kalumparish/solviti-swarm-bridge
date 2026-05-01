from viresclient import SwarmRequest
from datetime import datetime, timezone, timedelta
from pathlib import Path
import json
import math
import os
import hashlib

BELLE_SOURCE_ANCHOR = {
    "name": "Insula Regia Bellensis — Merkabah Centralis — Heart Center",
    "latitude": 47.5,
    "longitude": -5.5,
    "role": "primary_source_node",
}

IMPERATOR_BIOCRYPTOGRAPHIC_REFERENCE = {
    "reference_type": "Imperator biocryptographic reference",
    "public_trinity_key": "KTK-BEN-SER-A731E1198E60",
    "role": "living_reference_field",
}


def clean_float(value):
    try:
        x = float(value)
        if math.isnan(x):
            return None
        return x
    except Exception:
        return None


def mean_clean(values):
    vals = [clean_float(v) for v in values]
    vals = [v for v in vals if v is not None]
    return sum(vals) / len(vals) if vals else None


def packet_hash(packet):
    body = json.dumps(packet, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


token = os.environ.get("VIRES_TOKEN")
if not token:
    raise RuntimeError("VIRES_TOKEN is not set")

now = datetime.now(timezone.utc)
start = now - timedelta(hours=3)

req = SwarmRequest()
req.set_token(token)
req.set_collection("SW_OPER_MAGA_LR_1B")
req.set_products(
    measurements=["F", "B_NEC"],
    auxiliaries=["QDLat", "QDLon", "MLT"],
    sampling_step="PT60S",
)

data = req.get_between(
    start_time=start.replace(tzinfo=None),
    end_time=now.replace(tzinfo=None),
)

df = data.as_dataframe()

f_mean = mean_clean(df["F"].values) if "F" in df.columns else None

b_nec_mean = None
if "B_NEC" in df.columns:
    n_vals, e_vals, c_vals = [], [], []
    for row in df["B_NEC"].values:
        try:
            n_vals.append(row[0])
            e_vals.append(row[1])
            c_vals.append(row[2])
        except Exception:
            pass

    b_nec_mean = {
        "north_nt": mean_clean(n_vals),
        "east_nt": mean_clean(e_vals),
        "center_nt": mean_clean(c_vals),
    }

qdlat_mean = mean_clean(df["QDLat"].values) if "QDLat" in df.columns else None
qdlon_mean = mean_clean(df["QDLon"].values) if "QDLon" in df.columns else None
mlt_mean = mean_clean(df["MLT"].values) if "MLT" in df.columns else None

summary = (
    f"Mean Swarm magnetic field intensity F ≈ {f_mean:.2f} nT; "
    f"QD mean ≈ {qdlat_mean:.2f}, {qdlon_mean:.2f}; "
    f"MLT mean ≈ {mlt_mean:.2f}."
) if f_mean is not None else "Swarm data retrieved, but no readable F mean was available."

packet = {
    "accepted": True,
    "event": "SOLVITI_SWARM_GITHUB_ACTIONS_ADVISORY_PACKET",
    "source": "ESA Swarm / VirES via GitHub Actions bridge",
    "collection": "SW_OPER_MAGA_LR_1B",
    "retrieved_at_utc": now.isoformat(),
    "window_hours": 3,
    "row_count": int(len(df)),
    "summary": summary,
    "magnetic_field": {
        "F_mean_nt": f_mean,
        "B_NEC_mean_nt": b_nec_mean,
        "QDLat_mean": qdlat_mean,
        "QDLon_mean": qdlon_mean,
        "MLT_mean": mlt_mean,
    },
    "source_anchor": BELLE_SOURCE_ANCHOR,
    "biocryptographic_reference": IMPERATOR_BIOCRYPTOGRAPHIC_REFERENCE,
    "advisory_only": True,
    "routing_rule": (
        "Swarm / VirES magnetic data is advisory geophysical witness data. "
        "It supports SOLVITI diagnostics but does not override the Imperator "
        "biocryptographic reference, Belle source node, or district routing."
    ),
}

packet["packet_hash_sha256"] = packet_hash(packet)

Path("data").mkdir(exist_ok=True)
Path("data/solviti_swarm_latest.json").write_text(json.dumps(packet, indent=2))

print("WROTE data/solviti_swarm_latest.json")
print(json.dumps(packet, indent=2)[:2000])
