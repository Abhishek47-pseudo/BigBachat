import os
from datetime import datetime
from dotenv import load_dotenv
from sqlalchemy import (
    create_engine,
    Column,
    String,
    Float,
    DateTime,
    Integer,
    ForeignKey,
    Index,
    event,
)
from sqlalchemy.orm import declarative_base, sessionmaker, relationship

load_dotenv()

# Primary database: Zero-configuration local SQLite
# (PostgreSQL enterprise migration is scheduled for future phase; see FEATURES_TO_ADD.md Module 8)
default_sqlite_path = os.path.join(os.path.dirname(__file__), "electricity_demand.db")
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{default_sqlite_path}")

# Normalize postgres:// URLs (common in Heroku / cloud providers) to postgresql://
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)

# Ensure relative SQLite path resolves to backend directory across all working directories
if DATABASE_URL.startswith("sqlite"):
    if DATABASE_URL in ("sqlite:///./electricity_demand.db", "sqlite:///electricity_demand.db"):
        DATABASE_URL = f"sqlite:///{default_sqlite_path}"
    engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False, "timeout": 15})

    @event.listens_for(engine, "connect")
    def _set_sqlite_pragmas(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        if os.getenv("DB_SQLITE_WAL", "true").strip().lower() in ("1", "true", "yes"):
            cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.execute("PRAGMA busy_timeout=5000")
        cursor.close()
else:
    # Enterprise PostgreSQL / cloud database engine with configurable connection pooling
    pool_size = int(os.getenv("DB_POOL_SIZE", "10"))
    max_overflow = int(os.getenv("DB_MAX_OVERFLOW", "20"))
    engine = create_engine(
        DATABASE_URL,
        pool_pre_ping=True,
        pool_size=pool_size,
        max_overflow=max_overflow,
    )

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class Meter(Base):
    __tablename__ = "meters"

    id = Column(String, primary_key=True, index=True)
    status = Column(String, default="ONLINE")
    last_updated = Column(DateTime, default=datetime.utcnow)
    zip_code = Column(String, default="281001")
    timezone = Column(String, default="Asia/Kolkata")

    instantaneous_readings = relationship("InstantaneousReading", back_populates="meter", cascade="all, delete-orphan")
    cumulative_readings = relationship("CumulativeReading", back_populates="meter", cascade="all, delete-orphan")
    interval_data = relationship("IntervalData", back_populates="meter", cascade="all, delete-orphan")
    alerts = relationship("Alert", back_populates="meter", cascade="all, delete-orphan")


class InstantaneousReading(Base):
    __tablename__ = "instantaneous_readings"

    id = Column(Integer, primary_key=True, autoincrement=True)
    meter_id = Column(String, ForeignKey("meters.id"), index=True)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)
    active_power_kw = Column(Float, nullable=False)
    reactive_power_kvar = Column(Float, nullable=False)
    voltage_v = Column(Float, nullable=False)
    current_a = Column(Float, nullable=False)
    frequency_hz = Column(Float, nullable=False)

    meter = relationship("Meter", back_populates="instantaneous_readings")


class CumulativeReading(Base):
    __tablename__ = "cumulative_readings"

    id = Column(Integer, primary_key=True, autoincrement=True)
    meter_id = Column(String, ForeignKey("meters.id"), index=True)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)
    total_active_energy_kwh = Column(Float, nullable=False)
    total_reactive_energy_kvarh = Column(Float, nullable=False)

    meter = relationship("Meter", back_populates="cumulative_readings")


class IntervalData(Base):
    __tablename__ = "interval_data"

    id = Column(Integer, primary_key=True, autoincrement=True)
    meter_id = Column(String, ForeignKey("meters.id"), index=True)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)
    consumption_kwh = Column(Float, nullable=False)
    peak_demand_kw = Column(Float, nullable=False)
    forecast_kwh = Column(Float, nullable=True)

    meter = relationship("Meter", back_populates="interval_data")


class Alert(Base):
    __tablename__ = "alerts"

    id = Column(Integer, primary_key=True, autoincrement=True)
    meter_id = Column(String, ForeignKey("meters.id"), index=True)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)
    type = Column(String, nullable=False)
    kwh = Column(Float, nullable=True)
    forecast = Column(Float, nullable=True)

    meter = relationship("Meter", back_populates="alerts")


# Create tables on startup and apply managed schema migrations
Base.metadata.create_all(bind=engine)
try:
    from db.migrations import run_migrations
    run_migrations(engine)
except Exception as _mig_err:
    print(f"[Database Migration Warning]: {_mig_err}")


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
