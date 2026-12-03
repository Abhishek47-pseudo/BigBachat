import os
import uuid
from datetime import datetime
from dotenv import load_dotenv
from sqlalchemy import (
    create_engine,
    Column,
    String,
    Float,
    DateTime,
    Integer,
    Boolean,
    Text,
    ForeignKey,
    Index,
    UniqueConstraint,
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
    household_id = Column(String, ForeignKey("households.id", ondelete="SET NULL"), nullable=True, index=True)
    is_demo = Column(Boolean, default=False, nullable=False)

    household = relationship("Household", back_populates="meters")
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


def _new_uuid() -> str:
    return str(uuid.uuid4())


class User(Base):
    __tablename__ = "users"

    id = Column(String, primary_key=True, default=_new_uuid, index=True)
    full_name = Column(String, nullable=False)
    email = Column(String, unique=True, index=True, nullable=False)
    password_hash = Column(String, nullable=False)
    email_verified = Column(Boolean, default=False, nullable=False)
    profile_picture = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    account_status = Column(String, default="active", nullable=False)  # active, deactivated, deleted

    memberships = relationship("HouseholdMembership", back_populates="user", cascade="all, delete-orphan")
    preferences = relationship("UserPreferences", back_populates="user", uselist=False, cascade="all, delete-orphan")
    sessions = relationship("UserSession", back_populates="user", cascade="all, delete-orphan")
    verification_tokens = relationship("VerificationToken", back_populates="user", cascade="all, delete-orphan")
    gamification = relationship("UserGamification", back_populates="user", uselist=False, cascade="all, delete-orphan")
    gamification_events = relationship("GamificationEvent", back_populates="user", cascade="all, delete-orphan")
    achievements = relationship("UserAchievement", back_populates="user", cascade="all, delete-orphan")


class Household(Base):
    __tablename__ = "households"

    id = Column(String, primary_key=True, default=_new_uuid, index=True)
    name = Column(String, nullable=False)
    address = Column(String, nullable=True)
    city = Column(String, nullable=True)
    state = Column(String, nullable=True)
    postal_code = Column(String, nullable=True)
    timezone = Column(String, default="Asia/Kolkata", nullable=False)
    onboarding_step = Column(Integer, default=1, nullable=False)
    onboarding_completed = Column(Boolean, default=False, nullable=False)
    manual_mode = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    memberships = relationship("HouseholdMembership", back_populates="household", cascade="all, delete-orphan")
    connections = relationship("ElectricityConnection", back_populates="household", cascade="all, delete-orphan")
    meters = relationship("Meter", back_populates="household")
    recommendation_logs = relationship("RecommendationLog", back_populates="household", cascade="all, delete-orphan")


class HouseholdMembership(Base):
    __tablename__ = "household_memberships"
    __table_args__ = (
        UniqueConstraint("household_id", "user_id", name="uq_household_user"),
    )

    id = Column(String, primary_key=True, default=_new_uuid)
    household_id = Column(String, ForeignKey("households.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    role = Column(String, default="member", nullable=False)  # owner, admin, member, viewer
    joined_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    status = Column(String, default="active", nullable=False)  # active, invited, suspended

    household = relationship("Household", back_populates="memberships")
    user = relationship("User", back_populates="memberships")


class ElectricityConnection(Base):
    __tablename__ = "electricity_connections"

    id = Column(String, primary_key=True, default=_new_uuid, index=True)
    household_id = Column(String, ForeignKey("households.id", ondelete="CASCADE"), nullable=False, index=True)
    meter_id = Column(String, ForeignKey("meters.id", ondelete="SET NULL"), nullable=True, index=True)
    meter_number_encrypted = Column(String, nullable=True)
    meter_number_last4 = Column(String, nullable=True)
    consumer_account_number_encrypted = Column(String, nullable=True)
    consumer_account_last4 = Column(String, nullable=True)
    discom = Column(String, nullable=True)
    consumer_category = Column(String, default="Domestic LT-I Residential", nullable=False)
    connection_address = Column(String, nullable=True)
    sanctioned_load = Column(Float, nullable=True)
    billing_cycle = Column(String, default="monthly", nullable=False)
    tariff_info_json = Column(Text, nullable=True)
    verification_status = Column(String, default="pending", nullable=False)  # pending, verified, rejected, requires_manual_review
    verification_notes = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    household = relationship("Household", back_populates="connections")


class UserPreferences(Base):
    __tablename__ = "user_preferences"

    id = Column(String, primary_key=True, default=_new_uuid)
    user_id = Column(String, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False, index=True)
    preferred_theme = Column(String, default="dark", nullable=False)
    notification_preferences = Column(
        Text,
        default='{"anomalies": true, "billing": true, "gamification": true, "weekly_report": true}',
        nullable=False,
    )
    monthly_energy_budget = Column(Float, default=250.0, nullable=False)
    energy_goals = Column(
        Text,
        default='{"target_reduction_pct": 10, "solar_interest": false}',
        nullable=False,
    )
    language_preference = Column(String, default="en", nullable=False)

    user = relationship("User", back_populates="preferences")


class UserSession(Base):
    __tablename__ = "user_sessions"

    id = Column(String, primary_key=True, default=_new_uuid, index=True)
    user_id = Column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    refresh_token_hash = Column(String, unique=True, index=True, nullable=False)
    device_information = Column(String, nullable=True)
    expires_at = Column(DateTime, nullable=False)
    revoked_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    user = relationship("User", back_populates="sessions")


class VerificationToken(Base):
    __tablename__ = "verification_tokens"

    id = Column(String, primary_key=True, default=_new_uuid)
    user_id = Column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    token_hash = Column(String, unique=True, index=True, nullable=False)
    token_type = Column(String, nullable=False)  # email_verify, password_reset
    expires_at = Column(DateTime, nullable=False)
    used_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    user = relationship("User", back_populates="verification_tokens")


class UserGamification(Base):
    __tablename__ = "user_gamification"

    id = Column(String, primary_key=True, default=_new_uuid)
    user_id = Column(String, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False, index=True)
    xp = Column(Integer, default=0, nullable=False)
    level = Column(String, default="Energy Explorer", nullable=False)
    current_streak = Column(Integer, default=0, nullable=False)
    longest_streak = Column(Integer, default=0, nullable=False)
    last_check_in_date = Column(String, nullable=True)
    streak_history_json = Column(Text, default="[]", nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    user = relationship("User", back_populates="gamification")


class GamificationEvent(Base):
    __tablename__ = "gamification_events"

    id = Column(String, primary_key=True, default=_new_uuid)
    user_id = Column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    household_id = Column(String, nullable=True)
    event_type = Column(String, nullable=False)
    idempotency_key = Column(String, unique=True, index=True, nullable=False)
    xp_awarded = Column(Integer, nullable=False)
    metadata_json = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    user = relationship("User", back_populates="gamification_events")


class UserAchievement(Base):
    __tablename__ = "user_achievements"
    __table_args__ = (
        UniqueConstraint("user_id", "achievement_id", name="uq_user_achievement"),
    )

    id = Column(String, primary_key=True, default=_new_uuid)
    user_id = Column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    achievement_id = Column(String, nullable=False)
    unlocked_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    user = relationship("User", back_populates="achievements")


class RecommendationLog(Base):
    __tablename__ = "recommendation_logs"

    id = Column(String, primary_key=True, default=_new_uuid, index=True)
    household_id = Column(String, ForeignKey("households.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(String, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    recommendation_id = Column(String, nullable=False)
    title = Column(String, nullable=False)
    status = Column(String, default="issued", nullable=False)  # issued, accepted, dismissed, completed
    estimated_savings_inr = Column(Float, default=0.0, nullable=False)
    estimated_savings_kwh = Column(Float, default=0.0, nullable=False)
    observed_savings_inr = Column(Float, nullable=True)
    observed_savings_kwh = Column(Float, nullable=True)
    evaluated_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    household = relationship("Household", back_populates="recommendation_logs")


class ApplianceDeviceState(Base):
    __tablename__ = "appliance_device_states"
    __table_args__ = (
        UniqueConstraint("household_id", "appliance_id", name="uq_household_appliance"),
    )

    id = Column(String, primary_key=True, default=_new_uuid)
    household_id = Column(String, default="HH-001", nullable=False, index=True)
    meter_id = Column(String, default="MTR-001", nullable=False, index=True)
    appliance_id = Column(String, nullable=False, index=True)
    name = Column(String, nullable=False)
    category = Column(String, default="general", nullable=False)
    icon = Column(String, default="flash-outline", nullable=False)
    rated_kw = Column(Float, default=1.0, nullable=False)
    quantity = Column(Integer, default=1, nullable=False)
    active_count = Column(Integer, default=0, nullable=False)
    is_blocked = Column(Boolean, default=False, nullable=False)
    default_state = Column(String, default="OFF", nullable=False)  # ON | OFF
    current_state = Column(String, default="OFF", nullable=False)  # ON | OFF | UNCERTAIN
    power_kw = Column(Float, default=0.0, nullable=False)
    data_source = Column(String, default="inferred", nullable=False)  # observed | inferred | simulated
    confidence = Column(Float, default=0.75, nullable=False)
    has_smart_plug = Column(Boolean, default=False, nullable=False)
    last_transition_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)


class ApplianceTelemetrySample(Base):
    __tablename__ = "appliance_telemetry_samples"

    id = Column(Integer, primary_key=True, autoincrement=True)
    household_id = Column(String, default="HH-001", nullable=False, index=True)
    meter_id = Column(String, default="MTR-001", nullable=False, index=True)
    timestamp = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
    aggregate_kw = Column(Float, nullable=False)
    baseline_kw = Column(Float, default=0.8, nullable=False)
    source_mode = Column(String, default="normal", nullable=False)  # normal | developer | smart_plug
    appliance_snapshot_json = Column(Text, default="{}", nullable=False)


class QuestClaim(Base):
    __tablename__ = "quest_claims"

    id = Column(String, primary_key=True, default=_new_uuid, index=True)
    household_id = Column(String, default="HH-001", nullable=False, index=True)
    user_id = Column(String, nullable=True, index=True)
    meter_id = Column(String, default="MTR-001", nullable=False, index=True)
    quest_id = Column(String, nullable=False, index=True)
    action_id = Column(String, nullable=False)
    appliance_id = Column(String, nullable=True, index=True)
    rule_type = Column(String, nullable=False)  # ac_shutdown | geyser_shutdown | consumption_reduction | off_peak_usage
    status = Column(String, default="PENDING", nullable=False, index=True)  # PENDING | VERIFIED | REJECTED | INCONCLUSIVE
    submitted_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
    evaluation_window_start = Column(DateTime, nullable=False)
    evaluation_window_end = Column(DateTime, nullable=False)
    evaluated_at = Column(DateTime, nullable=True)
    required_duration_minutes = Column(Integer, default=30, nullable=False)
    baseline_kwh = Column(Float, nullable=True)
    observed_kwh = Column(Float, nullable=True)
    confidence_score = Column(Float, default=0.0, nullable=False)
    reward_points = Column(Integer, default=0, nullable=False)
    reward_co2_kg = Column(Float, default=0.0, nullable=False)
    reward_awarded = Column(Boolean, default=False, nullable=False)
    idempotency_key = Column(String, unique=True, index=True, nullable=False)
    custom_note = Column(Text, nullable=True)
    evidence_json = Column(Text, default="{}", nullable=False)
    failure_reason = Column(Text, nullable=True)


class QuestValidationAuditLog(Base):
    __tablename__ = "quest_validation_audit_logs"

    id = Column(String, primary_key=True, default=_new_uuid, index=True)
    claim_id = Column(String, ForeignKey("quest_claims.id", ondelete="CASCADE"), nullable=False, index=True)
    household_id = Column(String, nullable=False, index=True)
    event_type = Column(String, nullable=False)  # CLAIM_SUBMITTED | EVIDENCE_COLLECTED | VALIDATION_DECISION | REWARD_ALLOCATED | DUPLICATE_BLOCKED
    outcome = Column(String, nullable=False)  # PENDING | VERIFIED | REJECTED | INCONCLUSIVE
    details_json = Column(Text, default="{}", nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)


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
