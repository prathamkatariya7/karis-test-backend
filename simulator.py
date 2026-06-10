"""
K-ARIS Test Backend — Vehicle Simulator Engine
Generates realistic, continuously-varying telemetry data.
Supports modes: parked, riding, charging, fault.
"""
import asyncio
import math
import random
import time
import json
from datetime import datetime, timezone
from typing import Dict, List, Any
import config

# Singleton
_simulator_instance = None


def get_simulator() -> "VehicleSimulator":
    global _simulator_instance
    if _simulator_instance is None:
        _simulator_instance = VehicleSimulator()
    return _simulator_instance


class VehicleSimulator:
    """Generates all telemetry fields the K-ARIS app reads from VehicleState."""

    def __init__(self):
        self.mode = "parked"  # parked, riding, charging, fault
        self._tick = 0
        self._start_time = time.time()

        # Connected WebSocket clients
        self._ws_clients: List[Any] = []

        # ── Simulated state ───────────────────────────────────────
        self.state: Dict[str, Any] = {
            # MD - Main Drive
            "VS": 0, "RPM": 0, "OD": 15234.0, "CT": 32, "MT": 30,
            "VM": 4, "D": 3, "TCP": 0, "MTN": 0, "BA": 0,
            "CBV": 48.5, "RCA": 0.0, "BCAE": 0.0, "TV": 0.0,
            "TT": 0, "RE": 0.0, "RL": 2, "ME": 0.0, "EC": 0.0, "IC": 0.0,
            "RS": 0, "SSA": 1, "HHA": 0, "RMA": 0, "CRC": 0,
            "CFL": 0, "TE": 0, "UVF": 0, "MSF": 0, "PM": 0, "CTF": 0, "HEM": 0,
            # BMS
            "SOC": 78.5, "AE": 2712.0, "PV": 51.2, "PC": 0.0, "BP": 0.0,
            "BH": 98, "BT": 28.5, "DTE": 94,
            "EOV": 0, "EUV": 0, "EOT": 0, "EUT": 0, "EPNC": 0,
            "ESL10": 0, "ESC5": 0, "TRE": 0,
            # SYS
            "VST": "OK", "GO": "NORMAL", "BAD": "NORMAL", "DTC": 0,
            "HL": 0, "HZ": 0, "LK": 1, "SL": 1, "PW": 0, "HN": 0,
            "IM": 0, "CC": 0, "IA": 0, "CIM": 0,
            # MF - Motor Faults (all 35 flags)
            "PRE": 0, "DPUV": 0, "MTD": 0, "MPSTB": 0, "TSF": 0,
            "MPSG": 0, "UPA": 0, "VPA": 0, "WPA": 0, "UPD": 0,
            "VPD": 0, "WPD": 0, "ED": 0, "GDR": 0, "AIE": 0,
            "DP": 0, "DO": 0, "MPT": 0, "CDA": 0, "BSWCL": 0,
            "PSDL": 0, "DEHS": 0, "FCG": 0, "HOCF": 0, "OCSC": 0,
            "HWOV": 0, "OTF": 0, "MOT": 0, "MOS": 0, "MOPL": 0,
            "MO": 0, "SWOV": 0, "SWOC": 0, "DCBUV": 0, "CCF": 0,
            "EOOF": 0, "VINM": 0,
            # Location
            "lat": 18.5204, "lng": 73.8567, "alt": 560.0, "spd": 0,
            "sat": 14, "loc_ts": int(time.time()),
            # Tyre
            "front_tyre": 30, "rear_tyre": 32, "tyre_ts": int(time.time()),
            # Device Status
            "dev_status": "online", "fw_ver": "4.2.0",
            "uptime": 0, "rssi": -45, "heap": 180000,
            "pkts_ok": 0, "pkts_fail": 0, "pub_ok": 0, "pub_fail": 0,
            "reconnects": 0,
        }

        # Route points for riding simulation (Pune area)
        self._route = [
            (18.5204, 73.8567), (18.5224, 73.8590), (18.5250, 73.8620),
            (18.5280, 73.8645), (18.5310, 73.8670), (18.5340, 73.8700),
            (18.5365, 73.8735), (18.5390, 73.8760), (18.5415, 73.8790),
            (18.5440, 73.8810), (18.5460, 73.8840), (18.5480, 73.8870),
            (18.5500, 73.8900), (18.5520, 73.8920), (18.5540, 73.8950),
        ]
        self._route_idx = 0
        self._route_forward = True

    @property
    def connected_clients_count(self) -> int:
        return len(self._ws_clients)

    def register_client(self, ws):
        self._ws_clients.append(ws)

    def remove_client(self, ws):
        if ws in self._ws_clients:
            self._ws_clients.remove(ws)

    # ── Mode control ──────────────────────────────────────────────────

    def set_mode(self, mode: str):
        valid = {"parked", "riding", "charging", "fault"}
        if mode in valid:
            self.mode = mode
            if mode == "riding":
                self.state["RS"] = 1
                self.state["SSA"] = 0
                self.state["PW"] = 1
                self.state["VM"] = 1
                self.state["D"] = 1
            elif mode == "parked":
                self.state["RS"] = 0
                self.state["VS"] = 0
                self.state["RPM"] = 0
                self.state["SSA"] = 1
                self.state["VM"] = 4
                self.state["D"] = 3
                self.state["TCP"] = 0
            elif mode == "charging":
                self.state["VS"] = 0
                self.state["RPM"] = 0
                self.state["CC"] = 1
                self.state["PW"] = 0
                self.state["RS"] = 0
            elif mode == "fault":
                pass  # Faults are injected separately

    # ── Control commands ──────────────────────────────────────────────

    def apply_control_command(self, cmd: str, value: bool):
        cmd_map = {
            "power": "PW", "headlights": "HL", "hazard": "HZ",
            "lock": "LK", "seat_lock": "SL", "horn": "HN",
            "immobilize": "IM",
        }
        if cmd in cmd_map:
            self.state[cmd_map[cmd]] = 1 if value else 0
        elif cmd.startswith("set_mode_"):
            mode_name = cmd.replace("set_mode_", "").upper()
            mode_map = {"DRIVE": 1, "SPORTS": 2, "BOOST": 3, "PARK": 4}
            if mode_name in mode_map:
                self.state["VM"] = mode_map[mode_name]

    # ── Admin dashboard updates ───────────────────────────────────────

    def apply_admin_update(self, updates: dict):
        if "mode" in updates:
            self.set_mode(updates["mode"])
        if "speed" in updates:
            self.state["VS"] = updates["speed"]
        if "soc" in updates:
            self.state["SOC"] = updates["soc"]
        if "dte" in updates:
            self.state["DTE"] = updates["dte"]
        if "drive_mode" in updates:
            self.state["VM"] = updates["drive_mode"]
        if "latitude" in updates:
            self.state["lat"] = updates["latitude"]
        if "longitude" in updates:
            self.state["lng"] = updates["longitude"]
        # Control toggles
        toggle_map = {
            "power": "PW", "headlights": "HL", "hazard": "HZ",
            "lock": "LK", "seat_lock": "SL", "horn": "HN",
            "immobilizer": "IM", "charging_connected": "CC",
        }
        for key, field in toggle_map.items():
            if key in updates:
                self.state[field] = 1 if updates[key] else 0
        # Tyre
        if "front_tyre" in updates:
            self.state["front_tyre"] = updates["front_tyre"]
        if "rear_tyre" in updates:
            self.state["rear_tyre"] = updates["rear_tyre"]
        # Temps
        if "motor_temp" in updates:
            self.state["MT"] = updates["motor_temp"]
        if "controller_temp" in updates:
            self.state["CT"] = updates["controller_temp"]
        if "battery_temp" in updates:
            self.state["BT"] = updates["battery_temp"]

    # ── Tick: advance simulation by one step ──────────────────────────

    def tick(self):
        self._tick += 1
        s = self.state
        now_ts = int(time.time())

        # Uptime
        s["uptime"] = int(time.time() - self._start_time)
        s["pkts_ok"] = self._tick
        s["pub_ok"] = self._tick

        if self.mode == "riding":
            self._tick_riding(s, now_ts)
        elif self.mode == "charging":
            self._tick_charging(s)
        elif self.mode == "parked":
            self._tick_parked(s)
        # fault mode: state is manually set via admin

        # Update timestamps
        s["loc_ts"] = now_ts
        s["tyre_ts"] = now_ts

    def _tick_riding(self, s, now_ts):
        # Speed varies with a sine wave + noise
        base_speed = 35 + 25 * math.sin(self._tick * 0.05)
        s["VS"] = max(0, int(base_speed + random.randint(-3, 3)))
        s["RPM"] = int(s["VS"] * 85 + random.randint(-50, 50))
        s["TCP"] = min(100, max(0, int(s["VS"] * 1.5 + random.randint(-5, 5))))
        s["MTN"] = int(s["TCP"] * 0.6)
        s["CBV"] = round(48.0 + random.uniform(-0.5, 0.5), 1)
        s["RCA"] = round(s["TCP"] * 0.3 + random.uniform(-1, 1), 1)
        s["BCAE"] = round(s["RCA"] * 0.95, 1)
        s["TV"] = round(s["TCP"] * 0.045 + 0.5, 2)
        s["BA"] = 1 if random.random() < 0.05 else 0
        s["ME"] = round(75 + random.uniform(-5, 5), 1)
        s["EC"] = round(28 + random.uniform(-3, 3), 1)
        s["IC"] = round(25 + random.uniform(-8, 8), 1)
        s["TT"] += 1

        # SOC slowly depletes
        s["SOC"] = max(0, round(s["SOC"] - 0.02 - random.uniform(0, 0.01), 2))
        s["AE"] = round(s["SOC"] * 34.56, 1)
        s["PV"] = round(42 + s["SOC"] * 0.12 + random.uniform(-0.2, 0.2), 1)
        s["PC"] = round(-s["RCA"] * 0.9, 1)
        s["BP"] = round(abs(s["PV"] * s["PC"]) / 1000, 2)
        s["DTE"] = max(0, int(s["SOC"] * 1.2))
        s["BT"] = round(28 + abs(s["PC"]) * 0.1 + random.uniform(-0.5, 0.5), 1)

        # Odometer increments
        s["OD"] = round(s["OD"] + s["VS"] / 7200, 1)

        # Regen
        if s["BA"]:
            s["RE"] = round(s["RE"] + random.uniform(0.5, 2.0), 1)

        # Temps slowly rise
        s["MT"] = min(85, s["MT"] + random.choice([0, 0, 0, 1]))
        s["CT"] = min(75, s["CT"] + random.choice([0, 0, 0, 1]))

        # GPS: move along route
        if self._route_forward:
            self._route_idx = min(self._route_idx + 1, len(self._route) - 1)
            if self._route_idx >= len(self._route) - 1:
                self._route_forward = False
        else:
            self._route_idx = max(self._route_idx - 1, 0)
            if self._route_idx <= 0:
                self._route_forward = True

        lat, lng = self._route[self._route_idx]
        s["lat"] = round(lat + random.uniform(-0.0002, 0.0002), 6)
        s["lng"] = round(lng + random.uniform(-0.0002, 0.0002), 6)
        s["spd"] = s["VS"]

    def _tick_charging(self, s):
        s["VS"] = 0
        s["RPM"] = 0
        s["TCP"] = 0
        s["PC"] = round(12.0 + random.uniform(-0.5, 0.5), 1)
        s["SOC"] = min(100, round(s["SOC"] + 0.15 + random.uniform(0, 0.05), 2))
        s["AE"] = round(s["SOC"] * 34.56, 1)
        s["DTE"] = int(s["SOC"] * 1.2)
        s["BT"] = round(30 + random.uniform(-0.5, 0.5), 1)
        s["PV"] = round(42 + s["SOC"] * 0.12, 1)
        s["BP"] = round(s["PV"] * s["PC"] / 1000, 2)

    def _tick_parked(self, s):
        # Minimal changes
        s["VS"] = 0
        s["RPM"] = 0
        s["TCP"] = 0
        s["PC"] = 0.0
        s["BP"] = 0.0
        s["MT"] = max(25, s["MT"] - random.choice([0, 0, 1]))
        s["CT"] = max(25, s["CT"] - random.choice([0, 0, 1]))

    # ── Build WebSocket messages ──────────────────────────────────────

    def get_telemetry_snapshot(self) -> dict:
        """Build the full nested TelemetryData structure for REST /live/ endpoint."""
        s = self.state
        return {
            "can": {
                "VCU_ID": config.DEFAULT_VCU_ID,
                "pktCount": self._tick,
                "ts": int(time.time()),
                "valid": True,
                "MD": {
                    "VS": s["VS"], "RPM": s["RPM"], "OD": s["OD"],
                    "CT": s["CT"], "MT": s["MT"], "VM": s["VM"],
                    "D": s["D"], "TCP": s["TCP"], "MTN": s["MTN"],
                    "BA": s["BA"], "CBV": s["CBV"], "RCA": s["RCA"],
                    "BCAE": s["BCAE"], "TV": s["TV"], "TT": s["TT"],
                    "RE": s["RE"], "RL": s["RL"], "ME": s["ME"],
                    "EC": s["EC"], "IC": s["IC"],
                    "RS": s["RS"], "SSA": s["SSA"], "HHA": s["HHA"],
                    "RMA": s["RMA"], "CRC": s["CRC"],
                    "CFL": s["CFL"], "TE": s["TE"], "UVF": s["UVF"],
                    "MSF": s["MSF"], "PM": s["PM"], "CTF": s["CTF"],
                    "HEM": s["HEM"],
                },
                "MF": {
                    "PRE": s["PRE"], "DPUV": s["DPUV"], "MTD": s["MTD"],
                    "MPSTB": s["MPSTB"], "TSF": s["TSF"], "MPSG": s["MPSG"],
                    "UPA": s["UPA"], "VPA": s["VPA"], "WPA": s["WPA"],
                    "UPD": s["UPD"], "VPD": s["VPD"], "WPD": s["WPD"],
                    "ED": s["ED"], "GDR": s["GDR"], "AIE": s["AIE"],
                    "DP": s["DP"], "DO": s["DO"], "MPT": s["MPT"],
                    "CDA": s["CDA"], "BSWCL": s["BSWCL"], "PSDL": s["PSDL"],
                    "DEHS": s["DEHS"], "FCG": s["FCG"], "HOCF": s["HOCF"],
                    "OCSC": s["OCSC"], "HWOV": s["HWOV"], "OTF": s["OTF"],
                    "MOT": s["MOT"], "MOS": s["MOS"], "MOPL": s["MOPL"],
                    "MO": s["MO"], "SWOV": s["SWOV"], "SWOC": s["SWOC"],
                    "DCBUV": s["DCBUV"], "CCF": s["CCF"], "EOOF": s["EOOF"],
                    "VINM": s["VINM"],
                },
                "BMS": {
                    "SOC": s["SOC"], "AE": s["AE"], "PV": s["PV"],
                    "PC": s["PC"], "BP": s["BP"], "BH": s["BH"],
                    "BT": s["BT"], "DTE": s["DTE"],
                    "EOV": s["EOV"], "EUV": s["EUV"], "EOT": s["EOT"],
                    "EUT": s["EUT"], "EPNC": s["EPNC"], "ESL10": s["ESL10"],
                    "ESC5": s["ESC5"], "TRE": s["TRE"],
                },
                "SYS": {
                    "VST": s["VST"], "GO": s["GO"], "BAD": s["BAD"],
                    "DTC": s["DTC"], "HL": s["HL"], "HZ": s["HZ"],
                    "LK": s["LK"], "SL": s["SL"], "PW": s["PW"],
                    "HN": s["HN"], "IM": s["IM"], "CC": s["CC"],
                    "IA": s["IA"], "CIM": s["CIM"],
                },
            },
            "location": {
                "lat": s["lat"], "lng": s["lng"], "alt": s["alt"],
                "spd": s["spd"], "sat": s["sat"], "ts": s["loc_ts"],
                "VCU_ID": config.DEFAULT_VCU_ID,
            },
            "tyre": {
                "front": s["front_tyre"], "rear": s["rear_tyre"],
                "ts": s["tyre_ts"], "VCU_ID": config.DEFAULT_VCU_ID,
            },
            "status": {
                "status": s["dev_status"], "fw_ver": s["fw_ver"],
                "uptime": s["uptime"], "rssi": s["rssi"],
                "heap": s["heap"],
                "pkts_ok": s["pkts_ok"], "pkts_fail": s["pkts_fail"],
                "pub_ok": s["pub_ok"], "pub_fail": s["pub_fail"],
                "reconnects": s["reconnects"],
                "VCU_ID": config.DEFAULT_VCU_ID,
            },
        }

    def build_can_message(self) -> str:
        snapshot = self.get_telemetry_snapshot()
        msg = {
            "data_type": "can-data",
            "vcu_id": config.DEFAULT_VCU_ID,
            "payload": {
                "MD": snapshot["can"]["MD"],
                "MF": snapshot["can"]["MF"],
                "BMS": snapshot["can"]["BMS"],
                "SYS": snapshot["can"]["SYS"],
            },
        }
        return json.dumps(msg)

    def build_location_message(self) -> str:
        snapshot = self.get_telemetry_snapshot()
        msg = {
            "data_type": "location",
            "vcu_id": config.DEFAULT_VCU_ID,
            "payload": snapshot["location"],
        }
        return json.dumps(msg)

    def build_tyre_message(self) -> str:
        snapshot = self.get_telemetry_snapshot()
        msg = {
            "data_type": "tyre",
            "vcu_id": config.DEFAULT_VCU_ID,
            "payload": snapshot["tyre"],
        }
        return json.dumps(msg)

    def build_status_message(self) -> str:
        snapshot = self.get_telemetry_snapshot()
        msg = {
            "data_type": "status",
            "vcu_id": config.DEFAULT_VCU_ID,
            "payload": snapshot["status"],
        }
        return json.dumps(msg)

    def build_initial_cache(self) -> str:
        return json.dumps({
            "type": "initial_cache",
            "data": self.get_telemetry_snapshot(),
        })

    # ── Push alert to all connected WS clients ────────────────────────

    async def push_alert(self, alert_data: dict):
        msg = json.dumps({"type": "alert", "alert": alert_data})
        disconnected = []
        for ws in self._ws_clients:
            try:
                await ws.send_text(msg)
            except Exception:
                disconnected.append(ws)
        for ws in disconnected:
            self.remove_client(ws)

    # ── Broadcast loop ────────────────────────────────────────────────

    async def broadcast_loop(self):
        """Main simulation loop — ticks and broadcasts to all WS clients."""
        cycle = 0
        while True:
            self.tick()
            cycle += 1

            # Build messages
            can_msg = self.build_can_message()

            # Send CAN every tick, location/tyre/status every 4th tick (2s)
            disconnected = []
            for ws in self._ws_clients:
                try:
                    await ws.send_text(can_msg)
                    if cycle % 4 == 0:
                        await ws.send_text(self.build_location_message())
                    if cycle % 4 == 2:
                        await ws.send_text(self.build_tyre_message())
                    if cycle % 8 == 0:
                        await ws.send_text(self.build_status_message())
                except Exception:
                    disconnected.append(ws)

            for ws in disconnected:
                self.remove_client(ws)

            await asyncio.sleep(config.TELEMETRY_INTERVAL_MS / 1000.0)
