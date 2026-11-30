from datetime import datetime
from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship
from database import Base


class Region(Base):
    __tablename__ = "regions"

    id = Column(String(32), primary_key=True, index=True)
    region_id = Column(String(120), unique=True, nullable=False)
    short_name = Column(String(80), nullable=False)
    district = Column(String(100), nullable=False)
    center_lat = Column(Float, nullable=False)
    center_lng = Column(Float, nullable=False)
    polygon_json = Column(Text, nullable=False)
    peat = Column(Integer, nullable=False, default=1)
    default_days_without_rain = Column(Integer, nullable=False, default=10)
    default_hotspots_7d = Column(Integer, nullable=False, default=2)
    default_temp_c = Column(Float, nullable=False, default=32.5)
    default_humidity_pct = Column(Float, nullable=False, default=62.0)
    default_rain_mm = Column(Float, nullable=False, default=1.5)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    observations = relationship("RealtimeObservation", back_populates="region", cascade="all, delete-orphan")


class RealtimeObservation(Base):
    __tablename__ = "realtime_observations"

    id = Column(Integer, primary_key=True, autoincrement=True)
    region_code = Column(String(32), ForeignKey("regions.id"), nullable=False, index=True)
    region_id = Column(String(120), nullable=False)
    days_without_rain = Column(Integer, nullable=False)
    peat = Column(Integer, nullable=False)
    hotspots_7d = Column(Integer, nullable=False)
    temp_c = Column(Float, nullable=False)
    humidity_pct = Column(Float, nullable=False)
    rain_mm = Column(Float, nullable=False)
    weather_source = Column(String(80), nullable=False)
    hotspot_source = Column(String(80), nullable=False)
    is_live = Column(Boolean, nullable=False, default=True)
    fetched_at = Column(DateTime, default=datetime.utcnow, index=True)

    region = relationship("Region", back_populates="observations")


class PredictionLog(Base):
    __tablename__ = "prediction_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    region_code = Column(String(32), ForeignKey("regions.id"), nullable=True, index=True)
    region_id = Column(String(120), nullable=False)
    days_without_rain = Column(Integer, nullable=False)
    peat = Column(Integer, nullable=False)
    hotspots_7d = Column(Integer, nullable=False)
    temp_c = Column(Float, nullable=False)
    humidity_pct = Column(Float, nullable=False)
    rain_mm = Column(Float, nullable=False)
    risk_probability = Column(Float, nullable=False)
    risk_level = Column(String(32), nullable=False)
    alert_status = Column(String(32), nullable=False)
    top_factors_json = Column(Text, nullable=False)
    latency_ms = Column(Float, nullable=False)
    data_source = Column(String(80), nullable=False, default="Manual Simulator")
    created_at = Column(DateTime, default=datetime.utcnow, index=True)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(String(32), primary_key=True, index=True)
    region_id = Column(String(120), nullable=False)
    risk_probability = Column(Float, nullable=False)
    risk_level = Column(String(32), nullable=False)
    alert_status = Column(String(32), nullable=False)
    action_type = Column(String(40), nullable=False, index=True)
    action_label = Column(String(64), nullable=False)
    operator_name = Column(String(80), nullable=False)
    operator_role = Column(String(40), nullable=False)
    notes = Column(Text, nullable=False)
    timestamp_display = Column(String(40), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)


class PatrolLog(Base):
    __tablename__ = "patrol_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    patrol_id = Column(String(64), nullable=False)
    region_id = Column(String(120), nullable=False)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    duration_sec = Column(Integer, nullable=False, default=0)
    distance_km = Column(Float, nullable=False, default=0.0)
    condition = Column(String(80), nullable=False)
    notes = Column(Text, nullable=False)
    timestamp_local = Column(String(40), nullable=False)
    sync_mode = Column(String(40), nullable=False, default="Online")
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
