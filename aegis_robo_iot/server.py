#!/usr/bin/env python3
"""
A.E.G.I.S. - Autonomous Emotional & Guided Intelligent System
AI Rover Bot IoT Command Center, Physics/Telemetry Simulator, AI Agent & ESP32 Bridge.
Zero-dependency Python standard library backend.
"""

import datetime
import json
import math
import os
import random
import sqlite3
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "aegis_robot.db")
STATIC_DIR = os.path.join(BASE_DIR, "static")
PORT = int(os.environ.get("AEGIS_PORT", 8890))


# =====================================================================
# LIVE ROBOT TELEMETRY & PHYSICS SIMULATION ENGINE
# =====================================================================

class RobotTwinEngine:
    def __init__(self):
        self.lock = threading.Lock()
        self.state = {
            "robot_id": "AEGIS-ROVER-01",
            "mode": "MANUAL",  # MANUAL, PATROL, FOLLOW_WALL, DANCE, RETURN_HOME, SENTRY
            "connected": True,
            "connection_type": "VIRTUAL_SIMULATOR",  # VIRTUAL_SIMULATOR or ESP32_HARDWARE
            "last_heartbeat": time.time(),
            # Kinematics & Pose (Arena is -10.0 to +10.0 meters X/Z)
            "x": 0.0,
            "z": 0.0,
            "heading": 0.0,  # degrees (0 = North/+Z, 90 = East/+X)
            "speed_left": 0.0,   # -100 to 100 %
            "speed_right": 0.0,  # -100 to 100 %
            "linear_velocity": 0.0,  # m/s
            "angular_velocity": 0.0, # deg/s
            "head_pan": 0.0,     # -75 to +75 deg
            "head_tilt": 5.0,    # -25 to +40 deg
            # Expressive OLED Screen State
            "emotion": "CYBER",  # NORMAL, HAPPY, ANGRY, CURIOUS, SLEEPY, LOVE, SCANNING, SURPRISED, CYBER, WINK
            "oled_text": "SYSTEM ONLINE // READY",
            "oled_subtext": "AEGIS OS v4.2",
            "speech_text": "",
            "eye_color": "#00f2fe",
            # Peripherals & Actuators
            "headlight": True,
            "underglow_color": "#00f2fe",
            "laser_turret": False,
            "buzzer_playing": False,
            # Sensors & Environment
            "battery": 96.4,
            "charging": False,
            "voltage": 12.4,
            "current_draw": 0.85,
            "cpu_temp": 43.5,
            "env_temp": 25.4,
            "env_humidity": 52.0,
            "wifi_rssi": -42,
            "ultrasonic_cm": 185.0,
            "tof_left_cm": 210.0,
            "tof_right_cm": 195.0,
            "imu_pitch": 0.2,
            "imu_roll": -0.1,
            "lidar_points": [],  # 36 angles (every 10 deg) distance in meters
            "obstacles": [
                {"id": "obs_1", "name": "Energy Core Alpha", "x": 3.5, "z": 3.5, "r": 0.75, "color": "#ff0055"},
                {"id": "obs_2", "name": "Data Pillar B2", "x": -3.8, "z": 2.5, "r": 0.85, "color": "#00f2fe"},
                {"id": "obs_3", "name": "Cryo Crate C9", "x": 2.8, "z": -3.5, "r": 0.9, "color": "#a855f7"},
                {"id": "obs_4", "name": "Relay Beacon D4", "x": -3.2, "z": -3.2, "r": 0.7, "color": "#f59e0b"},
                {"id": "obs_5", "name": "Docking Station", "x": 0.0, "z": -7.5, "r": 0.6, "color": "#10b981"},
            ],
            "waypoints": [
                {"x": 4.5, "z": 4.5},
                {"x": -4.5, "z": 4.5},
                {"x": -4.5, "z": -4.5},
                {"x": 4.5, "z": -4.5},
            ],
            "current_waypoint_idx": 0,
            "patrol_timer": 0.0,
            "dance_step": 0,
            "odometry_total_m": 0.0,
        }
        self._stop = False
        self._thread = threading.Thread(target=self._physics_loop, daemon=True)
        self._thread.start()

    def _physics_loop(self):
        dt = 0.05  # 20Hz physics & sensor tick
        while not self._stop:
            time.sleep(dt)
            with self.lock:
                if self.state["connection_type"] == "ESP32_HARDWARE":
                    if time.time() - self.state["last_heartbeat"] > 5.0:
                        self.state["connected"] = False
                    continue

                self._update_autonomous_behavior(dt)
                self._update_kinematics(dt)
                self._update_sensors(dt)

    def _update_autonomous_behavior(self, dt):
        mode = self.state["mode"]
        t = time.time()

        if mode == "PATROL":
            wps = self.state["waypoints"]
            if wps:
                idx = self.state["current_waypoint_idx"] % len(wps)
                target = wps[idx]
                dx = target["x"] - self.state["x"]
                dz = target["z"] - self.state["z"]
                dist = math.hypot(dx, dz)

                if dist < 0.65:
                    self.state["current_waypoint_idx"] = (idx + 1) % len(wps)
                    self.state["emotion"] = "HAPPY"
                    self.state["oled_text"] = f"WAYPOINT {idx + 1} REACHED"
                else:
                    if self.state["ultrasonic_cm"] < 55.0:
                        self.state["emotion"] = "SURPRISED"
                        self.state["oled_text"] = "OBSTACLE DETECTED!"
                        if self.state["tof_left_cm"] > self.state["tof_right_cm"]:
                            self.state["speed_left"] = -55.0
                            self.state["speed_right"] = 55.0
                        else:
                            self.state["speed_left"] = 55.0
                            self.state["speed_right"] = -55.0
                    else:
                        target_heading = math.degrees(math.atan2(dx, dz))
                        diff = (target_heading - self.state["heading"] + 180) % 360 - 180
                        self.state["emotion"] = "SCANNING"
                        self.state["oled_text"] = f"PATROLLING -> WP#{idx + 1}"
                        self.state["head_pan"] = math.sin(t * 2.5) * 35.0
                        if abs(diff) > 18:
                            turn = max(-65.0, min(65.0, diff * 1.4))
                            self.state["speed_left"] = turn
                            self.state["speed_right"] = -turn
                        else:
                            base = 58.0
                            steer = diff * 0.8
                            self.state["speed_left"] = max(-100, min(100, base + steer))
                            self.state["speed_right"] = max(-100, min(100, base - steer))

        elif mode == "RETURN_HOME":
            dx = 0.0 - self.state["x"]
            dz = 0.0 - self.state["z"]
            dist = math.hypot(dx, dz)
            if dist < 0.35:
                self.state["speed_left"] = 0.0
                self.state["speed_right"] = 0.0
                self.state["mode"] = "MANUAL"
                self.state["emotion"] = "HAPPY"
                self.state["oled_text"] = "HOME BASE DOCKED"
                self.state["charging"] = True
            else:
                target_heading = math.degrees(math.atan2(dx, dz))
                diff = (target_heading - self.state["heading"] + 180) % 360 - 180
                self.state["emotion"] = "CURIOUS"
                self.state["oled_text"] = f"RETURNING HOME ({dist:.1f}m)"
                if abs(diff) > 15:
                    turn = max(-60.0, min(60.0, diff * 1.5))
                    self.state["speed_left"] = turn
                    self.state["speed_right"] = -turn
                else:
                    spd = max(30.0, min(65.0, dist * 25.0))
                    self.state["speed_left"] = spd
                    self.state["speed_right"] = spd

        elif mode == "DANCE":
            phase = int(t * 2.5) % 6
            self.state["emotion"] = ["HAPPY", "LOVE", "WINK", "CYBER", "SURPRISED", "HAPPY"][phase]
            colors = ["#00f2fe", "#ff0055", "#a855f7", "#10b981", "#f59e0b", "#38bdf8"]
            self.state["underglow_color"] = colors[phase]
            self.state["eye_color"] = colors[(phase + 2) % 6]
            self.state["oled_text"] = "CYBER DANCE PROTOCOL!"
            self.state["head_pan"] = math.sin(t * 6.0) * 55.0
            self.state["head_tilt"] = math.cos(t * 5.0) * 20.0 + 5.0
            if phase % 2 == 0:
                self.state["speed_left"] = 70.0
                self.state["speed_right"] = -70.0
            else:
                self.state["speed_left"] = -70.0
                self.state["speed_right"] = 70.0

        elif mode == "SENTRY":
            self.state["speed_left"] = 0.0
            self.state["speed_right"] = 0.0
            self.state["head_pan"] = math.sin(t * 1.8) * 65.0
            self.state["head_tilt"] = math.sin(t * 0.9) * 12.0 + 5.0
            if self.state["ultrasonic_cm"] < 80.0:
                self.state["emotion"] = "ANGRY"
                self.state["eye_color"] = "#ff0055"
                self.state["oled_text"] = "INTRUDER ALERT!"
                self.state["laser_turret"] = True
            else:
                self.state["emotion"] = "SCANNING"
                self.state["eye_color"] = "#00f2fe"
                self.state["oled_text"] = "SENTRY GUARD ACTIVE"
                self.state["laser_turret"] = False

    def _update_kinematics(self, dt):
        sl = self.state["speed_left"] / 100.0
        sr = self.state["speed_right"] / 100.0

        max_linear = 2.2  # m/s
        max_angular = 140.0  # deg/s

        v = ((sl + sr) / 2.0) * max_linear
        omega = ((sl - sr) / 2.0) * max_angular

        self.state["linear_velocity"] = round(v, 2)
        self.state["angular_velocity"] = round(omega, 1)

        if abs(omega) > 0.01:
            self.state["heading"] = (self.state["heading"] + omega * dt) % 360.0

        if abs(v) > 0.005:
            rad = math.radians(self.state["heading"])
            nx = self.state["x"] + math.sin(rad) * v * dt
            nz = self.state["z"] + math.cos(rad) * v * dt

            nx = max(-8.8, min(8.8, nx))
            nz = max(-8.8, min(8.8, nz))

            robot_radius = 0.48
            for obs in self.state["obstacles"]:
                dist = math.hypot(nx - obs["x"], nz - obs["z"])
                if dist < (obs["r"] + robot_radius):
                    angle = math.atan2(nx - obs["x"], nz - obs["z"])
                    nx = obs["x"] + math.sin(angle) * (obs["r"] + robot_radius + 0.02)
                    nz = obs["z"] + math.cos(angle) * (obs["r"] + robot_radius + 0.02)
                    break

            step_dist = math.hypot(nx - self.state["x"], nz - self.state["z"])
            self.state["odometry_total_m"] = round(self.state["odometry_total_m"] + step_dist, 2)
            self.state["x"] = round(nx, 3)
            self.state["z"] = round(nz, 3)
            self.state["charging"] = False

            self.state["imu_pitch"] = round(math.sin(time.time() * 14.0) * 1.4 * abs(v), 2)
            self.state["imu_roll"] = round(math.cos(time.time() * 11.0) * 1.1 * abs(v), 2)
        else:
            self.state["imu_pitch"] = round(self.state["imu_pitch"] * 0.8, 2)
            self.state["imu_roll"] = round(self.state["imu_roll"] * 0.8, 2)

    def _raycast_distance(self, angle_deg, max_range=8.0):
        rx = self.state["x"]
        rz = self.state["z"]
        rad = math.radians(angle_deg)
        dx = math.sin(rad)
        dz = math.cos(rad)

        best_t = max_range
        arena_half = 9.0

        if abs(dx) > 1e-5:
            for wx in (-arena_half, arena_half):
                t = (wx - rx) / dx
                if 0 < t < best_t:
                    hit_z = rz + t * dz
                    if -arena_half <= hit_z <= arena_half:
                        best_t = t
        if abs(dz) > 1e-5:
            for wz in (-arena_half, arena_half):
                t = (wz - rz) / dz
                if 0 < t < best_t:
                    hit_x = rx + t * dx
                    if -arena_half <= hit_x <= arena_half:
                        best_t = t

        for obs in self.state["obstacles"]:
            ox = obs["x"] - rx
            oz = obs["z"] - rz
            proj = ox * dx + oz * dz
            if proj > 0:
                perp_sq = (ox * ox + oz * oz) - (proj * proj)
                r_sq = obs["r"] * obs["r"]
                if perp_sq < r_sq:
                    t = proj - math.sqrt(r_sq - perp_sq)
                    if 0 < t < best_t:
                        best_t = t

        return round(best_t, 2)

    def _update_sensors(self, dt):
        heading = self.state["heading"]
        head_dir = heading + self.state["head_pan"]

        front_m = self._raycast_distance(head_dir, max_range=4.5)
        self.state["ultrasonic_cm"] = round(front_m * 100.0 + random.uniform(-0.8, 0.8), 1)

        left_m = self._raycast_distance(heading - 35.0, max_range=4.0)
        right_m = self._raycast_distance(heading + 35.0, max_range=4.0)
        self.state["tof_left_cm"] = round(left_m * 100.0, 1)
        self.state["tof_right_cm"] = round(right_m * 100.0, 1)

        lidar = []
        for i in range(36):
            rel_angle = i * 10
            dist_m = self._raycast_distance(heading + rel_angle, max_range=7.5)
            lidar.append({"angle": rel_angle, "dist": dist_m})
        self.state["lidar_points"] = lidar

        motor_load = (abs(self.state["speed_left"]) + abs(self.state["speed_right"])) / 200.0
        self.state["current_draw"] = round(0.65 + motor_load * 2.8 + (0.25 if self.state["headlight"] else 0.0), 2)
        if self.state["charging"]:
            self.state["battery"] = min(100.0, round(self.state["battery"] + 0.05, 2))
        else:
            self.state["battery"] = max(5.0, round(self.state["battery"] - (0.0015 + motor_load * 0.004), 3))
        self.state["voltage"] = round(11.1 + (self.state["battery"] / 100.0) * 1.5, 2)
        self.state["cpu_temp"] = round(42.0 + motor_load * 6.5 + math.sin(time.time() * 0.2) * 0.8, 1)

    def get_state(self):
        with self.lock:
            return dict(self.state)

    def apply_command(self, cmd):
        with self.lock:
            action = cmd.get("action", "")

            if action == "drive":
                self.state["mode"] = "MANUAL"
                self.state["speed_left"] = float(max(-100, min(100, cmd.get("left", 0))))
                self.state["speed_right"] = float(max(-100, min(100, cmd.get("right", 0))))

            elif action == "stop":
                self.state["mode"] = "MANUAL"
                self.state["speed_left"] = 0.0
                self.state["speed_right"] = 0.0

            elif action == "head":
                if "pan" in cmd:
                    self.state["head_pan"] = float(max(-75, min(75, cmd["pan"])))
                if "tilt" in cmd:
                    self.state["head_tilt"] = float(max(-25, min(40, cmd["tilt"])))

            elif action == "emotion":
                self.state["emotion"] = str(cmd.get("emotion", "NORMAL")).upper()
                if "eye_color" in cmd:
                    self.state["eye_color"] = str(cmd["eye_color"])
                if "oled_text" in cmd:
                    self.state["oled_text"] = str(cmd["oled_text"])[:36]

            elif action == "oled":
                if "text" in cmd:
                    self.state["oled_text"] = str(cmd["text"])[:36]
                if "subtext" in cmd:
                    self.state["oled_subtext"] = str(cmd["subtext"])[:36]
                if "speech" in cmd:
                    self.state["speech_text"] = str(cmd["speech"])

            elif action == "mode":
                new_mode = str(cmd.get("mode", "MANUAL")).upper()
                self.state["mode"] = new_mode
                if new_mode == "MANUAL":
                    self.state["speed_left"] = 0.0
                    self.state["speed_right"] = 0.0
                    self.state["oled_text"] = "MANUAL CONTROL ACTIVE"

            elif action == "peripherals":
                if "headlight" in cmd:
                    self.state["headlight"] = bool(cmd["headlight"])
                if "laser_turret" in cmd:
                    self.state["laser_turret"] = bool(cmd["laser_turret"])
                if "underglow_color" in cmd:
                    self.state["underglow_color"] = str(cmd["underglow_color"])

            elif action == "reset_pose":
                self.state["x"] = 0.0
                self.state["z"] = 0.0
                self.state["heading"] = 0.0
                self.state["speed_left"] = 0.0
                self.state["speed_right"] = 0.0
                self.state["head_pan"] = 0.0
                self.state["head_tilt"] = 5.0
                self.state["mode"] = "MANUAL"
                self.state["emotion"] = "CYBER"
                self.state["oled_text"] = "POSITION RESET TO ORIGIN"

            elif action == "add_obstacle":
                obs_id = f"obs_{int(time.time() * 1000) % 100000}"
                self.state["obstacles"].append({
                    "id": obs_id,
                    "name": cmd.get("name", f"Beacon {len(self.state['obstacles']) + 1}"),
                    "x": float(cmd.get("x", random.uniform(-5, 5))),
                    "z": float(cmd.get("z", random.uniform(-5, 5))),
                    "r": float(cmd.get("r", 0.7)),
                    "color": cmd.get("color", "#00f2fe"),
                })

            elif action == "esp32_telemetry":
                self.state["connection_type"] = "ESP32_HARDWARE"
                self.state["connected"] = True
                self.state["last_heartbeat"] = time.time()
                for k in ("ultrasonic_cm", "battery", "voltage", "wifi_rssi", "env_temp", "env_humidity", "imu_pitch", "imu_roll"):
                    if k in cmd:
                        self.state[k] = float(cmd[k])

            elif action == "set_connection_type":
                ctype = cmd.get("connection_type", "VIRTUAL_SIMULATOR")
                self.state["connection_type"] = ctype
                self.state["connected"] = True

            return dict(self.state)


ROBOT = RobotTwinEngine()


# =====================================================================
# DATABASE INITIALIZATION (SETTINGS, LOGS & AI CHAT)
# =====================================================================

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            level TEXT DEFAULT 'INFO',
            source TEXT DEFAULT 'SYSTEM',
            message TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    cur.execute("""
        CREATE TABLE IF NOT EXISTS chat_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            command_json TEXT DEFAULT '{}',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    defaults = {
        "openai_api_key": os.environ.get("OPENAI_API_KEY", ""),
        "openai_model": "gpt-4o-mini",
        "robot_name": "A.E.G.I.S. Rover",
        "wifi_ssid": "YOUR_WIFI_SSID",
        "wifi_password": "YOUR_WIFI_PASSWORD",
        "server_ip": "192.168.1.100",
        "voice_enabled": "true",
    }
    for k, v in defaults.items():
        cur.execute("INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)", (k, v))

    conn.commit()
    conn.close()


def add_log(source, message, level="INFO"):
    try:
        conn = get_db()
        conn.execute(
            "INSERT INTO logs (level, source, message) VALUES (?, ?, ?)",
            (level, source, message),
        )
        conn.execute("DELETE FROM logs WHERE id NOT IN (SELECT id FROM logs ORDER BY id DESC LIMIT 120)")
        conn.commit()
        conn.close()
    except Exception:
        pass


def get_settings():
    conn = get_db()
    rows = conn.execute("SELECT key, value FROM settings").fetchall()
    conn.close()
    return {r["key"]: r["value"] for r in rows}


# =====================================================================
# NATURAL LANGUAGE AI ROBOT BRAIN (RULE-BASED + OPENAI FUNCTION AGENT)
# =====================================================================

def process_ai_robot_command(user_text):
    settings = get_settings()
    api_key = settings.get("openai_api_key", "").strip()
    model = settings.get("openai_model", "gpt-4o-mini").strip() or "gpt-4o-mini"
    state = ROBOT.get_state()

    if api_key.startswith("sk-"):
        try:
            system_prompt = f"""You are A.E.G.I.S. (Autonomous Emotional & Guided Intelligent System), an advanced futuristic AI Rover Robot with an expressive OLED face, differential tracks, pan-tilt camera turret, 360 LiDAR, and RGB underglow.
Current Telemetry:
- Position: X={state['x']}m, Z={state['z']}m, Heading={state['heading']:.0f}°
- Front Distance: {state['ultrasonic_cm']} cm
- Battery: {state['battery']:.1f}% ({state['voltage']}V), CPU Temp: {state['cpu_temp']}°C
- Current Mode: {state['mode']}, Emotion: {state['emotion']}

Respond ONLY in valid JSON format with these keys:
{{
  "reply": "Short witty response in Thai (or English if user spoke English) speaking as the robot",
  "emotion": "NORMAL | HAPPY | ANGRY | CURIOUS | SLEEPY | LOVE | SCANNING | SURPRISED | CYBER | WINK",
  "oled_text": "SHORT UPPERCASE STATUS FOR OLED SCREEN (MAX 28 CHARS)",
  "eye_color": "#00f2fe | #ff0055 | #10b981 | #a855f7 | #f59e0b",
  "underglow_color": "#00f2fe | #ff0055 | #10b981 | #a855f7 | #f59e0b",
  "mode": "MANUAL | PATROL | DANCE | SENTRY | RETURN_HOME",
  "speed_left": number between -100 and 100,
  "speed_right": number between -100 and 100,
  "head_pan": number between -75 and 75,
  "head_tilt": number between -25 and 40,
  "headlight": true or false,
  "laser_turret": true or false
}}"""
            payload = {
                "model": model,
                "response_format": {"type": "json_object"},
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_text},
                ],
                "temperature": 0.4,
            }
            req = urllib.request.Request(
                "https://api.openai.com/v1/chat/completions",
                data=json.dumps(payload).encode("utf-8"),
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {api_key}",
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=12) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                content = data["choices"][0]["message"]["content"]
                parsed = json.loads(content)
                return _execute_ai_plan(user_text, parsed, source="GPT-AI")
        except Exception as e:
            add_log("AI_BRAIN", f"OpenAI fallback to local brain: {e}", "WARN")

    t = user_text.lower().strip()
    plan = {
        "reply": "รับทราบคำสั่งครับเจ้านาย ระบบ A.E.G.I.S. พร้อมปฏิบัติการ!",
        "emotion": state["emotion"],
        "oled_text": "COMMAND RECEIVED",
        "eye_color": state["eye_color"],
        "underglow_color": state["underglow_color"],
        "mode": state["mode"],
        "speed_left": state["speed_left"],
        "speed_right": state["speed_right"],
        "head_pan": state["head_pan"],
        "head_tilt": state["head_tilt"],
        "headlight": state["headlight"],
        "laser_turret": state["laser_turret"],
    }

    if any(k in t for k in ["เต้น", "dance", "โชว์", "party", "ปาร์ตี้"]):
        plan.update({
            "reply": "เปิดโหมด Cyber Dance! มาโยกไปพร้อมไฟ RGB กันเลยครับเจ้านาย!",
            "emotion": "HAPPY",
            "oled_text": "CYBER DANCE PARTY!",
            "eye_color": "#a855f7",
            "underglow_color": "#ff0055",
            "mode": "DANCE",
        })
    elif any(k in t for k in ["ลาดตระเวน", "patrol", "สำรวจ", "เดินตรวจ", "auto"]):
        plan.update({
            "reply": "เข้าสู่โหมดลาดตระเวนอัตโนมัติ (Autonomous Patrol) กำลังสแกนเส้นทางด้วย LiDAR 360 องศาครับ",
            "emotion": "SCANNING",
            "oled_text": "AUTONOMOUS PATROL",
            "eye_color": "#00f2fe",
            "underglow_color": "#00f2fe",
            "mode": "PATROL",
        })
    elif any(k in t for k in ["เฝ้ายาม", "sentry", "guard", "ระวังภัย", "โจร", "โจมตี", "โมโห", "โกรธ"]):
        plan.update({
            "reply": "เปิดโหมดป้อมปราการเฝ้าระวังภัย (Sentry Mode) ล็อกเป้าหมายด้วยเรดาร์และเลเซอร์ทันที!",
            "emotion": "ANGRY",
            "oled_text": "SENTRY GUARD ENGAGED",
            "eye_color": "#ff0055",
            "underglow_color": "#ff0055",
            "mode": "SENTRY",
            "laser_turret": True,
        })
    elif any(k in t for k in ["กลับบ้าน", "ฐาน", "ชาร์จ", "home", "dock", "return"]):
        plan.update({
            "reply": "กำลังคำนวณพิกัดเดินทางกลับแท่นชาร์จที่จุดศูนย์กลาง (Return to Base) ครับ",
            "emotion": "CURIOUS",
            "oled_text": "RETURNING TO BASE",
            "eye_color": "#10b981",
            "underglow_color": "#10b981",
            "mode": "RETURN_HOME",
        })
    elif any(k in t for k in ["หยุด", "stop", "เบรก", "จอด", "นิ่ง"]):
        plan.update({
            "reply": "หยุดเดินเครื่องมอเตอร์ทั้งหมดเรียบร้อยครับ สถานะปลอดภัย",
            "emotion": "NORMAL",
            "oled_text": "ALL MOTORS HALTED",
            "mode": "MANUAL",
            "speed_left": 0,
            "speed_right": 0,
        })
    elif any(k in t for k in ["เดินหน้า", "ไปข้างหน้า", "forward", "ลุย"]):
        plan.update({
            "reply": "เดินหน้าเต็มกำลัง! เซนเซอร์วัดระยะด้านหน้าเคลียร์ที่ " + f"{state['ultrasonic_cm']:.0f} ซม. ครับ",
            "emotion": "CYBER",
            "oled_text": "MOVING FORWARD >>",
            "mode": "MANUAL",
            "speed_left": 70,
            "speed_right": 70,
        })
    elif any(k in t for k in ["ถอยหลัง", "ถอย", "backward", "back"]):
        plan.update({
            "reply": "กำลังถอยหลังครับเจ้านาย ระวังด้านหลังด้วยนะครับ",
            "emotion": "CURIOUS",
            "oled_text": "<< REVERSING",
            "mode": "MANUAL",
            "speed_left": -60,
            "speed_right": -60,
        })
    elif any(k in t for k in ["เลี้ยวซ้าย", "หันซ้าย", "left"]):
        plan.update({
            "reply": "หมุนตัวไปทางซ้ายพร้อมหันกล้องสแกนพื้นที่ครับ",
            "emotion": "WINK",
            "oled_text": "< TURNING LEFT",
            "mode": "MANUAL",
            "speed_left": -55,
            "speed_right": 55,
            "head_pan": -40,
        })
    elif any(k in t for k in ["เลี้ยวขวา", "หันขวา", "right"]):
        plan.update({
            "reply": "หมุนตัวไปทางขวาพร้อมหันกล้องสแกนพื้นที่ครับ",
            "emotion": "WINK",
            "oled_text": "TURNING RIGHT >",
            "mode": "MANUAL",
            "speed_left": 55,
            "speed_right": -55,
            "head_pan": 40,
        })
    elif any(k in t for k in ["รัก", "น่ารัก", "หัวใจ", "love", "cute", "ชม"]):
        plan.update({
            "reply": "ขอบคุณครับเจ้านาย! หัวใจจักรกลของ A.E.G.I.S. พองโตเต็ม 100% เลยครับ ❤️",
            "emotion": "LOVE",
            "oled_text": "LOVE YOU COMMANDER <3",
            "eye_color": "#ff0055",
            "underglow_color": "#ff0055",
            "head_tilt": 20,
        })
    elif any(k in t for k in ["ง่วง", "นอน", "พักผ่อน", "sleep", "หลับ"]):
        plan.update({
            "reply": "เข้าสู่โหมดประหยัดพลังงาน... ขอพักสายตาบนจอ OLED สักครู่นะครับ คร่อก~",
            "emotion": "SLEEPY",
            "oled_text": "Zzz... SLEEP MODE",
            "eye_color": "#38bdf8",
            "mode": "MANUAL",
            "speed_left": 0,
            "speed_right": 0,
            "head_tilt": -18,
            "headlight": False,
        })
    elif any(k in t for k in ["สถานะ", "แบต", "รายงาน", "status", "report", "เช็ค"]):
        plan.update({
            "reply": f"รายงานสถานะ: แบตเตอรี่ {state['battery']:.1f}% ({state['voltage']}V), ระยะหน้า {state['ultrasonic_cm']:.0f} ซม., อุณหภูมิ CPU {state['cpu_temp']}°C, วิ่งสะสม {state['odometry_total_m']} เมตร ระบบทุกส่วนสมบูรณ์ 100% ครับ!",
            "emotion": "SCANNING",
            "oled_text": f"BAT:{state['battery']:.0f}% DIST:{state['ultrasonic_cm']:.0f}CM",
            "eye_color": "#10b981",
        })
    else:
        plan.update({
            "reply": f"รับทราบครับ! ตอนนี้หุ่นอยู่ที่พิกัด ({state['x']:.1f}, {state['z']:.1f}) แบตเตอรี่ {state['battery']:.1f}% ลองสั่งให้ผม 'ลาดตระเวน', 'เต้นโชว์', 'เฝ้ายาม', หรือ 'กลับฐาน' ได้เลยครับ!",
            "emotion": "HAPPY",
            "oled_text": "AEGIS AI READY!",
        })

    return _execute_ai_plan(user_text, plan, source="NEURAL-CORE")


def _execute_ai_plan(user_text, plan, source="AI"):
    ROBOT.apply_command({
        "action": "mode",
        "mode": plan.get("mode", "MANUAL"),
    })
    if plan.get("mode", "MANUAL") == "MANUAL":
        ROBOT.apply_command({
            "action": "drive",
            "left": plan.get("speed_left", 0),
            "right": plan.get("speed_right", 0),
        })
    ROBOT.apply_command({
        "action": "head",
        "pan": plan.get("head_pan", 0),
        "tilt": plan.get("head_tilt", 5),
    })
    ROBOT.apply_command({
        "action": "emotion",
        "emotion": plan.get("emotion", "CYBER"),
        "eye_color": plan.get("eye_color", "#00f2fe"),
        "oled_text": plan.get("oled_text", "AI ACTIVE"),
    })
    ROBOT.apply_command({
        "action": "peripherals",
        "headlight": plan.get("headlight", True),
        "laser_turret": plan.get("laser_turret", False),
        "underglow_color": plan.get("underglow_color", "#00f2fe"),
    })
    ROBOT.apply_command({
        "action": "oled",
        "speech": plan.get("reply", ""),
    })

    add_log(source, f"User: '{user_text}' -> {plan.get('oled_text')} ({plan.get('emotion')})")

    conn = get_db()
    conn.execute(
        "INSERT INTO chat_history (role, content, command_json) VALUES (?, ?, ?)",
        ("user", user_text, "{}"),
    )
    conn.execute(
        "INSERT INTO chat_history (role, content, command_json) VALUES (?, ?, ?)",
        ("assistant", plan.get("reply", ""), json.dumps(plan, ensure_ascii=False)),
    )
    conn.commit()
    conn.close()

    return {
        "ok": True,
        "reply": plan.get("reply", ""),
        "plan": plan,
        "state": ROBOT.get_state(),
    }


# =====================================================================
# ESP32 FIRMWARE GENERATOR (ARDUINO C++ WITH OLED EYES + MOTORS + WIFI)
# =====================================================================

def generate_esp32_firmware():
    settings = get_settings()
    ssid = settings.get("wifi_ssid", "YOUR_WIFI_SSID")
    password = settings.get("wifi_password", "YOUR_WIFI_PASSWORD")
    server_ip = settings.get("server_ip", "192.168.1.100")

    return f"""/*
 * ============================================================================
 * A.E.G.I.S. AI ROVER BOT - ESP32-S3 OFFICIAL FIRMWARE v4.2
 * ============================================================================
 * Features:
 *  - Procedural Animated Sci-Fi Robot Eyes on 0.96" / 1.3" I2C OLED (SSD1306)
 *  - Differential Drive Motor Control (L298N / TB6612FNG PWM)
 *  - Pan/Tilt Servo Turret Control + HC-SR04 Ultrasonic Distance Sensor
 *  - Bidirectional Wi-Fi Sync with A.E.G.I.S. Command Center Server
 * ============================================================================
 */

#include <WiFi.h>
#include <HTTPClient.h>
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include <ArduinoJson.h>
#include <ESP32Servo.h>

const char* WIFI_SSID     = "{ssid}";
const char* WIFI_PASSWORD = "{password}";
const char* SERVER_URL    = "http://{server_ip}:{PORT}/api/esp32/sync";

#define OLED_SDA      21
#define OLED_SCL      22
#define SCREEN_WIDTH  128
#define SCREEN_HEIGHT 64

#define ENA_PIN       14
#define IN1_PIN       27
#define IN2_PIN       26
#define IN3_PIN       25
#define IN4_PIN       33
#define ENB_PIN       32

#define TRIG_PIN      5
#define ECHO_PIN      18

#define SERVO_PAN_PIN  19
#define SERVO_TILT_PIN 23
#define HEADLIGHT_PIN  2
#define LASER_PIN      4

Adafruit_SSD1306 display(SCREEN_WIDTH, SCREEN_HEIGHT, &Wire, -1);
Servo panServo;
Servo tiltServo;

String currentEmotion = "CYBER";
String oledStatusText = "AEGIS OS ONLINE";
int speedLeft  = 0;
int speedRight = 0;
int headPan    = 0;
int headTilt   = 5;
unsigned long lastSyncTime = 0;
unsigned long blinkTimer   = 0;
bool isBlinking = false;

void setup() {{
  Serial.begin(115200);
  pinMode(IN1_PIN, OUTPUT); pinMode(IN2_PIN, OUTPUT);
  pinMode(IN3_PIN, OUTPUT); pinMode(IN4_PIN, OUTPUT);
  pinMode(ENA_PIN, OUTPUT); pinMode(ENB_PIN, OUTPUT);
  pinMode(TRIG_PIN, OUTPUT); pinMode(ECHO_PIN, INPUT);
  pinMode(HEADLIGHT_PIN, OUTPUT); pinMode(LASER_PIN, OUTPUT);

  panServo.attach(SERVO_PAN_PIN);
  tiltServo.attach(SERVO_TILT_PIN);

  Wire.begin(OLED_SDA, OLED_SCL);
  display.begin(SSD1306_SWITCHCAPVCC, 0x3C);
  display.clearDisplay();

  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  int tries = 0;
  while (WiFi.status() != WL_CONNECTED && tries < 20) {{
    delay(400);
    tries++;
  }}
}}

void renderRobotFace() {{
  display.clearDisplay();
  if (millis() - blinkTimer > 3500) {{
    isBlinking = true;
    if (millis() - blinkTimer > 3680) {{
      isBlinking = false;
      blinkTimer = millis();
    }}
  }}

  int eyeOffsetX = map(headPan, -75, 75, -10, 10);
  int eyeOffsetY = map(headTilt, -25, 40, 5, -5);
  int leftEyeX   = 38 + eyeOffsetX;
  int rightEyeX  = 90 + eyeOffsetX;
  int eyeY       = 26 + eyeOffsetY;

  if (isBlinking || currentEmotion == "SLEEPY") {{
    display.fillRoundRect(leftEyeX - 16, eyeY - 2, 32, 5, 2, SSD1306_WHITE);
    display.fillRoundRect(rightEyeX - 16, eyeY - 2, 32, 5, 2, SSD1306_WHITE);
  }} else {{
    display.fillRoundRect(leftEyeX - 16, eyeY - 14, 32, 28, 8, SSD1306_WHITE);
    display.fillRoundRect(rightEyeX - 16, eyeY - 14, 32, 28, 8, SSD1306_WHITE);
    display.fillCircle(leftEyeX + (eyeOffsetX / 2), eyeY, 5, SSD1306_BLACK);
    display.fillCircle(rightEyeX + (eyeOffsetX / 2), eyeY, 5, SSD1306_BLACK);
  }}

  display.drawFastHLine(0, 52, 128, SSD1306_WHITE);
  display.setTextSize(1);
  display.setTextColor(SSD1306_WHITE);
  display.setCursor(2, 55);
  display.print(oledStatusText.substring(0, 21));
  display.display();
}}

float readUltrasonicCm() {{
  digitalWrite(TRIG_PIN, LOW); delayMicroseconds(2);
  digitalWrite(TRIG_PIN, HIGH); delayMicroseconds(10);
  digitalWrite(TRIG_PIN, LOW);
  long duration = pulseIn(ECHO_PIN, HIGH, 25000);
  if (duration == 0) return 250.0;
  return duration * 0.034 / 2.0;
}}

void driveMotors(int leftPct, int rightPct) {{
  int pwmL = map(abs(leftPct), 0, 100, 0, 255);
  int pwmR = map(abs(rightPct), 0, 100, 0, 255);
  digitalWrite(IN1_PIN, leftPct >= 0 ? HIGH : LOW);
  digitalWrite(IN2_PIN, leftPct < 0  ? HIGH : LOW);
  digitalWrite(IN3_PIN, rightPct >= 0 ? HIGH : LOW);
  digitalWrite(IN4_PIN, rightPct < 0  ? HIGH : LOW);
  analogWrite(ENA_PIN, pwmL);
  analogWrite(ENB_PIN, pwmR);
}}

void loop() {{
  renderRobotFace();

  if (millis() - lastSyncTime > 120 && WiFi.status() == WL_CONNECTED) {{
    lastSyncTime = millis();
    HTTPClient http;
    http.begin(SERVER_URL);
    http.addHeader("Content-Type", "application/json");

    StaticJsonDocument<256> txDoc;
    txDoc["ultrasonic_cm"] = readUltrasonicCm();
    txDoc["wifi_rssi"]     = WiFi.RSSI();
    txDoc["battery"]       = 94.5;
    String payload;
    serializeJson(txDoc, payload);

    int code = http.POST(payload);
    if (code == 200) {{
      StaticJsonDocument<512> rxDoc;
      deserializeJson(rxDoc, http.getString());
      speedLeft      = rxDoc["speed_left"] | 0;
      speedRight     = rxDoc["speed_right"] | 0;
      headPan        = rxDoc["head_pan"] | 0;
      headTilt       = rxDoc["head_tilt"] | 5;
      currentEmotion = rxDoc["emotion"].as<String>();
      oledStatusText = rxDoc["oled_text"].as<String>();
      digitalWrite(HEADLIGHT_PIN, rxDoc["headlight"] ? HIGH : LOW);
      digitalWrite(LASER_PIN, rxDoc["laser_turret"] ? HIGH : LOW);

      driveMotors(speedLeft, speedRight);
      panServo.write(constrain(90 + headPan, 15, 165));
      tiltServo.write(constrain(90 - headTilt, 50, 130));
    }}
    http.end();
  }}
  delay(25);
}}
"""


HARDWARE_BOM = [
    {
        "category": "1. สมองกลและกล้อง AI (Main Controller & Vision)",
        "items": [
            {
                "name": "ESP32-S3-CAM (บอร์ด Freenove หรือ Xiao ESP32S3 Sense)",
                "role": "สมองกลหลัก Dual-Core 240MHz + Wi-Fi/BLE + กล้อง OV2640 สำหรับสตรีมภาพและรัน AI",
                "price_thb": "290 - 450 ฿",
                "badge": "CORE",
            },
            {
                "name": "จอแสดงผล 1.3\" OLED I2C (SH1106 / SSD1306 สีฟ้าหรือขาว)",
                "role": "หน้าจอแสดงดวงตาหุ่นยนต์อนิเมะ ขยับกระพริบตาและแสดงอารมณ์ได้เหมือนหุ่น EMO / Vector",
                "price_thb": "95 - 140 ฿",
                "badge": "DISPLAY",
            },
        ],
    },
    {
        "category": "2. ระบบขับเคลื่อนและโครงสร้างหุ่นยนต์ (Chassis & Actuators)",
        "items": [
            {
                "name": "โครงหุ่นยนต์ตีนตะขาบ หรือ ล้อ Mecanum 4WD พร้อมมอเตอร์เกียร์ TT/N20",
                "role": "ฐานหุ่นยนต์ Rover ลุยได้ทุกพื้นผิว หมุนตัว 360 องศาอยู่กับที่ได้",
                "price_thb": "450 - 850 ฿",
                "badge": "CHASSIS",
            },
            {
                "name": "บอร์ดขับมอเตอร์ TB6612FNG (ดีกว่า L298N ตัวเล็ก ไม่ร้อน ประหยัดไฟ)",
                "role": "ควบคุมความเร็ว PWM และทิศทางล้อซ้าย-ขวาอย่างละเอียด",
                "price_thb": "65 - 95 ฿",
                "badge": "MOTOR DRIVER",
            },
            {
                "name": "ชุดขาจับกล้อง Pan-Tilt 2 แกน + เซอร์โวมอเตอร์ MG90S (เฟืองโลหะ) x 2 ตัว",
                "role": "คอหุ่นยนต์สำหรับหันหน้าจอ OLED และกล้องมองซ้าย-ขวา ก้ม-เงยตามอารมณ์",
                "price_thb": "160 - 240 ฿",
                "badge": "SERVOS",
            },
        ],
    },
    {
        "category": "3. ระบบเซนเซอร์และพลังงาน (Sensors, Audio & Power)",
        "items": [
            {
                "name": "เซนเซอร์วัดระยะทางเลเซอร์ ToF (VL53L0X) หรือ Ultrasonic (HC-SR04)",
                "role": "ตรวจจับสิ่งกีดขวางข้างหน้าเพื่อหลบหลีกอัตโนมัติในโหมด Patrol",
                "price_thb": "45 - 120 ฿",
                "badge": "SENSOR",
            },
            {
                "name": "โมดูลขยายเสียงดิจิทัล MAX98357A I2S + ลำโพงจิ๋ว 3W",
                "role": "ให้หุ่นยนต์ส่งเสียงพูดโต้ตอบและเอฟเฟกต์เสียง Sci-Fi ได้จริง",
                "price_thb": "110 - 160 ฿",
                "badge": "AUDIO",
            },
            {
                "name": "รางถ่าน 18650 (2 ก้อน 7.4V-8.4V) + โมดูลแปลงไฟ Step-Down LM2596 (5V 3A)",
                "role": "จ่ายพลังงานแยกส่วนระหว่างมอเตอร์และบอร์ด ESP32 ไม่ให้ไฟตกเวลาออกตัวกระชาก",
                "price_thb": "180 - 280 ฿",
                "badge": "POWER",
            },
        ],
    },
]


class AegisHTTPHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=STATIC_DIR, **kwargs)

    def log_message(self, format, *args):
        pass

    def _send_json(self, data, status=200):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path == "/api/state":
            self._send_json({"ok": True, "state": ROBOT.get_state()})
            return

        if path == "/api/logs":
            conn = get_db()
            logs = [dict(r) for r in conn.execute("SELECT * FROM logs ORDER BY id DESC LIMIT 40").fetchall()]
            chats = [dict(r) for r in conn.execute("SELECT * FROM chat_history ORDER BY id DESC LIMIT 20").fetchall()]
            conn.close()
            self._send_json({"ok": True, "logs": logs, "chats": list(reversed(chats))})
            return

        if path == "/api/hardware":
            self._send_json({
                "ok": True,
                "bom": HARDWARE_BOM,
                "firmware": generate_esp32_firmware(),
                "settings": get_settings(),
            })
            return

        return super().do_GET()

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        length = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
        try:
            body = json.loads(raw)
        except Exception:
            body = {}

        if path == "/api/command":
            state = ROBOT.apply_command(body)
            act = body.get("action", "cmd")
            if act not in ("drive", "head"):
                add_log("OPERATOR", f"Executed [{act.upper()}] -> Mode:{state['mode']} Emotion:{state['emotion']}")
            self._send_json({"ok": True, "state": state})
            return

        if path == "/api/ai/command":
            text = str(body.get("text", "")).strip()
            if not text:
                self._send_json({"ok": False, "error": "Empty command"}, 400)
                return
            result = process_ai_robot_command(text)
            self._send_json(result)
            return

        if path == "/api/esp32/sync":
            body["action"] = "esp32_telemetry"
            state = ROBOT.apply_command(body)
            self._send_json({
                "ok": True,
                "speed_left": int(state["speed_left"]),
                "speed_right": int(state["speed_right"]),
                "head_pan": int(state["head_pan"]),
                "head_tilt": int(state["head_tilt"]),
                "emotion": state["emotion"],
                "oled_text": state["oled_text"],
                "headlight": state["headlight"],
                "laser_turret": state["laser_turret"],
            })
            return

        if path == "/api/settings":
            conn = get_db()
            for k, v in body.items():
                conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (str(k), str(v)))
            conn.commit()
            conn.close()
            add_log("SYSTEM", "Updated system & Wi-Fi firmware settings")
            self._send_json({"ok": True, "settings": get_settings(), "firmware": generate_esp32_firmware()})
            return

        self._send_json({"ok": False, "error": "Not found"}, 404)


if __name__ == "__main__":
    os.makedirs(STATIC_DIR, exist_ok=True)
    init_db()
    add_log("SYSTEM", f"A.E.G.I.S. Rover Command Center initialized on port {PORT}")
    server = ThreadingHTTPServer(("0.0.0.0", PORT), AegisHTTPHandler)
    print(f"🚀 A.E.G.I.S. AI Rover Bot Simulator & Command Center running at http://localhost:{PORT}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down A.E.G.I.S. server...")
        server.server_close()
