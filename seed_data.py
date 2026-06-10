"""
K-ARIS Test Backend — Database Seeding
Pre-populates all tables with realistic test data.
"""
import json
import time
from datetime import datetime, timedelta
from database import (
    Base, sync_engine, SyncSessionLocal,
    User, Vehicle, VehicleSpecs, AlertRecord, FaultRecord,
    TripRecord, BadgeRecord
)
from auth import hash_password
import config


def iso_now(offset_hours=0):
    dt = datetime.utcnow() + timedelta(hours=offset_hours)
    return dt.strftime("%Y-%m-%dT%H:%M:%S+00:00")


def epoch_ms(offset_hours=0):
    return int((time.time() + offset_hours * 3600) * 1000)


def seed_database():
    """Create tables and insert seed data."""
    Base.metadata.create_all(sync_engine)
    session = SyncSessionLocal()

    try:
        # Skip if already seeded
        if session.query(User).first():
            print("[OK] Database already seeded, skipping.")
            session.close()
            return

        # ── Users ─────────────────────────────────────────────────────
        user = User(
            id=1,
            username=config.DEFAULT_USERNAME,
            password_hash=hash_password(config.DEFAULT_PASSWORD),
            email="testuser@kineticgreen.com",
            first_name="Prathamesh",
            last_name="Pawar",
            role="owner",
            role_display="Vehicle Owner",
            phone="9876543210",
            vehicle_no="MH12AB1234",
            aadhar="1234-5678-9012",
            address="Pune, Maharashtra, India",
        )
        session.add(user)

        # ── Vehicles ──────────────────────────────────────────────────
        v1 = Vehicle(
            vin="KGARIS001TEST001", vcu_id="VCU_TEST_001",
            model_name="Aris 13+", make="Kinetic Green", model="Aris",
            variant="Standard", colour="Midnight Blue",
            vehicle_no="MH12AB1234", battery_type="Li-ion NMC",
            is_active=True, online=True,
            manufacturing_date="2025-06-15", warranty_expiry_date="2027-06-15",
            service_due_date="2026-07-01", service_due_distance=5000,
            service_status="OK", is_service_due=False, owner_id=1,
        )
        v2 = Vehicle(
            vin="KGARIS002TEST002", vcu_id="VCU_TEST_002",
            model_name="Aris 13+ Premium", make="Kinetic Green", model="Aris",
            variant="Premium", colour="Pearl White",
            vehicle_no="MH14CD5678", battery_type="Li-ion LFP",
            is_active=True, online=False,
            manufacturing_date="2025-08-20", warranty_expiry_date="2027-08-20",
            service_due_date="2026-08-15", service_due_distance=4500,
            service_status="OK", is_service_due=False, owner_id=1,
        )
        session.add_all([v1, v2])

        # ── Vehicle Specs ─────────────────────────────────────────────
        specs1 = VehicleSpecs(
            vin="KGARIS001TEST001", motor_power=3000, top_speed=65,
            range_km=120, battery_capacity=3456, seating_capacity=2,
            charging_time_0_to_80=3.5, charging_time_0_to_100=5.0,
            fast_charging_supported=False,
        )
        specs2 = VehicleSpecs(
            vin="KGARIS002TEST002", motor_power=4000, top_speed=75,
            range_km=150, battery_capacity=4200, seating_capacity=2,
            charging_time_0_to_80=2.5, charging_time_0_to_100=4.0,
            fast_charging_supported=True,
        )
        session.add_all([specs1, specs2])

        # ── Alerts ────────────────────────────────────────────────────
        alert_seeds = [
            ("over_speed", "CRITICAL", "RESOLVED", "Over Speeding Alert",
             "Vehicle speed exceeded 65 km/h.", -48),
            ("low_soc", "WARNING", "RESOLVED", "Low Battery Alert",
             "Battery level dropped below 15%.", -24),
            ("low_tyre_pressure", "WARNING", "ACTIVE", "Low Tyre Pressure",
             "Front tyre pressure is below 25 PSI.", -6),
            ("maintenance_due", "INFO", "ACTIVE", "Maintenance Due",
             "Scheduled maintenance is due. Please visit a service center.", -2),
            ("charging_complete", "INFO", "ACKNOWLEDGED", "Charging Complete",
             "Vehicle charging is complete. You can unplug now.", -12),
        ]
        for i, (atype, sev, stat, title, msg, hrs) in enumerate(alert_seeds, 1):
            ack = iso_now(hrs + 1) if stat == "ACKNOWLEDGED" else None
            session.add(AlertRecord(
                id=i, vin="KGARIS001TEST001", vcu_id="VCU_TEST_001",
                type=atype, alert_type=atype, severity=sev, status=stat,
                title=title, message=msg,
                created_at=iso_now(hrs), acknowledged_at=ack,
            ))

        # ── Faults ────────────────────────────────────────────────────
        fault_seeds = [
            ("HOCF", "Hall/Current Fault", "CRITICAL", "df1",
             "Hall sensor or overcurrent detected", "ACTIVE", -10),
            ("CCF", "CAN Communication Fault", "WARNING", "df2",
             "CAN bus communication interrupted", "RESOLVED", -72),
            ("OTF", "Over Temperature Fault", "CRITICAL", "extended",
             "Controller temperature exceeded safe limits", "RESOLVED", -48),
        ]
        for i, (code, title, sev, cat, desc, stat, hrs) in enumerate(fault_seeds, 1):
            resolved = iso_now(hrs + 2) if stat == "RESOLVED" else None
            session.add(FaultRecord(
                id=i, vin="KGARIS001TEST001", time=iso_now(hrs),
                code=code, field=code, title=title, severity=sev,
                category=cat, description=desc, status=stat,
                created_at=iso_now(hrs), resolved_at=resolved,
                active_faults_list=json.dumps([code] if stat == "ACTIVE" else []),
            ))

        # ── Trips ─────────────────────────────────────────────────────
        # Pune area coordinates for realistic routes
        base_lat, base_lng = 18.5204, 73.8567
        trip_seeds = [
            (1, -168, 1800, 12.5, 95, 83, 415, 58, 32.5, 82, 1.8, 33.2, 0.52, 45, 1, 0, 120, 1.5, 22),
            (2, -144, 2700, 18.3, 90, 72, 622, 62, 34.0, 78, 2.6, 34.0, 0.77, 52, 2, 1, 180, 2.2, 33),
            (3, -120, 1200, 8.1, 88, 80, 277, 45, 24.3, 85, 1.2, 34.2, 0.36, 38, 0, 0, 85, 1.0, 15),
            (4, -96, 3600, 25.7, 92, 67, 864, 65, 42.8, 72, 3.7, 33.6, 1.03, 58, 3, 2, 250, 3.1, 47),
            (5, -72, 900, 5.2, 78, 73, 173, 38, 20.8, 88, 0.7, 33.3, 0.24, 32, 0, 0, 55, 0.7, 10),
            (6, -48, 2100, 15.8, 85, 70, 518, 55, 37.2, 76, 2.3, 32.8, 0.65, 48, 1, 1, 155, 1.9, 28),
            (7, -24, 4200, 32.1, 95, 60, 1210, 63, 45.0, 68, 4.6, 37.7, 1.28, 62, 4, 3, 350, 4.3, 65),
            (8, -6, 1500, 10.0, 80, 70, 346, 50, 28.5, 80, 1.4, 34.6, 0.44, 42, 0, 1, 100, 1.2, 18),
        ]
        for (tid, hrs, dur, dist, ssoc, esoc, energy, maxs, avgs, eco, co2, eff,
             fuel, money, harsh, rapid, regen, extra_km, money_inr) in trip_seeds:
            route = []
            for j in range(10):
                route.append({
                    "lat": round(base_lat + j * 0.002 + tid * 0.001, 6),
                    "lng": round(base_lng + j * 0.003 - tid * 0.0005, 6),
                    "ts": int(time.time()) + hrs * 3600 + j * (dur // 10),
                })
            session.add(TripRecord(
                id=tid, vin="KGARIS001TEST001", vcu_id="VCU_TEST_001",
                user_id=1, start_time=iso_now(hrs), end_time=iso_now(hrs + dur / 3600),
                duration_seconds=dur, distance_km=dist,
                start_soc=ssoc, end_soc=esoc, energy_consumed_wh=energy,
                max_speed_kmh=maxs, avg_speed_kmh=avgs, eco_score=eco,
                co2_saved_kg=co2, efficiency_wh_km=eff,
                fuel_saved_litres=fuel, money_saved_rupees=money,
                harsh_braking_count=harsh, rapid_acceleration_count=rapid,
                regen_wh_total=regen, extra_km_from_regen=extra_km, money_saved_inr=money_inr,
                start_lat=route[0]["lat"], start_lng=route[0]["lng"],
                end_lat=route[-1]["lat"], end_lng=route[-1]["lng"],
                route_json=json.dumps(route),
            ))

        # ── Badges ────────────────────────────────────────────────────
        badge_seeds = [
            ("first_km", "First Steps", "Complete your first kilometer", "DISTANCE", 1, True, 1, 1, 1, 0),
            ("century_100", "Century Rider", "Ride 100 kilometers total", "DISTANCE", 2, True, 100, 100, 100, 1),
            ("marathon_500", "Marathon Master", "Ride 500 kilometers total", "DISTANCE", 3, False, 250, 500, 250, 2),
            ("explorer_1000", "Road Explorer", "Ride 1,000 kilometers total", "DISTANCE", 4, False, 250, 1000, 250, 3),
            ("first_ride", "Kickstart", "Complete your first ride", "RIDES", 5, True, 1, 1, 1, 4),
            ("regular_10", "Regular Rider", "Complete 10 rides", "RIDES", 6, True, 10, 10, 10, 5),
            ("dedicated_50", "Dedicated Rider", "Complete 50 rides", "RIDES", 7, False, 22, 50, 22, 6),
            ("veteran_100", "Veteran", "Complete 100 rides", "RIDES", 8, False, 22, 100, 22, 7),
            ("eco_warrior", "Eco Warrior", "Save 10 kg of CO2 emissions", "ECO", 9, True, 10, 10, 18, 8),
            ("planet_saver", "Planet Saver", "Save 100 kg of CO2 emissions", "ECO", 10, False, 18, 100, 18, 9),
            ("efficiency_master", "Efficiency Master", "Complete 10 rides with 90%+ efficiency", "ECO", 11, False, 3, 10, 3, 10),
            ("streak_3", "Hat Trick", "Ride 3 days in a row", "STREAK", 12, True, 3, 3, 5, 11),
            ("streak_7", "Week Warrior", "Ride 7 days in a row", "STREAK", 13, True, 7, 7, 7, 12),
            ("streak_30", "Monthly Legend", "Ride 30 days in a row", "STREAK", 14, False, 12, 30, 12, 13),
            ("night_rider", "Night Rider", "Complete a ride after 10 PM", "TIME", 15, True, 1, 1, 1, 14),
            ("early_bird", "Early Bird", "Complete a ride before 6 AM", "TIME", 16, False, 0, 1, 0, 15),
            ("weekend_warrior", "Weekend Warrior", "Ride on 10 weekends", "TIME", 17, False, 4, 10, 4, 16),
        ]
        for (bid, name, desc, cat, icon, unlocked, prog, target, curr, order) in badge_seeds:
            session.add(BadgeRecord(
                id=bid, name=name, description=desc, category_name=cat,
                icon_res_id=icon, is_unlocked=unlocked,
                unlocked_at=epoch_ms(-24) if unlocked else None,
                progress=prog, target_value=target, current_value=curr,
                badge_order=order,
            ))

        session.commit()
        print("[OK] Database seeded successfully!")
        print(f"   User: {config.DEFAULT_USERNAME} / {config.DEFAULT_PASSWORD}")
        print(f"   Vehicle 1: KGARIS001TEST001 (VCU_TEST_001)")
        print(f"   Vehicle 2: KGARIS002TEST002 (VCU_TEST_002)")
        print(f"   Trips: 8 | Alerts: 5 | Faults: 3 | Badges: 17")
    except Exception as e:
        session.rollback()
        print(f"[ERROR] Seeding error: {e}")
        raise
    finally:
        session.close()


if __name__ == "__main__":
    seed_database()
