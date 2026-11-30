CREATE TABLE IF NOT EXISTS regions (
    id VARCHAR(32) PRIMARY KEY,
    region_id VARCHAR(120) UNIQUE NOT NULL,
    short_name VARCHAR(80) NOT NULL,
    district VARCHAR(100) NOT NULL,
    center_lat DOUBLE PRECISION NOT NULL,
    center_lng DOUBLE PRECISION NOT NULL,
    polygon_json TEXT NOT NULL,
    peat INTEGER NOT NULL DEFAULT 1,
    default_days_without_rain INTEGER NOT NULL DEFAULT 10,
    default_hotspots_7d INTEGER NOT NULL DEFAULT 2,
    default_temp_c DOUBLE PRECISION NOT NULL DEFAULT 32.5,
    default_humidity_pct DOUBLE PRECISION NOT NULL DEFAULT 62.0,
    default_rain_mm DOUBLE PRECISION NOT NULL DEFAULT 1.5,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS realtime_observations (
    id SERIAL PRIMARY KEY,
    region_code VARCHAR(32) NOT NULL REFERENCES regions(id) ON DELETE CASCADE,
    region_id VARCHAR(120) NOT NULL,
    days_without_rain INTEGER NOT NULL,
    peat INTEGER NOT NULL,
    hotspots_7d INTEGER NOT NULL,
    temp_c DOUBLE PRECISION NOT NULL,
    humidity_pct DOUBLE PRECISION NOT NULL,
    rain_mm DOUBLE PRECISION NOT NULL,
    weather_source VARCHAR(80) NOT NULL,
    hotspot_source VARCHAR(80) NOT NULL,
    is_live BOOLEAN NOT NULL DEFAULT TRUE,
    fetched_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS prediction_logs (
    id SERIAL PRIMARY KEY,
    region_code VARCHAR(32) REFERENCES regions(id) ON DELETE SET NULL,
    region_id VARCHAR(120) NOT NULL,
    days_without_rain INTEGER NOT NULL,
    peat INTEGER NOT NULL,
    hotspots_7d INTEGER NOT NULL,
    temp_c DOUBLE PRECISION NOT NULL,
    humidity_pct DOUBLE PRECISION NOT NULL,
    rain_mm DOUBLE PRECISION NOT NULL,
    risk_probability DOUBLE PRECISION NOT NULL,
    risk_level VARCHAR(32) NOT NULL,
    alert_status VARCHAR(32) NOT NULL,
    top_factors_json TEXT NOT NULL,
    latency_ms DOUBLE PRECISION NOT NULL,
    data_source VARCHAR(80) NOT NULL DEFAULT 'Manual Simulator',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id VARCHAR(32) PRIMARY KEY,
    region_id VARCHAR(120) NOT NULL,
    risk_probability DOUBLE PRECISION NOT NULL,
    risk_level VARCHAR(32) NOT NULL,
    alert_status VARCHAR(32) NOT NULL,
    action_type VARCHAR(40) NOT NULL,
    action_label VARCHAR(64) NOT NULL,
    operator_name VARCHAR(80) NOT NULL,
    operator_role VARCHAR(40) NOT NULL,
    notes TEXT NOT NULL,
    timestamp_display VARCHAR(40) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS patrol_logs (
    id SERIAL PRIMARY KEY,
    patrol_id VARCHAR(64) NOT NULL,
    region_id VARCHAR(120) NOT NULL,
    latitude DOUBLE PRECISION NOT NULL,
    longitude DOUBLE PRECISION NOT NULL,
    duration_sec INTEGER NOT NULL DEFAULT 0,
    distance_km DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    condition VARCHAR(80) NOT NULL,
    notes TEXT NOT NULL,
    timestamp_local VARCHAR(40) NOT NULL,
    sync_mode VARCHAR(40) NOT NULL DEFAULT 'Online',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_obs_region_fetched ON realtime_observations(region_code, fetched_at DESC);
CREATE INDEX IF NOT EXISTS idx_pred_created ON prediction_logs(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_audit_action ON audit_logs(action_type, created_at DESC);
