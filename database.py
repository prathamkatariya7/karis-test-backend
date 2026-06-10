"""
K-ARIS Test Backend — Database Models (SQLAlchemy)
All tables needed to serve every REST endpoint the Android app calls.
"""
from sqlalchemy import (
    Column, Integer, String, Float, Boolean, Text, DateTime, ForeignKey,
    create_engine
)
from sqlalchemy.orm import declarative_base, sessionmaker, relationship
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from datetime import datetime
import config

Base = declarative_base()

# ─── Async engine + session ───────────────────────────────────────────
async_engine = create_async_engine(config.DATABASE_URL, echo=False)
AsyncSessionLocal = sessionmaker(async_engine, class_=AsyncSession, expire_on_commit=False)

# Sync engine for seeding
sync_engine = create_engine(config.DATABASE_URL_SYNC, echo=False)
SyncSessionLocal = sessionmaker(sync_engine, expire_on_commit=False)


async def get_db():
    """FastAPI dependency for async DB sessions."""
    async with AsyncSessionLocal() as session:
        yield session


async def init_db():
    """Create all tables."""
    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


# ═════════════════════════════════════════════════════════════════════════
# MODELS
# ═════════════════════════════════════════════════════════════════════════

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String(100), unique=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    email = Column(String(200), default="")
    first_name = Column(String(100), default="")
    last_name = Column(String(100), default="")
    role = Column(String(50), default="owner")
    role_display = Column(String(100), default="Vehicle Owner")
    phone = Column(String(20), default="")
    vehicle_no = Column(String(50), default="")
    aadhar = Column(String(20), nullable=True)
    address = Column(Text, nullable=True)


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"
    id = Column(Integer, primary_key=True, autoincrement=True)
    token = Column(String(500), unique=True, nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    revoked = Column(Boolean, default=False)


class Vehicle(Base):
    __tablename__ = "vehicles"
    vin = Column(String(50), primary_key=True)
    vcu_id = Column(String(50), unique=True, nullable=False)
    model_name = Column(String(100), default="")
    make = Column(String(100), default="Kinetic Green")
    model = Column(String(100), default="Aris")
    variant = Column(String(100), default="")
    colour = Column(String(50), default="")
    vehicle_no = Column(String(50), default="")
    battery_type = Column(String(50), default="Li-ion")
    is_active = Column(Boolean, default=True)
    online = Column(Boolean, default=True)
    manufacturing_date = Column(String(20), nullable=True)
    warranty_expiry_date = Column(String(20), nullable=True)
    service_due_date = Column(String(20), nullable=True)
    service_due_distance = Column(Integer, default=5000)
    service_status = Column(String(50), default="OK")
    is_service_due = Column(Boolean, default=False)
    # Owner linkage
    owner_id = Column(Integer, ForeignKey("users.id"), nullable=True)


class VehicleSpecs(Base):
    __tablename__ = "vehicle_specs"
    vin = Column(String(50), ForeignKey("vehicles.vin"), primary_key=True)
    motor_power = Column(Integer, default=3000)
    top_speed = Column(Integer, default=65)
    range_km = Column(Integer, default=120)
    battery_capacity = Column(Integer, default=3456)
    seating_capacity = Column(Integer, default=2)
    charging_time_0_to_80 = Column(Float, default=3.5)
    charging_time_0_to_100 = Column(Float, default=5.0)
    fast_charging_supported = Column(Boolean, default=False)


class AlertRecord(Base):
    __tablename__ = "alerts"
    id = Column(Integer, primary_key=True, autoincrement=True)
    vin = Column(String(50), ForeignKey("vehicles.vin"), nullable=False)
    vcu_id = Column(String(50), default="")
    type = Column(String(50), default="")        # e.g. "over_speed"
    alert_type = Column(String(50), default="")   # same as type usually
    severity = Column(String(20), default="WARNING")
    status = Column(String(20), default="ACTIVE")  # ACTIVE, ACKNOWLEDGED, RESOLVED
    title = Column(String(200), default="")
    message = Column(Text, default="")
    created_at = Column(String(50), default="")
    acknowledged_at = Column(String(50), nullable=True)
    data_json = Column(Text, nullable=True)


class FaultRecord(Base):
    __tablename__ = "faults"
    id = Column(Integer, primary_key=True, autoincrement=True)
    vin = Column(String(50), ForeignKey("vehicles.vin"), nullable=False)
    time = Column(String(50), default="")
    code = Column(String(20), default="")          # e.g. "HOCF"
    field = Column(String(50), default="")
    title = Column(String(200), default="")
    severity = Column(String(20), default="WARNING")
    category = Column(String(50), default="")      # df1, df2, extended, generic
    description = Column(Text, default="")
    status = Column(String(20), default="ACTIVE")
    created_at = Column(String(50), default="")
    resolved_at = Column(String(50), nullable=True)
    fault_codes_json = Column(Text, nullable=True)
    active_faults_list = Column(Text, nullable=True)  # JSON array as string
    details_json = Column(Text, nullable=True)
    data_json = Column(Text, nullable=True)


class TripRecord(Base):
    __tablename__ = "trips"
    id = Column(Integer, primary_key=True, autoincrement=True)
    vin = Column(String(50), ForeignKey("vehicles.vin"), nullable=False)
    vcu_id = Column(String(50), default="")
    user_id = Column(Integer, default=1)
    start_time = Column(String(50), default="")
    end_time = Column(String(50), nullable=True)
    duration_seconds = Column(Integer, default=0)
    distance_km = Column(Float, default=0.0)
    start_soc = Column(Float, default=100.0)
    end_soc = Column(Float, default=80.0)
    energy_consumed_wh = Column(Float, default=0.0)
    max_speed_kmh = Column(Integer, default=0)
    avg_speed_kmh = Column(Float, default=0.0)
    eco_score = Column(Integer, default=75)
    co2_saved_kg = Column(Float, default=0.0)
    efficiency_wh_km = Column(Float, default=0.0)
    fuel_saved_litres = Column(Float, default=0.0)
    money_saved_rupees = Column(Float, default=0.0)
    harsh_braking_count = Column(Integer, default=0)
    rapid_acceleration_count = Column(Integer, default=0)
    regen_wh_total = Column(Float, default=0.0)
    extra_km_from_regen = Column(Float, default=0.0)
    money_saved_inr = Column(Float, default=0.0)
    # Locations stored as floats
    start_lat = Column(Float, nullable=True)
    start_lng = Column(Float, nullable=True)
    end_lat = Column(Float, nullable=True)
    end_lng = Column(Float, nullable=True)
    route_json = Column(Text, nullable=True)  # JSON array of {lat, lng, ts}


class BadgeRecord(Base):
    __tablename__ = "badges"
    id = Column(String(50), primary_key=True)
    name = Column(String(100), default="")
    description = Column(Text, default="")
    category_name = Column(String(50), default="SPECIAL")
    icon_res_id = Column(Integer, default=1)
    is_unlocked = Column(Boolean, default=False)
    unlocked_at = Column(Integer, nullable=True)  # epoch millis or null
    progress = Column(Float, default=0.0)
    target_value = Column(Float, default=1.0)
    current_value = Column(Float, default=0.0)
    badge_order = Column(Integer, default=0)


class ControlCommand(Base):
    __tablename__ = "control_commands"
    id = Column(Integer, primary_key=True, autoincrement=True)
    vin = Column(String(50), ForeignKey("vehicles.vin"), nullable=False)
    vcu_id = Column(String(50), default="")
    command = Column(String(50), default="")
    value = Column(Boolean, nullable=True)
    status = Column(String(20), default="SENT")  # SENT, DELIVERED, EXECUTED, FAILED
    user = Column(String(100), default="testuser")
    created_at = Column(String(50), default="")
    response_received_at = Column(String(50), nullable=True)
    payload_json = Column(Text, nullable=True)
    response_json = Column(Text, nullable=True)
    error_message = Column(String(500), nullable=True)
