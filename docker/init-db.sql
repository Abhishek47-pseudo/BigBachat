-- ==============================================================================
-- BigBachat Energy Intelligence Platform - PostgreSQL Initialization Script
-- ==============================================================================

-- Enable UUID extension if needed
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Ensure table schemas for smart meter telemetry and alerts
CREATE TABLE IF NOT EXISTS meters (
    id VARCHAR(64) PRIMARY KEY,
    status VARCHAR(32) DEFAULT 'ONLINE',
    last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    zip_code VARCHAR(16) DEFAULT '281001',
    timezone VARCHAR(64) DEFAULT 'Asia/Kolkata'
);

CREATE TABLE IF NOT EXISTS instantaneous_readings (
    id SERIAL PRIMARY KEY,
    meter_id VARCHAR(64) REFERENCES meters(id) ON DELETE CASCADE,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    voltage FLOAT,
    current FLOAT,
    active_power FLOAT,
    reactive_power FLOAT,
    apparent_power FLOAT,
    power_factor FLOAT,
    frequency FLOAT
);

CREATE INDEX IF NOT EXISTS idx_inst_meter_time ON instantaneous_readings(meter_id, timestamp);

CREATE TABLE IF NOT EXISTS cumulative_readings (
    id SERIAL PRIMARY KEY,
    meter_id VARCHAR(64) REFERENCES meters(id) ON DELETE CASCADE,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    active_energy_import FLOAT,
    active_energy_export FLOAT,
    reactive_energy_import FLOAT,
    reactive_energy_export FLOAT,
    apparent_energy FLOAT,
    max_demand_active FLOAT,
    max_demand_active_time TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_cumul_meter_time ON cumulative_readings(meter_id, timestamp);

CREATE TABLE IF NOT EXISTS interval_data (
    id SERIAL PRIMARY KEY,
    meter_id VARCHAR(64) REFERENCES meters(id) ON DELETE CASCADE,
    start_time TIMESTAMP NOT NULL,
    end_time TIMESTAMP NOT NULL,
    active_energy_kwh FLOAT NOT NULL,
    reactive_energy_kvarh FLOAT,
    voltage_avg FLOAT,
    current_avg FLOAT
);

CREATE INDEX IF NOT EXISTS idx_interval_meter_time ON interval_data(meter_id, start_time);

CREATE TABLE IF NOT EXISTS alerts (
    id SERIAL PRIMARY KEY,
    meter_id VARCHAR(64) REFERENCES meters(id) ON DELETE CASCADE,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    severity VARCHAR(32) NOT NULL,
    code VARCHAR(64) NOT NULL,
    message TEXT NOT NULL,
    resolved BOOLEAN DEFAULT FALSE
);

CREATE INDEX IF NOT EXISTS idx_alerts_meter_time ON alerts(meter_id, timestamp);

-- Seed baseline smart meters if empty
INSERT INTO meters (id, status, last_updated, zip_code, timezone)
VALUES 
    ('MTR-982314-X', 'ONLINE', CURRENT_TIMESTAMP, '281001', 'Asia/Kolkata'),
    ('MTR-881230-A', 'ONLINE', CURRENT_TIMESTAMP, '281001', 'Asia/Kolkata'),
    ('MTR-772109-B', 'ONLINE', CURRENT_TIMESTAMP, '281002', 'Asia/Kolkata')
ON CONFLICT (id) DO NOTHING;
