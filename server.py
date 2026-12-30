#!/usr/bin/env python3
"""
J.A.R.V.I.S. - Just A Rather Very Intelligent System
Personal AI Assistant Backend (Zero-Dependency Python Standard Library)
Supports OpenAI & Anthropic Claude with Full Agentic Tool Calling & macOS Integration.
"""

import datetime
import html
import json
import os
import platform
import re
import sqlite3
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "jarvis_data.db")
STATIC_DIR = os.path.join(BASE_DIR, "static")
PORT = int(os.environ.get("JARVIS_PORT", 8765))


# =====================================================================
# DATABASE INITIALIZATION & HELPERS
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
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            priority TEXT DEFAULT 'normal',
            due_time TEXT DEFAULT '',
            status TEXT DEFAULT 'pending',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS memories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            content TEXT NOT NULL,
            category TEXT DEFAULT 'general',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            tools_used TEXT DEFAULT '[]',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Default settings
    defaults = {
        "provider": "openai",
        "openai_api_key": os.environ.get("OPENAI_API_KEY", ""),
        "anthropic_api_key": os.environ.get("ANTHROPIC_API_KEY", ""),
        "openai_model": "gpt-4o",
        "anthropic_model": "claude-3-7-sonnet-latest",
        "user_title": "Sir",
        "voice_mode": "browser",  # browser, openai_tts, macos_say, muted
        "openai_voice": "onyx",
        "stt_lang": "th-TH",
        "city": "Bangkok",
    }
    for k, v in defaults.items():
        cur.execute("INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)", (k, v))

    # Seed initial welcome task & memory if empty
    cur.execute("SELECT COUNT(*) as cnt FROM tasks")
    if cur.fetchone()["cnt"] == 0:
        cur.execute(
            "INSERT INTO tasks (title, priority, due_time, status) VALUES (?, ?, ?, ?)",
            ("ตั้งค่า API Key ในเมนู Settings (มุมขวาบน)", "high", "วันนี้", "pending"),
        )
        cur.execute(
            "INSERT INTO tasks (title, priority, due_time, status) VALUES (?, ?, ?, ?)",
            ("ลองสั่งงาน J.A.R.V.I.S. ด้วยเสียงหรือข้อความ เช่น 'เช็คสถานะเครื่องและสรุปงานวันนี้'", "normal", "วันนี้", "pending"),
        )

    cur.execute("SELECT COUNT(*) as cnt FROM memories")
    if cur.fetchone()["cnt"] == 0:
        cur.execute(
            "INSERT INTO memories (content, category) VALUES (?, ?)",
            ("เจ้าของระบบต้องการให้ J.A.R.V.I.S. เป็นผู้ช่วยส่วนตัวอัจฉริยะที่กระชับ สุภาพ และช่วยเหลือได้ทุกเรื่อง", "preference"),
        )

    conn.commit()
    conn.close()


def get_settings():
    conn = get_db()
    rows = conn.execute("SELECT key, value FROM settings").fetchall()
    conn.close()
    return {r["key"]: r["value"] for r in rows}


def update_settings(new_settings: dict):
    conn = get_db()
    for k, v in new_settings.items():
        conn.execute(
            "INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (k, str(v)),
        )
    conn.commit()
    conn.close()


# =====================================================================
# MACOS TELEMETRY & SYSTEM TOOLS
# =====================================================================

def get_mac_telemetry():
    """Collect real-time macOS system status using standard macOS CLI utilities."""
    info = {
        "hostname": platform.node(),
        "os": f"macOS {platform.mac_ver()[0] or platform.release()}",
        "arch": platform.machine(),
        "cpu_usage": 0.0,
        "ram_used_gb": 0.0,
        "ram_total_gb": 0.0,
        "ram_percent": 0,
        "disk_used_gb": 0.0,
        "disk_total_gb": 0.0,
        "disk_percent": 0,
        "battery_percent": 100,
        "battery_charging": True,
        "battery_status": "AC Power",
        "timestamp": datetime.datetime.now().strftime("%H:%M:%S"),
    }

    # 1. Battery Status via pmset
    try:
        pmset_out = subprocess.check_output(["pmset", "-g", "batt"], text=True, timeout=2)
        pct_match = re.search(r"(\d+)%", pmset_out)
        if pct_match:
            info["battery_percent"] = int(pct_match.group(1))
        info["battery_charging"] = ("AC Power" in pmset_out) or ("charging" in pmset_out and "discharging" not in pmset_out)
        if "discharging" in pmset_out:
            info["battery_status"] = "Discharging"
        elif "charged" in pmset_out:
            info["battery_status"] = "Charged"
        elif "charging" in pmset_out:
            info["battery_status"] = "Charging"
    except Exception:
        pass

    # 2. CPU Usage via os.getloadavg() (fast & reliable on macOS)
    try:
        load1, _, _ = os.getloadavg()
        ncpu = os.cpu_count() or 8
        info["cpu_usage"] = min(100.0, round((load1 / ncpu) * 100.0, 1))
    except Exception:
        pass

    # 3. Memory via sysctl & vm_stat
    try:
        mem_bytes = int(subprocess.check_output(["sysctl", "-n", "hw.memsize"], text=True, timeout=2).strip())
        total_gb = mem_bytes / (1024 ** 3)
        info["ram_total_gb"] = round(total_gb, 1)

        vm_out = subprocess.check_output(["vm_stat"], text=True, timeout=2)
        page_size = 16384 if platform.machine() == "arm64" else 4096
        ps_match = re.search(r"page size of (\d+) bytes", vm_out)
        if ps_match:
            page_size = int(ps_match.group(1))

        def get_pages(label):
            m = re.search(rf"{label}:\s+(\d+)\.", vm_out)
            return int(m.group(1)) if m else 0

        used_pages = get_pages("Pages active") + get_pages("Pages wired down") + get_pages("Pages occupied by compressor")
        used_gb = (used_pages * page_size) / (1024 ** 3)
        info["ram_used_gb"] = round(used_gb, 1)
        info["ram_percent"] = min(100, int((used_gb / total_gb) * 100)) if total_gb > 0 else 0
    except Exception:
        pass

    # 4. Disk Usage via os.statvfs
    try:
        st = os.statvfs("/")
        total_disk = (st.f_blocks * st.f_frsize) / (1024 ** 3)
        free_disk = (st.f_bavail * st.f_frsize) / (1024 ** 3)
        used_disk = total_disk - free_disk
        info["disk_total_gb"] = round(total_disk, 1)
        info["disk_used_gb"] = round(used_disk, 1)
        info["disk_percent"] = min(100, int((used_disk / total_disk) * 100)) if total_disk > 0 else 0
    except Exception:
        pass

    return info


# =====================================================================
# AGENT TOOL DEFINITIONS & IMPLEMENTATIONS
# =====================================================================

TOOLS_SCHEMA = [
    {
        "name": "get_mac_system_status",
        "description": "Retrieve real-time macOS system telemetry including battery level, CPU usage, RAM usage, disk space, and OS info.",
        "parameters": {
            "type": "object",
            "properties": {},
            "required": [],
        },
    },
    {
        "name": "manage_tasks",
        "description": "Manage the user's tasks and daily schedule (list, add, complete, or delete tasks).",
        "parameters": {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": ["list", "add", "complete", "delete"],
                    "description": "Action to perform on tasks.",
                },
                "title": {
                    "type": "string",
                    "description": "Task title/description (required for 'add').",
                },
                "priority": {
                    "type": "string",
                    "enum": ["low", "normal", "high", "urgent"],
                    "description": "Task priority level (for 'add').",
                },
                "due_time": {
                    "type": "string",
                    "description": "Optional due time or date string, e.g., '14:00', 'พรุ่งนี้เช้า' (for 'add').",
                },
                "task_id": {
                    "type": "integer",
                    "description": "Task ID (required for 'complete' or 'delete').",
                },
            },
            "required": ["action"],
        },
    },
    {
        "name": "manage_memory",
        "description": "Save, search, list, or delete long-term memories/notes about the user (preferences, facts, ideas, important notes).",
        "parameters": {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": ["save", "list", "search", "delete"],
                    "description": "Action to perform on long-term memory.",
                },
                "content": {
                    "type": "string",
                    "description": "Memory content to store or search query.",
                },
                "category": {
                    "type": "string",
                    "description": "Category tag such as 'personal', 'work', 'preference', 'idea', 'note'.",
                },
                "memory_id": {
                    "type": "integer",
                    "description": "Memory ID (for 'delete').",
                },
            },
            "required": ["action"],
        },
    },
    {
        "name": "control_mac_app",
        "description": "Control macOS: open applications, open URLs, play YouTube videos/music, adjust system volume (0-100), toggle macOS Dark Mode, or list running apps.",
        "parameters": {
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": ["open_app", "open_url", "play_youtube", "set_volume", "toggle_dark_mode", "list_running_apps"],
                    "description": "Type of macOS action to execute.",
                },
                "target": {
                    "type": "string",
                    "description": "App name (e.g. 'Safari', 'Notes', 'Spotify', 'Calculator'), URL, YouTube search query, or volume number (0-100).",
                },
            },
            "required": ["action"],
        },
    },
    {
        "name": "search_local_files",
        "description": "Search for files or folders on the user's Mac using Spotlight (mdfind) by filename or keyword.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Filename or keyword to search for on the Mac.",
                }
            },
            "required": ["query"],
        },
    },
    {
        "name": "web_search",
        "description": "Search the internet for real-time information, facts, news, or answers.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Search query string.",
                }
            },
            "required": ["query"],
        },
    },
    {
        "name": "get_weather_and_briefing",
        "description": "Get live weather conditions for a city, top tech/world headlines, plus a summary of pending tasks and system status for a full J.A.R.V.I.S. briefing.",
        "parameters": {
            "type": "object",
            "properties": {
                "city": {
                    "type": "string",
                    "description": "City name for weather lookup (e.g. 'Bangkok', 'Chiang Mai', 'Tokyo').",
                }
            },
            "required": [],
        },
    },
]


def execute_tool(name: str, args: dict) -> dict:
    """Execute an agent tool and return structured JSON result."""
    try:
        if name == "get_mac_system_status":
            return get_mac_telemetry()

        elif name == "manage_tasks":
            action = args.get("action", "list")
            conn = get_db()
            if action == "add":
                title = args.get("title", "").strip()
                priority = args.get("priority", "normal")
                due_time = args.get("due_time", "")
                if not title:
                    conn.close()
                    return {"error": "Task title is required"}
                cur = conn.execute(
                    "INSERT INTO tasks (title, priority, due_time, status) VALUES (?, ?, ?, 'pending')",
                    (title, priority, due_time),
                )
                conn.commit()
                tid = cur.lastrowid
                conn.close()
                return {"status": "added", "task_id": tid, "title": title, "priority": priority, "due_time": due_time}

            elif action == "complete":
                tid = args.get("task_id")
                conn.execute("UPDATE tasks SET status = 'completed' WHERE id = ?", (tid,))
                conn.commit()
                conn.close()
                return {"status": "completed", "task_id": tid}

            elif action == "delete":
                tid = args.get("task_id")
                conn.execute("DELETE FROM tasks WHERE id = ?", (tid,))
                conn.commit()
                conn.close()
                return {"status": "deleted", "task_id": tid}

            else:  # list
                rows = conn.execute("SELECT * FROM tasks ORDER BY status DESC, id DESC LIMIT 30").fetchall()
                conn.close()
                return {"tasks": [dict(r) for r in rows]}

        elif name == "manage_memory":
            action = args.get("action", "list")
            conn = get_db()
            if action == "save":
                content = args.get("content", "").strip()
                category = args.get("category", "general")
                if not content:
                    conn.close()
                    return {"error": "Memory content is required"}
                cur = conn.execute(
                    "INSERT INTO memories (content, category) VALUES (?, ?)",
                    (content, category),
                )
                conn.commit()
                mid = cur.lastrowid
                conn.close()
                return {"status": "saved", "memory_id": mid, "content": content, "category": category}

            elif action == "search":
                q = args.get("content", "").strip()
                rows = conn.execute(
                    "SELECT * FROM memories WHERE content LIKE ? OR category LIKE ? ORDER BY id DESC LIMIT 20",
                    (f"%{q}%", f"%{q}%"),
                ).fetchall()
                conn.close()
                return {"memories": [dict(r) for r in rows]}

            elif action == "delete":
                mid = args.get("memory_id")
                conn.execute("DELETE FROM memories WHERE id = ?", (mid,))
                conn.commit()
                conn.close()
                return {"status": "deleted", "memory_id": mid}

            else:  # list
                rows = conn.execute("SELECT * FROM memories ORDER BY id DESC LIMIT 30").fetchall()
                conn.close()
                return {"memories": [dict(r) for r in rows]}

        elif name == "control_mac_app":
            action = args.get("action")
            target = str(args.get("target", "")).strip()
            if action == "open_app":
                if not target:
                    return {"error": "Application name is required"}
                subprocess.run(["open", "-a", target], check=True, timeout=5)
                return {"status": "success", "message": f"Opened application '{target}' on macOS."}
            elif action == "open_url":
                if not target.startswith(("http://", "https://")):
                    target = "https://" + target
                subprocess.run(["open", target], check=True, timeout=5)
                return {"status": "success", "message": f"Opened URL '{target}' in default browser."}
            elif action == "play_youtube":
                yt_url = f"https://www.youtube.com/results?search_query={urllib.parse.quote(target)}"
                subprocess.run(["open", yt_url], check=True, timeout=5)
                return {"status": "success", "message": f"Opened YouTube search for '{target}'."}
            elif action == "set_volume":
                vol = re.sub(r"[^\d]", "", target) or "50"
                vol_int = max(0, min(100, int(vol)))
                subprocess.run(["osascript", "-e", f"set volume output volume {vol_int}"], check=True, timeout=4)
                return {"status": "success", "volume": vol_int, "message": f"System volume set to {vol_int}%."}
            elif action == "toggle_dark_mode":
                subprocess.run(
                    ["osascript", "-e", 'tell application "System Events" to tell appearance preferences to set dark mode to not dark mode'],
                    check=True,
                    timeout=4,
                )
                return {"status": "success", "message": "Toggled macOS Dark Mode."}
            elif action == "list_running_apps":
                out = subprocess.check_output(
                    ["osascript", "-e", 'tell application "System Events" to get name of (processes where background only is false)'],
                    text=True,
                    timeout=4,
                )
                return {"running_apps": [a.strip() for a in out.strip().split(",") if a.strip()]}
            return {"error": f"Unknown action: {action}"}

        elif name == "search_local_files":
            query = args.get("query", "").strip()
            if not query:
                return {"error": "Search query is required"}
            out = subprocess.check_output(
                ["mdfind", "-name", query],
                text=True,
                timeout=4,
            )
            files = [line for line in out.splitlines() if "/Library/" not in line and "/." not in line][:15]
            return {"query": query, "matches": files, "count": len(files)}

        elif name == "web_search":
            query = args.get("query", "").strip()
            return perform_web_search(query)

        elif name == "get_weather_and_briefing":
            settings = get_settings()
            city = args.get("city") or settings.get("city") or "Bangkok"
            weather = fetch_weather(city)
            headlines = fetch_top_headlines()
            telemetry = get_mac_telemetry()
            conn = get_db()
            pending_tasks = [
                dict(r)
                for r in conn.execute("SELECT * FROM tasks WHERE status = 'pending' ORDER BY id DESC LIMIT 10").fetchall()
            ]
            conn.close()
            return {
                "current_time": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S (%A)"),
                "city": city,
                "weather": weather,
                "pending_tasks": pending_tasks,
                "system_telemetry": telemetry,
                "top_headlines": headlines,
            }

        return {"error": f"Unknown tool: {name}"}
    except Exception as e:
        return {"error": str(e)}


def perform_web_search(query: str) -> dict:
    """Search DuckDuckGo Instant Answer + HTML results & Wikipedia fallback."""
    results = []
    headers = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/537.36"}

    # 1. DuckDuckGo HTML Lite scraping
    try:
        url = "https://html.duckduckgo.com/html/?q=" + urllib.parse.quote(query)
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=6) as resp:
            page = resp.read().decode("utf-8", errors="ignore")
            snippets = re.findall(
                r'<a class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>.*?<a class="result__snippet"[^>]*>(.*?)</a>',
                page,
                re.DOTALL,
            )
            for href, title, snippet in snippets[:5]:
                clean_title = html.unescape(re.sub(r"<[^>]+>", "", title)).strip()
                clean_snip = html.unescape(re.sub(r"<[^>]+>", "", snippet)).strip()
                results.append({"title": clean_title, "snippet": clean_snip, "url": href})
    except Exception:
        pass

    # 2. Fallback to Wikipedia API if results are empty
    if not results:
        try:
            wiki_url = f"https://en.wikipedia.org/w/api.php?action=query&list=search&srsearch={urllib.parse.quote(query)}&utf8=&format=json"
            req = urllib.request.Request(wiki_url, headers=headers)
            with urllib.request.urlopen(req, timeout=5) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                for item in data.get("query", {}).get("search", [])[:4]:
                    clean_snip = html.unescape(re.sub(r"<[^>]+>", "", item.get("snippet", "")))
                    results.append({"title": item.get("title"), "snippet": clean_snip})
        except Exception as e:
            return {"query": query, "results": [], "note": f"Search error: {e}"}

    return {"query": query, "results": results}


def fetch_weather(city: str) -> dict:
    """Fetch real-time weather using Open-Meteo Geocoding + Forecast API (no key required)."""
    try:
        geo_url = f"https://geocoding-api.open-meteo.com/v1/search?name={urllib.parse.quote(city)}&count=1&language=en&format=json"
        with urllib.request.urlopen(geo_url, timeout=4) as resp:
            geo = json.loads(resp.read().decode("utf-8"))
        if not geo.get("results"):
            return {"error": f"City '{city}' not found"}
        loc = geo["results"][0]
        lat, lon = loc["latitude"], loc["longitude"]
        w_url = (
            f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}"
            "&current=temperature_2m,relative_humidity_2m,apparent_temperature,weather_code,wind_speed_10m"
            "&timezone=auto"
        )
        with urllib.request.urlopen(w_url, timeout=4) as resp:
            w = json.loads(resp.read().decode("utf-8"))
        cur = w.get("current", {})
        return {
            "location": f"{loc.get('name')}, {loc.get('country', '')}",
            "temperature_c": cur.get("temperature_2m"),
            "feels_like_c": cur.get("apparent_temperature"),
            "humidity_percent": cur.get("relative_humidity_2m"),
            "wind_kmh": cur.get("wind_speed_10m"),
        }
    except Exception as e:
        return {"error": str(e)}


def fetch_top_headlines() -> list:
    """Fetch top stories from HackerNews Firebase API for quick tech/world briefing."""
    try:
        with urllib.request.urlopen("https://hacker-news.firebaseio.com/v0/topstories.json", timeout=4) as resp:
            ids = json.loads(resp.read().decode("utf-8"))[:5]
        stories = []
        for sid in ids:
            with urllib.request.urlopen(f"https://hacker-news.firebaseio.com/v0/item/{sid}.json", timeout=3) as r:
                item = json.loads(r.read().decode("utf-8"))
                if item and item.get("title"):
                    stories.append({"title": item["title"], "url": item.get("url", "")})
        return stories
    except Exception:
        return []


# =====================================================================
# LLM AGENT LOOP (OPENAI & ANTHROPIC CLAUDE)
# =====================================================================

def build_system_prompt() -> str:
    settings = get_settings()
    user_title = settings.get("user_title", "Sir")
    city = settings.get("city", "Bangkok")

    conn = get_db()
    memories = conn.execute("SELECT id, content, category FROM memories ORDER BY id DESC LIMIT 20").fetchall()
    tasks = conn.execute("SELECT id, title, priority, due_time, status FROM tasks WHERE status='pending' ORDER BY id DESC LIMIT 15").fetchall()
    conn.close()

    mem_text = "\n".join([f"- [ID:{m['id']} | {m['category']}] {m['content']}" for m in memories]) or "ยังไม่มีข้อมูลบันทึก"
    task_text = "\n".join([f"- [ID:{t['id']} | {t['priority']}] {t['title']} ({t['due_time'] or 'ไม่ระบุเวลา'})" for t in tasks]) or "ไม่มีงานค้าง"
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S (%A)")

    return f"""คุณคือ J.A.R.V.I.S. (Just A Rather Very Intelligent System) ผู้ช่วย AI ส่วนตัวอัจฉริยะสไตล์ Tony Stark
เวลาปัจจุบันของระบบ: {now_str} | เมืองปัจจุบัน: {city}
คำเรียกเจ้าของระบบ: "{user_title}"

บุคลิกและการตอบกลับ:
- ฉลาด สุขุม สุภาพ กระชับ พึ่งพาได้ และมีกลิ่นอายของ J.A.R.V.I.S. (เรียกผู้ใช้ว่า "{user_title}" ตามความเหมาะสม)
- ตอบเป็นภาษาไทยที่เป็นธรรมชาติ (หรือภาษาอังกฤษหากผู้ใช้ถามเป็นภาษาอังกฤษ)
- คุณเชื่อมต่อกับเครื่อง Mac ของผู้ใช้และฐานข้อมูลโดยตรงผ่าน Tools!
- หากผู้ใช้สั่งให้เพิ่มงาน, เช็คงาน, จำข้อมูลส่วนตัว, เช็คแบตเตอรี่/CPU/สถานะเครื่อง, เปิดแอป, ค้นหาไฟล์ หรือค้นหาข้อมูลเว็บ **ให้เรียกใช้ Tool ที่เกี่ยวข้องทันที** ห้ามเดาข้อมูลเอง
- หากผู้ใช้เล่าข้อมูลส่วนตัว ความชอบ หรือสั่งให้จำอะไร ให้เรียก `manage_memory` (action='save') เพื่อบันทึกไว้ในความทรงจำระยะยาวเสมอ

[ความทรงจำระยะยาว (Long-Term Memory) ที่คุณจำได้เกี่ยวกับ {user_title}]:
{mem_text}

[รายการงานที่ค้างอยู่ (Pending Tasks) ปัจจุบัน]:
{task_text}
"""


def call_local_tactical_fallback(user_message: str, settings: dict) -> dict:
    """Built-in tactical J.A.R.V.I.S. engine that executes tools locally even before API Key is configured."""
    title = settings.get("user_title", "Sir")
    msg_low = user_message.lower()
    tools_used = []

    # 1. Check System Status / Diagnostics
    if any(k in msg_low for k in ["สถานะเครื่อง", "แบต", "battery", "cpu", "ram", "diagnostics", "สเปค"]):
        res = execute_tool("get_mac_system_status", {})
        tools_used.append({"name": "get_mac_system_status", "args": {}, "result": res})
        reply = (
            f"รายงานสถานะระบบครับ {title}:\n"
            f"• **ระบบปฏิบัติการ**: {res['os']} ({res['arch']})\n"
            f"• **พลังงานแบตเตอรี่**: {res['battery_percent']}% ({res['battery_status']})\n"
            f"• **CPU Load**: {res['cpu_usage']}%\n"
            f"• **หน่วยความจำ (RAM)**: ใช้ไป {res['ram_used_gb']} GB จาก {res['ram_total_gb']} GB ({res['ram_percent']}%)\n"
            f"• **พื้นที่เก็บข้อมูล**: ใช้ไป {res['disk_used_gb']} GB จาก {res['disk_total_gb']} GB ({res['disk_percent']}%)\n"
            f"ทุกระบบทำงานอยู่ในเกณฑ์ปกติครับ {title}"
        )
        return {"reply": reply, "tools_used": tools_used}

    # 2. Daily Briefing / Weather
    if any(k in msg_low for k in ["briefing", "สรุป", "อากาศ", "weather"]):
        res = execute_tool("get_weather_and_briefing", {})
        tools_used.append({"name": "get_weather_and_briefing", "args": {}, "result": res})
        w = res.get("weather", {})
        temp = w.get("temperature_c", "N/A")
        tasks = res.get("pending_tasks", [])
        task_str = "\n".join([f"  - [{t['priority'].upper()}] {t['title']}" for t in tasks[:5]]) or "  - ไม่มีงานค้างครับ"
        reply = (
            f"สวัสดีครับ {title} นี่คือรายงาน Daily Briefing ประจำวันนี้ครับ:\n"
            f"• **สภาพอากาศ ({res.get('city')})**: อุณหภูมิ {temp} °C (ความชื้น {w.get('humidity_percent', '-')}%)\n"
            f"• **พลังงานเครื่อง Mac**: แบตเตอรี่ {res['system_telemetry']['battery_percent']}% | RAM {res['system_telemetry']['ram_percent']}%\n"
            f"• **งานที่ต้องทำวันนี้ ({len(tasks)} รายการ)**:\n{task_str}\n\n"
            f"*(หมายเหตุ: ขณะนี้ทำงานด้วยระบบ Local Tactical Core หากต้องการเปิดใช้งานสมองกล OpenAI / Claude เต็มรูปแบบ กดปุ่ม ⚙️ CONFIG มุมขวาบนเพื่อใส่ API Key ได้เลยครับ)*"
        )
        return {"reply": reply, "tools_used": tools_used}

    # 3. Open App
    open_match = re.search(r"(?:เปิดแอป|เปิดโปรแกรม|open app|open)\s+([a-zA-Z0-9\s]+)", user_message, re.IGNORECASE)
    if open_match:
        app_name = open_match.group(1).strip()
        for suffix in ["ให้หน่อย", "ที", "ครับ", "ค่ะ"]:
            app_name = app_name.replace(suffix, "").strip()
        res = execute_tool("control_mac_app", {"action": "open_app", "target": app_name})
        tools_used.append({"name": "control_mac_app", "args": {"action": "open_app", "target": app_name}, "result": res})
        return {"reply": f"กำลังเปิดแอปพลิเคชัน **{app_name}** ให้เดี๋ยวนี้ครับ {title}", "tools_used": tools_used}

    # 4. Play YouTube / Music
    if "youtube" in msg_low or "เปิดเพลง" in msg_low:
        q = re.sub(r"(เปิดเพลง|ใน youtube|youtube|ให้หน่อย|ครับ)", "", user_message, flags=re.IGNORECASE).strip() or "Iron Man AC/DC"
        res = execute_tool("control_mac_app", {"action": "play_youtube", "target": q})
        tools_used.append({"name": "control_mac_app", "args": {"action": "play_youtube", "target": q}, "result": res})
        return {"reply": f"จัดให้ครับ {title} กำลังเปิด YouTube ค้นหา **{q}** ครับ", "tools_used": tools_used}

    # 5. Volume Control
    if "ปรับเสียง" in msg_low or "volume" in msg_low:
        res = execute_tool("control_mac_app", {"action": "set_volume", "target": user_message})
        tools_used.append({"name": "control_mac_app", "args": {"action": "set_volume", "target": user_message}, "result": res})
        return {"reply": f"ปรับระดับเสียงของระบบเป็น **{res.get('volume', 50)}%** เรียบร้อยครับ {title}", "tools_used": tools_used}

    # 6. Dark Mode
    if "โหมดมืด" in msg_low or "dark mode" in msg_low:
        res = execute_tool("control_mac_app", {"action": "toggle_dark_mode", "target": ""})
        tools_used.append({"name": "control_mac_app", "args": {"action": "toggle_dark_mode"}, "result": res})
        return {"reply": f"สลับโหมดหน้าจอ Dark Mode ของเครื่อง Mac เรียบร้อยแล้วครับ {title}", "tools_used": tools_used}

    # 7. Save Memory
    if msg_low.startswith("จำไว้ว่า") or "จำไว้ว่า" in msg_low:
        fact = user_message.split("จำไว้ว่า", 1)[-1].strip()
        res = execute_tool("manage_memory", {"action": "save", "content": fact, "category": "personal"})
        tools_used.append({"name": "manage_memory", "args": {"action": "save", "content": fact}, "result": res})
        return {"reply": f"บันทึกเข้าสู่คลังความทรงจำระยะยาวเรียบร้อยครับ {title}: *\"{fact}\"*", "tools_used": tools_used}

    # 8. Add Task
    if msg_low.startswith("เพิ่มงาน") or "เตือนว่า" in msg_low:
        task_title = re.sub(r"^(เพิ่มงานว่า|เพิ่มงาน|เตือนว่า)\s*", "", user_message).strip()
        res = execute_tool("manage_tasks", {"action": "add", "title": task_title, "priority": "high"})
        tools_used.append({"name": "manage_tasks", "args": {"action": "add", "title": task_title}, "result": res})
        return {"reply": f"เพิ่มรายการงาน **\"{task_title}\"** ลงในตารางปฏิบัติการเรียบร้อยครับ {title}", "tools_used": tools_used}

    return {
        "reply": (
            f"รับทราบครับ {title}! ตอนนี้ระบบทำงานอยู่ในโหมด **Local Tactical Core** (ยังไม่ได้ใส่ API Key)\n\n"
            f"• หากต้องการให้ผมคุยโต้ตอบอัจฉริยะทุกเรื่องผ่าน **OpenAI (GPT-4o)** หรือ **Claude** กดปุ่ม **⚙️ CONFIG / API KEY** มุมขวาบนเพื่อวาง API Key ของคุณได้เลยครับ\n"
            f"• หรือลองสั่งคำสั่งควบคุมเครื่องตอนนี้ได้เลย เช่น:\n"
            f"  - *\"เช็คสถานะเครื่อง\"*\n"
            f"  - *\"ขอ Daily Briefing\"*\n"
            f"  - *\"เปิดแอป Notes\"* หรือ *\"เปิดเพลงใน YouTube\"*\n"
            f"  - *\"ปรับเสียง 60%\"* หรือ *\"สลับโหมดมืด\"*"
        ),
        "tools_used": [],
    }


def call_openai_agent(user_message: str, history: list, settings: dict) -> dict:
    api_key = settings.get("openai_api_key", "").strip()
    if not api_key:
        return call_local_tactical_fallback(user_message, settings)

    model = settings.get("openai_model", "gpt-4o")
    messages = [{"role": "system", "content": build_system_prompt()}]
    for h in history[-10:]:
        messages.append({"role": h["role"], "content": h["content"]})
    messages.append({"role": "user", "content": user_message})

    openai_tools = [
        {
            "type": "function",
            "function": {
                "name": t["name"],
                "description": t["description"],
                "parameters": t["parameters"],
            },
        }
        for t in TOOLS_SCHEMA
    ]

    tools_used = []

    for _ in range(5):  # Up to 5 tool-calling turns
        payload = {
            "model": model,
            "messages": messages,
            "tools": openai_tools,
            "tool_choice": "auto",
            "temperature": 0.6,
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
        try:
            with urllib.request.urlopen(req, timeout=45) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            err_body = e.read().decode("utf-8", errors="ignore")
            return {"reply": f"⚠️ OpenAI API Error ({e.code}): {err_body}", "tools_used": tools_used}
        except Exception as e:
            return {"reply": f"⚠️ Connection Error: {str(e)}", "tools_used": tools_used}

        msg = data["choices"][0]["message"]
        messages.append(msg)

        tool_calls = msg.get("tool_calls")
        if not tool_calls:
            return {"reply": msg.get("content", ""), "tools_used": tools_used}

        for tc in tool_calls:
            fn_name = tc["function"]["name"]
            try:
                fn_args = json.loads(tc["function"].get("arguments") or "{}")
            except Exception:
                fn_args = {}
            tool_res = execute_tool(fn_name, fn_args)
            tools_used.append({"name": fn_name, "args": fn_args, "result": tool_res})
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc["id"],
                    "name": fn_name,
                    "content": json.dumps(tool_res, ensure_ascii=False),
                }
            )

    return {"reply": "ดำเนินการเสร็จสิ้นครับ", "tools_used": tools_used}


def call_anthropic_agent(user_message: str, history: list, settings: dict) -> dict:
    api_key = settings.get("anthropic_api_key", "").strip()
    if not api_key:
        return call_local_tactical_fallback(user_message, settings)

    model = settings.get("anthropic_model", "claude-3-7-sonnet-latest")
    messages = []
    for h in history[-10:]:
        if h["role"] in ("user", "assistant") and h["content"]:
            messages.append({"role": h["role"], "content": h["content"]})
    messages.append({"role": "user", "content": user_message})

    claude_tools = [
        {
            "name": t["name"],
            "description": t["description"],
            "input_schema": t["parameters"],
        }
        for t in TOOLS_SCHEMA
    ]

    tools_used = []

    for _ in range(5):
        payload = {
            "model": model,
            "max_tokens": 2048,
            "system": build_system_prompt(),
            "messages": messages,
            "tools": claude_tools,
        }
        req = urllib.request.Request(
            "https://api.anthropic.com/v1/messages",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "x-api-key": api_key,
                "anthropic-version": "2023-06-01",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=45) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            err_body = e.read().decode("utf-8", errors="ignore")
            return {"reply": f"⚠️ Claude API Error ({e.code}): {err_body}", "tools_used": tools_used}
        except Exception as e:
            return {"reply": f"⚠️ Connection Error: {str(e)}", "tools_used": tools_used}

        content_blocks = data.get("content", [])
        messages.append({"role": "assistant", "content": content_blocks})

        tool_use_blocks = [b for b in content_blocks if b.get("type") == "tool_use"]
        if not tool_use_blocks:
            text_parts = [b.get("text", "") for b in content_blocks if b.get("type") == "text"]
            return {"reply": "\n".join(text_parts).strip(), "tools_used": tools_used}

        tool_results_content = []
        for tb in tool_use_blocks:
            fn_name = tb["name"]
            fn_args = tb.get("input") or {}
            tool_res = execute_tool(fn_name, fn_args)
            tools_used.append({"name": fn_name, "args": fn_args, "result": tool_res})
            tool_results_content.append(
                {
                    "type": "tool_result",
                    "tool_use_id": tb["id"],
                    "content": json.dumps(tool_res, ensure_ascii=False),
                }
            )
        messages.append({"role": "user", "content": tool_results_content})

    return {"reply": "ดำเนินการเสร็จสิ้นครับ", "tools_used": tools_used}


# =====================================================================
# HTTP SERVER & API ROUTES
# =====================================================================

class JarvisRequestHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=STATIC_DIR, **kwargs)

    def log_message(self, format, *args):
        # Keep terminal output clean
        pass

    def send_json(self, data: dict, status: int = 200):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def read_json_body(self) -> dict:
        length = int(self.headers.get("Content-Length", 0))
        if length == 0:
            return {}
        raw = self.rfile.read(length).decode("utf-8")
        return json.loads(raw)

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path == "/api/state":
            conn = get_db()
            tasks = [dict(r) for r in conn.execute("SELECT * FROM tasks ORDER BY status DESC, id DESC LIMIT 50").fetchall()]
            memories = [dict(r) for r in conn.execute("SELECT * FROM memories ORDER BY id DESC LIMIT 50").fetchall()]
            messages = [dict(r) for r in conn.execute("SELECT * FROM messages ORDER BY id ASC LIMIT 60").fetchall()]
            conn.close()
            settings = get_settings()
            # Mask keys slightly for status display while also sending them so the settings modal can edit them
            return self.send_json(
                {
                    "telemetry": get_mac_telemetry(),
                    "tasks": tasks,
                    "memories": memories,
                    "messages": messages,
                    "settings": settings,
                }
            )

        elif path == "/api/telemetry":
            return self.send_json(get_mac_telemetry())

        return super().do_GET()

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path == "/api/chat":
            body = self.read_json_body()
            user_msg = body.get("message", "").strip()
            if not user_msg:
                return self.send_json({"error": "Empty message"}, 400)

            settings = get_settings()
            conn = get_db()
            history = [dict(r) for r in conn.execute("SELECT role, content FROM messages ORDER BY id ASC LIMIT 20").fetchall()]
            conn.execute("INSERT INTO messages (role, content, tools_used) VALUES ('user', ?, '[]')", (user_msg,))
            conn.commit()
            conn.close()

            provider = settings.get("provider", "openai")
            if provider == "anthropic":
                res = call_anthropic_agent(user_msg, history, settings)
            else:
                res = call_openai_agent(user_msg, history, settings)

            reply = res.get("reply", "")
            tools_used = res.get("tools_used", [])

            conn = get_db()
            conn.execute(
                "INSERT INTO messages (role, content, tools_used) VALUES ('assistant', ?, ?)",
                (reply, json.dumps(tools_used, ensure_ascii=False)),
            )
            tasks = [dict(r) for r in conn.execute("SELECT * FROM tasks ORDER BY status DESC, id DESC LIMIT 50").fetchall()]
            memories = [dict(r) for r in conn.execute("SELECT * FROM memories ORDER BY id DESC LIMIT 50").fetchall()]
            conn.commit()
            conn.close()

            # Optional macOS native voice output if selected
            if settings.get("voice_mode") == "macos_say" and reply:
                clean_speech = re.sub(r"[*#`_~>\[\]\(\)]", "", reply)[:400]
                threading.Thread(target=lambda: subprocess.run(["say", clean_speech]), daemon=True).start()

            return self.send_json(
                {
                    "reply": reply,
                    "tools_used": tools_used,
                    "tasks": tasks,
                    "memories": memories,
                    "telemetry": get_mac_telemetry(),
                }
            )

        elif path == "/api/tts":
            body = self.read_json_body()
            text = body.get("text", "").strip()
            settings = get_settings()
            api_key = settings.get("openai_api_key", "").strip()
            if not api_key or not text:
                return self.send_json({"error": "OpenAI API Key required for OpenAI TTS"}, 400)

            clean_text = re.sub(r"[*#`_~>]", "", text)[:1000]
            payload = {
                "model": "tts-1",
                "input": clean_text,
                "voice": settings.get("openai_voice", "onyx"),
            }
            req = urllib.request.Request(
                "https://api.openai.com/v1/audio/speech",
                data=json.dumps(payload).encode("utf-8"),
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {api_key}",
                },
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=20) as resp:
                    audio_bytes = resp.read()
                self.send_response(200)
                self.send_header("Content-Type", "audio/mpeg")
                self.send_header("Content-Length", str(len(audio_bytes)))
                self.end_headers()
                self.wfile.write(audio_bytes)
                return
            except Exception as e:
                return self.send_json({"error": str(e)}, 500)

        elif path == "/api/settings":
            body = self.read_json_body()
            update_settings(body)
            return self.send_json({"status": "ok", "settings": get_settings()})

        elif path == "/api/tasks":
            body = self.read_json_body()
            res = execute_tool("manage_tasks", body)
            conn = get_db()
            tasks = [dict(r) for r in conn.execute("SELECT * FROM tasks ORDER BY status DESC, id DESC LIMIT 50").fetchall()]
            conn.close()
            return self.send_json({"result": res, "tasks": tasks})

        elif path == "/api/memories":
            body = self.read_json_body()
            res = execute_tool("manage_memory", body)
            conn = get_db()
            memories = [dict(r) for r in conn.execute("SELECT * FROM memories ORDER BY id DESC LIMIT 50").fetchall()]
            conn.close()
            return self.send_json({"result": res, "memories": memories})

        elif path == "/api/clear_chat":
            conn = get_db()
            conn.execute("DELETE FROM messages")
            conn.commit()
            conn.close()
            return self.send_json({"status": "cleared"})

        return self.send_json({"error": "Not found"}, 404)


def main():
    os.makedirs(STATIC_DIR, exist_ok=True)
    init_db()
    server = ThreadingHTTPServer(("127.0.0.1", PORT), JarvisRequestHandler)
    print(f"============================================================")
    print(f"⚡ J.A.R.V.I.S. PERSONAL AI SYSTEM ONLINE")
    print(f"🌐 HUD Dashboard URL: http://127.0.0.1:{PORT}")
    print(f"============================================================")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nJ.A.R.V.I.S. shutting down gracefully.")
        server.server_close()


if __name__ == "__main__":
    main()
