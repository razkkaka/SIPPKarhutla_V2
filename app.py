import json
import os
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import List, Optional

import joblib
import numpy as np
from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy import desc
from sqlalchemy.orm import Session

import models
import realtime_service
from database import Base, SessionLocal, engine, get_db, get_db_info

BASE_DIR = Path(__file__).resolve().parent
TEMPLATES_DIR = BASE_DIR / "templates"
STATIC_DIR = BASE_DIR / "static"
MODEL_PATH = BASE_DIR / "sipp_hotspot_model.joblib"
CSV_PATH = BASE_DIR / "kaggle_modis_weather_indonesia.csv"
WIB_TZ = timezone(timedelta(hours=7))

app = FastAPI(
    title="SIPP Karhutla - SMART Patrol Information System API",
    description="Backend REST API & Web Dashboard Kelompok 1 (Realtime Weather/Hotspot API + Relational DB + Calibrated Ensemble + HITL)",
    version="3.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

FEATURE_META = {
    "days_without_rain": {"label": "Hari Tanpa Hujan", "unit": "hari"},
    "peat": {"label": "Karakteristik Lahan Gambut", "unit": ""},
    "hotspots_7d": {"label": "Titik Panas 7 Hari Terakhir", "unit": "titik"},
    "temp_c": {"label": "Suhu Udara Siang", "unit": "°C"},
    "humidity_pct": {"label": "Kelembapan Udara Relatif", "unit": "%"},
    "rain_mm": {"label": "Curah Hujan Harian", "unit": "mm"},
}

SEED_REGIONS = [
    {
        "id": "KAB-001",
        "region_id": "KAB-001 (Kec. Sungai Apit)",
        "short_name": "Kec. Sungai Apit",
        "district": "Kab. Siak, Riau",
        "center_lat": 1.118,
        "center_lng": 102.155,
        "polygon": [
            [1.158, 102.115],
            [1.168, 102.178],
            [1.124, 102.208],
            [1.076, 102.184],
            [1.080, 102.112],
        ],
        "peat": 1,
        "default_days_without_rain": 12,
        "default_hotspots_7d": 4,
        "default_temp_c": 33.2,
        "default_humidity_pct": 58.0,
        "default_rain_mm": 0.8,
    },
    {
        "id": "KAB-002",
        "region_id": "KAB-002 (Desa Teluk Lanus)",
        "short_name": "Desa Teluk Lanus",
        "district": "Kec. Sungai Apit, Riau",
        "center_lat": 1.185,
        "center_lng": 102.025,
        "polygon": [
            [1.224, 101.982],
            [1.232, 102.055],
            [1.182, 102.082],
            [1.142, 102.046],
            [1.154, 101.976],
        ],
        "peat": 1,
        "default_days_without_rain": 11,
        "default_hotspots_7d": 3,
        "default_temp_c": 33.1,
        "default_humidity_pct": 58.5,
        "default_rain_mm": 1.0,
    },
    {
        "id": "KAB-003",
        "region_id": "KAB-003 (Sektor Pelalawan)",
        "short_name": "Sektor Pelalawan",
        "district": "Kab. Pelalawan, Riau",
        "center_lat": 0.985,
        "center_lng": 102.255,
        "polygon": [
            [1.032, 102.212],
            [1.040, 102.290],
            [0.975, 102.316],
            [0.935, 102.275],
            [0.946, 102.205],
        ],
        "peat": 0,
        "default_days_without_rain": 2,
        "default_hotspots_7d": 0,
        "default_temp_c": 29.5,
        "default_humidity_pct": 79.0,
        "default_rain_mm": 11.4,
    },
    {
        "id": "KAB-004",
        "region_id": "KAB-004 (Kec. Siak Kecil)",
        "short_name": "Kec. Siak Kecil",
        "district": "Kab. Bengkalis, Riau",
        "center_lat": 1.245,
        "center_lng": 102.185,
        "polygon": [
            [1.280, 102.140],
            [1.288, 102.222],
            [1.240, 102.244],
            [1.205, 102.202],
            [1.216, 102.136],
        ],
        "peat": 1,
        "default_days_without_rain": 16,
        "default_hotspots_7d": 5,
        "default_temp_c": 34.8,
        "default_humidity_pct": 51.0,
        "default_rain_mm": 0.2,
    },
    {
        "id": "KAB-005",
        "region_id": "KAB-005 (Kec. Bunga Raya)",
        "short_name": "Kec. Bunga Raya",
        "district": "Kab. Siak, Riau",
        "center_lat": 1.015,
        "center_lng": 102.065,
        "polygon": [
            [1.052, 102.025],
            [1.060, 102.100],
            [1.010, 102.118],
            [0.975, 102.078],
            [0.988, 102.018],
        ],
        "peat": 0,
        "default_days_without_rain": 13,
        "default_hotspots_7d": 4,
        "default_temp_c": 33.2,
        "default_humidity_pct": 58.0,
        "default_rain_mm": 0.7,
    },
]

SEED_AUDITS = [
    {
        "id": "AUD-2026-001",
        "region_id": "KAB-004 (Kec. Siak Kecil)",
        "risk_probability": 0.89,
        "risk_level": "Tinggi",
        "alert_status": "Siaga Tinggi",
        "action_type": "VERIFIKASI_RAWAN",
        "action_label": "Terverifikasi Rawan",
        "operator_name": "MA Regu 03",
        "operator_role": "Petugas",
        "notes": "Serasah gambut sangat kering, sekat kanal menyusut 40 cm. Regu siaga di sektor utara.",
        "timestamp_display": "24 Nov 2026 · 08:45 WIB",
    },
    {
        "id": "AUD-2026-002",
        "region_id": "KAB-002 (Desa Teluk Lanus)",
        "risk_probability": 0.46,
        "risk_level": "Sedang",
        "alert_status": "Waspada",
        "action_type": "VERIFIKASI_AMAN",
        "action_label": "False Alarm / Aman",
        "operator_name": "MA Regu 03",
        "operator_role": "Petugas",
        "notes": "Pengecekan lapangan menunjukkan embun tebal pagi hari, belum ada indikasi asap atau bara.",
        "timestamp_display": "24 Nov 2026 · 09:20 WIB",
    },
]

SEED_PATROLS = [
    {
        "patrol_id": "MA-REGU-03",
        "region_id": "KAB-001 (Kec. Sungai Apit)",
        "latitude": 1.1182,
        "longitude": 102.1548,
        "duration_sec": 5058,
        "distance_km": 4.7,
        "condition": "Lahan Gambut Kering",
        "notes": "Muka air kanal rendah, potensi sulutan tinggi di batas kebun warga.",
        "timestamp_local": "24 Nov 2026 · 10:15 WIB",
        "sync_mode": "Online",
    }
]


def now_wib_str() -> str:
    return datetime.now(WIB_TZ).strftime("%d %b %Y · %H:%M WIB")


def dt_to_wib_str(dt: Optional[datetime]) -> str:
    if dt is None:
        return now_wib_str()
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(WIB_TZ).strftime("%d %b %Y · %H:%M WIB")


def load_or_train_bundle():
    if MODEL_PATH.exists():
        try:
            loaded = joblib.load(str(MODEL_PATH))
            if isinstance(loaded, dict) and "rf_cal" in loaded and "gb_cal" in loaded:
                return loaded
        except Exception:
            pass
    import train_model
    target_path = Path("/tmp/sipp_hotspot_model.joblib") if os.getenv("VERCEL") else MODEL_PATH
    return train_model.train_and_save(csv_path=str(CSV_PATH), model_path=str(target_path))


bundle = load_or_train_bundle()


def format_factor_value(col: str, val) -> str:
    if col == "peat":
        return "Lahan Gambut" if int(val) == 1 else "Lahan Mineral"
    if col in ("days_without_rain", "hotspots_7d"):
        return f"{int(val)} {FEATURE_META[col]['unit']}"
    return f"{float(val):.1f} {FEATURE_META[col]['unit']}"


def build_factor_reason(col: str, val) -> str:
    if col == "hotspots_7d":
        if val >= 3:
            return "Akumulasi titik panas tinggi memicu risiko rambatan api"
        if val >= 1:
            return "Terdeteksi aktivitas titik panas dalam 7 hari terakhir"
        return "Belum terdeteksi titik panas satelit pada 7 hari terakhir"
    if col == "days_without_rain":
        if val >= 14:
            return "Kekeringan ekstrem memicu override status Siaga Tinggi"
        if val >= 8:
            return "Durasi kering menurunkan kadar air serasah permukaan"
        return "Rentang hari kering masih tergolong singkat"
    if col == "peat":
        if int(val) == 1:
            return "Gambut menyimpan bara bawah permukaan dan mudah terbakar"
        return "Tanah mineral memiliki risiko rambatan bawah tanah lebih rendah"
    if col == "humidity_pct":
        if val <= 60:
            return "Udara kering mempercepat penyulutan bahan bakar lahan"
        return "Kelembapan relatif cukup menahan penyalaan cepat"
    if col == "temp_c":
        if val >= 33:
            return "Temperatur siang tinggi mempercepat penguapan permukaan"
        return "Suhu udara berada pada rentang moderat"
    if float(val) < 1.0:
        return "Hampir tidak ada curah hujan peredam dalam 24 jam"
    return "Curah hujan membantu meredam potensi penyulutan api"


def compute_prediction(data: dict, data_source: str = "Manual Simulator") -> dict:
    t0 = time.perf_counter()
    cols = bundle["feature_cols"]
    row_arr = np.array([[float(data[c]) for c in cols]], dtype=float)
    p_rf = float(bundle["rf_cal"].predict_proba(row_arr)[0, 1])
    p_gb = float(bundle["gb_cal"].predict_proba(row_arr)[0, 1])
    prob = float(np.round(0.45 * p_rf + 0.55 * p_gb, 2))

    scores = {}
    for c in cols:
        z = (float(data[c]) - float(bundle["medians"][c])) / float(bundle["stds"][c])
        sign = -1.0 if c in ("humidity_pct", "rain_mm") else 1.0
        scores[c] = max(0.01, sign * z) * float(bundle["importances"][c])

    sorted_cols = sorted(scores.keys(), key=lambda k: scores[k], reverse=True)
    top_3 = sorted_cols[:3]
    total_top = sum(scores[k] for k in top_3) or 1.0

    top_details = []
    for k in top_3:
        share = int(round((scores[k] / total_top) * 100))
        top_details.append(
            {
                "key": k,
                "label": FEATURE_META[k]["label"],
                "value_display": format_factor_value(k, data[k]),
                "impact_pct": max(10, min(95, share)),
                "reason": build_factor_reason(k, data[k]),
            }
        )

    if prob < 0.33:
        risk_level = "Rendah"
    elif prob < 0.66:
        risk_level = "Sedang"
    else:
        risk_level = "Tinggi"

    if (risk_level == "Tinggi" and data["hotspots_7d"] >= 3) or data["days_without_rain"] >= 14:
        alert_status = "Siaga Tinggi"
    elif risk_level in ("Sedang", "Tinggi") or data["hotspots_7d"] >= 2:
        alert_status = "Waspada"
    else:
        alert_status = "Normal"

    elapsed_ms = round((time.perf_counter() - t0) * 1000, 1)

    return {
        "region_id": data["region_id"],
        "risk_probability": prob,
        "risk_level": risk_level,
        "alert_status": alert_status,
        "top_factors": top_3,
        "top_factors_detail": top_details,
        "requires_human_verification": True,
        "updated_at": now_wib_str(),
        "latency_ms": elapsed_ms,
        "data_source": data_source,
        "governance_notice": "AI bukan keputusan akhir. Temuan wajib diverifikasi oleh petugas di lapangan.",
    }


def save_prediction_record(db: Session, data: dict, pred: dict, region_code: Optional[str] = None) -> None:
    record = models.PredictionLog(
        region_code=region_code,
        region_id=pred["region_id"],
        days_without_rain=int(data["days_without_rain"]),
        peat=int(data["peat"]),
        hotspots_7d=int(data["hotspots_7d"]),
        temp_c=float(data["temp_c"]),
        humidity_pct=float(data["humidity_pct"]),
        rain_mm=float(data["rain_mm"]),
        risk_probability=float(pred["risk_probability"]),
        risk_level=pred["risk_level"],
        alert_status=pred["alert_status"],
        top_factors_json=json.dumps(pred["top_factors"]),
        latency_ms=float(pred["latency_ms"]),
        data_source=pred.get("data_source", "Manual Simulator"),
    )
    db.add(record)


def find_region_code(db: Session, region_id: str) -> Optional[str]:
    prefix = region_id.split(" ")[0].strip()
    reg = db.query(models.Region).filter(models.Region.id == prefix).first()
    if reg:
        return reg.id
    reg2 = db.query(models.Region).filter(models.Region.region_id == region_id).first()
    return reg2.id if reg2 else None


def seed_initial_database() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if db.query(models.Region).count() == 0:
            for reg in SEED_REGIONS:
                row = models.Region(
                    id=reg["id"],
                    region_id=reg["region_id"],
                    short_name=reg["short_name"],
                    district=reg["district"],
                    center_lat=reg["center_lat"],
                    center_lng=reg["center_lng"],
                    polygon_json=json.dumps(reg["polygon"]),
                    peat=reg["peat"],
                    default_days_without_rain=reg["default_days_without_rain"],
                    default_hotspots_7d=reg["default_hotspots_7d"],
                    default_temp_c=reg["default_temp_c"],
                    default_humidity_pct=reg["default_humidity_pct"],
                    default_rain_mm=reg["default_rain_mm"],
                )
                db.add(row)
            db.commit()

        if db.query(models.AuditLog).count() == 0:
            for item in SEED_AUDITS:
                db.add(models.AuditLog(**item))
            db.commit()

        if db.query(models.PatrolLog).count() == 0:
            for item in SEED_PATROLS:
                db.add(models.PatrolLog(**item))
            db.commit()

        if db.query(models.RealtimeObservation).count() == 0:
            regions_rows = db.query(models.Region).order_by(models.Region.id).all()
            region_dicts = [
                {
                    "id": r.id,
                    "region_id": r.region_id,
                    "center_lat": r.center_lat,
                    "center_lng": r.center_lng,
                    "peat": r.peat,
                    "default_days_without_rain": r.default_days_without_rain,
                    "default_hotspots_7d": r.default_hotspots_7d,
                    "default_temp_c": r.default_temp_c,
                    "default_humidity_pct": r.default_humidity_pct,
                    "default_rain_mm": r.default_rain_mm,
                }
                for r in regions_rows
            ]
            fetched_list = realtime_service.fetch_realtime_for_regions(region_dicts)
            for obs in fetched_list:
                obs_row = models.RealtimeObservation(**obs)
                db.add(obs_row)
                src_label = f"{obs['weather_source']} + {obs['hotspot_source']}" if obs["is_live"] else "Database Seed"
                pred = compute_prediction(obs, data_source=src_label)
                save_prediction_record(db, obs, pred, region_code=obs["region_code"])
            db.commit()
    finally:
        db.close()


seed_initial_database()


class HotspotRiskInput(BaseModel):
    region_id: str = Field(..., min_length=1, example="KAB-001 (Kec. Sungai Apit)")
    days_without_rain: int = Field(..., ge=0, le=120, example=12)
    peat: int = Field(..., ge=0, le=1, example=1)
    hotspots_7d: int = Field(..., ge=0, le=100, example=4)
    temp_c: float = Field(..., ge=15.0, le=50.0, example=33.2)
    humidity_pct: float = Field(..., ge=0.0, le=100.0, example=58.0)
    rain_mm: float = Field(..., ge=0.0, le=300.0, example=0.8)
    data_source: Optional[str] = Field("Manual Simulator")
    save_log: Optional[bool] = Field(True)


class TopFactorDetail(BaseModel):
    key: str
    label: str
    value_display: str
    impact_pct: int
    reason: str


class HotspotRiskOutput(BaseModel):
    region_id: str
    risk_probability: float
    risk_level: str
    alert_status: str
    top_factors: List[str]
    top_factors_detail: List[TopFactorDetail]
    requires_human_verification: bool
    updated_at: str
    latency_ms: float
    data_source: str
    governance_notice: str


class VerificationInput(BaseModel):
    region_id: str
    risk_probability: float
    risk_level: str
    alert_status: str
    action_type: str = Field(..., example="VERIFIKASI_RAWAN")
    operator_name: str = Field("MA Regu 03")
    operator_role: str = Field("Petugas")
    notes: Optional[str] = Field("")


class PatrolLogItem(BaseModel):
    patrol_id: str = Field("MA-REGU-03")
    region_id: str = Field(..., example="KAB-001 (Kec. Sungai Apit)")
    latitude: float = Field(..., example=1.1182)
    longitude: float = Field(..., example=102.1548)
    duration_sec: int = Field(5058, ge=0)
    distance_km: float = Field(4.7, ge=0.0)
    condition: str = Field("Lahan Gambut Kering")
    notes: Optional[str] = Field("")
    timestamp_local: Optional[str] = Field(None)
    sync_mode: str = Field("Online")


def get_table_counts(db: Session) -> dict:
    return {
        "regions": db.query(models.Region).count(),
        "realtime_observations": db.query(models.RealtimeObservation).count(),
        "prediction_logs": db.query(models.PredictionLog).count(),
        "audit_logs": db.query(models.AuditLog).count(),
        "patrol_logs": db.query(models.PatrolLog).count(),
    }


def build_regions_payload(db: Session) -> List[dict]:
    regions_rows = db.query(models.Region).order_by(models.Region.id).all()
    enriched = []
    for reg in regions_rows:
        latest_obs = (
            db.query(models.RealtimeObservation)
            .filter(models.RealtimeObservation.region_code == reg.id)
            .order_by(desc(models.RealtimeObservation.fetched_at), desc(models.RealtimeObservation.id))
            .first()
        )
        if latest_obs:
            values = {
                "region_id": reg.region_id,
                "days_without_rain": latest_obs.days_without_rain,
                "peat": latest_obs.peat,
                "hotspots_7d": latest_obs.hotspots_7d,
                "temp_c": latest_obs.temp_c,
                "humidity_pct": latest_obs.humidity_pct,
                "rain_mm": latest_obs.rain_mm,
            }
            weather_source = latest_obs.weather_source
            hotspot_source = latest_obs.hotspot_source
            is_live = latest_obs.is_live
            fetched_display = dt_to_wib_str(latest_obs.fetched_at)
        else:
            values = {
                "region_id": reg.region_id,
                "days_without_rain": reg.default_days_without_rain,
                "peat": reg.peat,
                "hotspots_7d": reg.default_hotspots_7d,
                "temp_c": reg.default_temp_c,
                "humidity_pct": reg.default_humidity_pct,
                "rain_mm": reg.default_rain_mm,
            }
            weather_source = "Database Default"
            hotspot_source = "Database Default"
            is_live = False
            fetched_display = dt_to_wib_str(reg.updated_at)

        src_tag = f"{weather_source} + {hotspot_source}" if is_live else "Database Cache"
        pred = compute_prediction(values, data_source=src_tag)
        enriched.append(
            {
                "id": reg.id,
                "region_id": reg.region_id,
                "short_name": reg.short_name,
                "district": reg.district,
                "center": [reg.center_lat, reg.center_lng],
                "polygon": json.loads(reg.polygon_json),
                "days_without_rain": values["days_without_rain"],
                "peat": values["peat"],
                "hotspots_7d": values["hotspots_7d"],
                "temp_c": values["temp_c"],
                "humidity_pct": values["humidity_pct"],
                "rain_mm": values["rain_mm"],
                "weather_source": weather_source,
                "hotspot_source": hotspot_source,
                "is_live": is_live,
                "fetched_at": fetched_display,
                "prediction": pred,
            }
        )
    return enriched


@app.get("/")
def serve_dashboard():
    return FileResponse(str(TEMPLATES_DIR / "index.html"))


@app.get("/api/v1/health")
def get_health(db: Session = Depends(get_db)):
    db_info = get_db_info()
    counts = get_table_counts(db)
    latest_obs = (
        db.query(models.RealtimeObservation)
        .order_by(desc(models.RealtimeObservation.fetched_at), desc(models.RealtimeObservation.id))
        .first()
    )
    return {
        "status": "online",
        "model_name": "Calibrated Ensemble (45% Random Forest + 55% Gradient Boosting)",
        "calibration": "Isotonic Regression (5-Fold CV)",
        "optimal_threshold": bundle.get("optimal_threshold", 0.34),
        "dataset_size": bundle.get("dataset_size", 6000),
        "train_size": bundle.get("train_size", 4500),
        "test_size": bundle.get("test_size", 1500),
        "metrics": bundle.get("metrics", {}),
        "comparison": bundle.get("comparison", {}),
        "database": {**db_info, "tables": counts},
        "realtime": {
            "is_live": bool(latest_obs.is_live) if latest_obs else False,
            "weather_source": latest_obs.weather_source if latest_obs else "Database Default",
            "hotspot_source": latest_obs.hotspot_source if latest_obs else "Database Default",
            "last_synced_at": dt_to_wib_str(latest_obs.fetched_at) if latest_obs else now_wib_str(),
        },
    }


@app.get("/api/v1/db/stats")
def get_database_stats(db: Session = Depends(get_db)):
    return {
        **get_db_info(),
        "tables": get_table_counts(db),
        "checked_at": now_wib_str(),
    }


@app.get("/api/v1/regions")
def get_regions(db: Session = Depends(get_db)):
    return {"regions": build_regions_payload(db)}


@app.post("/api/v1/realtime/sync")
def sync_realtime_data(db: Session = Depends(get_db)):
    regions_rows = db.query(models.Region).order_by(models.Region.id).all()
    region_dicts = [
        {
            "id": r.id,
            "region_id": r.region_id,
            "center_lat": r.center_lat,
            "center_lng": r.center_lng,
            "peat": r.peat,
            "default_days_without_rain": r.default_days_without_rain,
            "default_hotspots_7d": r.default_hotspots_7d,
            "default_temp_c": r.default_temp_c,
            "default_humidity_pct": r.default_humidity_pct,
            "default_rain_mm": r.default_rain_mm,
        }
        for r in regions_rows
    ]
    fetched_list = realtime_service.fetch_realtime_for_regions(region_dicts)
    live_count = 0
    for obs in fetched_list:
        if obs["is_live"]:
            live_count += 1
        db.add(models.RealtimeObservation(**obs))
        src_label = f"{obs['weather_source']} + {obs['hotspot_source']}" if obs["is_live"] else "Database Fallback"
        pred = compute_prediction(obs, data_source=src_label)
        save_prediction_record(db, obs, pred, region_code=obs["region_code"])
    db.commit()

    return {
        "status": "SUCCESS",
        "live_regions": live_count,
        "total_regions": len(fetched_list),
        "synced_at": now_wib_str(),
        "weather_source": fetched_list[0]["weather_source"] if fetched_list else "Database Fallback",
        "hotspot_source": fetched_list[0]["hotspot_source"] if fetched_list else "Database Fallback",
        "regions": build_regions_payload(db),
        "tables": get_table_counts(db),
    }


@app.get("/api/v1/realtime/history")
def get_realtime_history(limit: int = 25, db: Session = Depends(get_db)):
    rows = (
        db.query(models.RealtimeObservation)
        .order_by(desc(models.RealtimeObservation.fetched_at), desc(models.RealtimeObservation.id))
        .limit(min(limit, 100))
        .all()
    )
    items = [
        {
            "id": r.id,
            "region_code": r.region_code,
            "region_id": r.region_id,
            "days_without_rain": r.days_without_rain,
            "peat": r.peat,
            "hotspots_7d": r.hotspots_7d,
            "temp_c": r.temp_c,
            "humidity_pct": r.humidity_pct,
            "rain_mm": r.rain_mm,
            "weather_source": r.weather_source,
            "hotspot_source": r.hotspot_source,
            "is_live": r.is_live,
            "fetched_at": dt_to_wib_str(r.fetched_at),
        }
        for r in rows
    ]
    return {"observations": items, "total": db.query(models.RealtimeObservation).count()}


@app.get("/api/v1/predictions/history")
def get_prediction_history(limit: int = 25, db: Session = Depends(get_db)):
    rows = (
        db.query(models.PredictionLog)
        .order_by(desc(models.PredictionLog.created_at), desc(models.PredictionLog.id))
        .limit(min(limit, 100))
        .all()
    )
    items = [
        {
            "id": r.id,
            "region_id": r.region_id,
            "risk_probability": r.risk_probability,
            "risk_level": r.risk_level,
            "alert_status": r.alert_status,
            "temp_c": r.temp_c,
            "humidity_pct": r.humidity_pct,
            "days_without_rain": r.days_without_rain,
            "hotspots_7d": r.hotspots_7d,
            "rain_mm": r.rain_mm,
            "top_factors": json.loads(r.top_factors_json),
            "latency_ms": r.latency_ms,
            "data_source": r.data_source,
            "created_at": dt_to_wib_str(r.created_at),
        }
        for r in rows
    ]
    return {"predictions": items, "total": db.query(models.PredictionLog).count()}


@app.post("/api/v1/risk/predict", response_model=HotspotRiskOutput)
def predict_risk(payload: HotspotRiskInput, db: Session = Depends(get_db)):
    data = payload.model_dump()
    source = data.get("data_source") or "Manual Simulator"
    pred = compute_prediction(data, data_source=source)
    if data.get("save_log", True):
        reg_code = find_region_code(db, data["region_id"])
        save_prediction_record(db, data, pred, region_code=reg_code)
        db.commit()
    return pred


@app.get("/api/v1/audit-logs")
def list_audit_logs(db: Session = Depends(get_db)):
    rows = (
        db.query(models.AuditLog)
        .order_by(desc(models.AuditLog.created_at), desc(models.AuditLog.id))
        .all()
    )
    items = [
        {
            "id": r.id,
            "timestamp": r.timestamp_display,
            "region_id": r.region_id,
            "risk_probability": r.risk_probability,
            "risk_level": r.risk_level,
            "alert_status": r.alert_status,
            "action_type": r.action_type,
            "action_label": r.action_label,
            "operator_name": r.operator_name,
            "operator_role": r.operator_role,
            "notes": r.notes,
        }
        for r in rows
    ]
    return {"logs": items, "total": len(items)}


@app.post("/api/v1/verify")
def create_verification(payload: VerificationInput, db: Session = Depends(get_db)):
    total_existing = db.query(models.AuditLog).count()
    label_map = {
        "VERIFIKASI_RAWAN": "Terverifikasi Rawan",
        "VERIFIKASI_AMAN": "False Alarm / Aman",
        "KIRIM_PERINGATAN": "Peringatan BPBD Terkirim",
    }
    ts_str = now_wib_str()
    new_id = f"AUD-2026-{total_existing + 1:03d}"
    while db.query(models.AuditLog).filter(models.AuditLog.id == new_id).first() is not None:
        total_existing += 1
        new_id = f"AUD-2026-{total_existing + 1:03d}"

    row = models.AuditLog(
        id=new_id,
        region_id=payload.region_id,
        risk_probability=round(payload.risk_probability, 2),
        risk_level=payload.risk_level,
        alert_status=payload.alert_status,
        action_type=payload.action_type,
        action_label=label_map.get(payload.action_type, payload.action_type),
        operator_name=payload.operator_name,
        operator_role=payload.operator_role,
        notes=payload.notes or "Tidak ada catatan tambahan.",
        timestamp_display=ts_str,
    )
    db.add(row)
    db.commit()
    return {
        "status": "SUCCESS",
        "entry": {
            "id": row.id,
            "timestamp": row.timestamp_display,
            "region_id": row.region_id,
            "risk_probability": row.risk_probability,
            "risk_level": row.risk_level,
            "alert_status": row.alert_status,
            "action_type": row.action_type,
            "action_label": row.action_label,
            "operator_name": row.operator_name,
            "operator_role": row.operator_role,
            "notes": row.notes,
        },
    }


@app.get("/api/v1/patrol/logs")
def list_patrol_logs(db: Session = Depends(get_db)):
    rows = (
        db.query(models.PatrolLog)
        .order_by(desc(models.PatrolLog.created_at), desc(models.PatrolLog.id))
        .all()
    )
    items = [
        {
            "id": r.id,
            "patrol_id": r.patrol_id,
            "region_id": r.region_id,
            "latitude": r.latitude,
            "longitude": r.longitude,
            "duration_sec": r.duration_sec,
            "distance_km": r.distance_km,
            "condition": r.condition,
            "notes": r.notes,
            "timestamp_local": r.timestamp_local,
            "sync_mode": r.sync_mode,
        }
        for r in rows
    ]
    return {"logs": items, "total": len(items)}


@app.post("/api/v1/patrol/sync")
def sync_offline_patrol(items: List[PatrolLogItem], db: Session = Depends(get_db)):
    now_str = now_wib_str()
    synced_entries = []
    for item in items:
        d = item.model_dump()
        ts = d.get("timestamp_local") or now_str
        row = models.PatrolLog(
            patrol_id=d["patrol_id"],
            region_id=d["region_id"],
            latitude=d["latitude"],
            longitude=d["longitude"],
            duration_sec=d["duration_sec"],
            distance_km=d["distance_km"],
            condition=d["condition"],
            notes=d.get("notes") or "",
            timestamp_local=ts,
            sync_mode=d.get("sync_mode") or "Online",
        )
        db.add(row)
        synced_entries.append({**d, "timestamp_local": ts})
    db.commit()
    return {
        "synced_count": len(synced_entries),
        "status": "SUCCESS",
        "server_timestamp": datetime.now(WIB_TZ).isoformat(),
        "message": f"{len(synced_entries)} catatan patroli berhasil disimpan ke database relasional.",
        "entries": synced_entries,
    }
