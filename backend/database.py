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
)
from sqlalchemy.orm import declarative_base, sessionmaker, relationship

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./electricity_demand.db")

# Fallback to SQLite if DATABASE_URL contains postgresql but postgres isn't running
if DATABASE_URL.startswith("postgresql"):
    try:
        # Test connection briefly
        test_engine = create_engine(DATABASE_URL, connect_args={"connect_timeout": 2})
        with test_engine.connect():
            pass
        engine = test_engine
    except Exception:
        # Fallback to SQLite for reliable local operation
        sqlite_path = os.path.join(os.path.dirname(__file__), "electricity_demand.db")
        DATABASE_URL = f"sqlite:///{sqlite_path}"
        engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
else:
    engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})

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


# Create tables on startup
Base.metadata.create_all(bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
