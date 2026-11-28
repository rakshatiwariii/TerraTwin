"""
TerraTwin Core Engine — Central SQLite state, automatic growth timelines,
calendar synchronization, 21-day turned compost timeline, unified checklists,
and horticultural Garden Health Report generator.
"""

from datetime import date, datetime, timedelta
import hashlib
import json
import sqlite3
from typing import Any, Dict, List, Optional, Tuple

import matplotlib.pyplot as plt
import pandas as pd

from compost_engine import analyze_mix, simulate_compost_21d
from plant_doctor_db import get_current_stage_for_plant, get_plant_growth_stages
from plants_db import PLANTS_DB

DB_FILE = "terratwin.db"

PLANT_EVENT_TYPES: List[str] = [
    "Watered plant",
    "Forgot to water plant",
    "Soil too dry",
    "Soil too wet",
    "Added compost",
    "Applied organic fertiliser",
    "Pest infestation",
    "Disease symptoms",
    "Yellowing leaves",
    "Wilting",
    "Poor growth",
    "Flowering observed",
    "Fruit formation",
    "Harvest completed",
    "Pruning",
    "Transplanting",
    "Added mulch",
    "Plant inspection",
    "Other plant problem",
]

CUSTOM_EVENT_TYPES: List[str] = [
    "Custom task",
    "Personal note",
    "Garden observation",
    "Reminder",
    "Event",
    "Appointment",
    "Custom recurring activity",
]

EVENT_CATEGORIES: List[str] = [
    "Plant care",
    "Plant problem",
    "Didn't water plants",
    "Compost",
    "Custom note / task",
]

CATEGORY_COLORS: Dict[str, str] = {
    "Plant care": "#344E41",
    "Plant problem": "#B84A39",
    "Didn't water plants": "#76543B",
    "Compost": "#606C38",
    "Custom note / task": "#4A6B7C",
}

MOOD_CONDITIONS: List[str] = [
    "🌿 Thriving",
    "☀️ Sunny & steady",
    "💧 Moist / Humid",
    "🥵 Heat / Dry stress",
    "🌧️ Overwatered / Soggy",
    "🐛 Pest / Leaf watch",
]

MATERIAL_LABELS: Dict[str, str] = {
    "Kitchen scraps": "Kitchen scraps",
    "Dry leaves": "Dry leaves",
    "Soiled cardboard": "Cardboard",
    "Straw": "Straw",
    "Crop stubble": "Crop residue",
    "Sawdust": "Sawdust",
    "Aged manure": "Aged manure",
    "Soil": "Soil",
}


def hash_pass(pw: str) -> str:
    return hashlib.sha256(pw.encode("utf-8")).hexdigest()


def init_db() -> None:
    try:
        with sqlite3.connect(DB_FILE) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    username TEXT PRIMARY KEY,
                    display_name TEXT NOT NULL,
                    garden_spot TEXT DEFAULT 'Terrace & Balcony',
                    password_hash TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS garden_plants (
                    plant_id TEXT PRIMARY KEY,
                    planted_on TEXT NOT NULL,
                    note TEXT DEFAULT '',
                    status TEXT DEFAULT 'Growing',
                    variety TEXT DEFAULT 'Standard variety',
                    container_type TEXT DEFAULT 'Pot / Grow bag',
                    climate_zone TEXT DEFAULT 'Warm / Subtropical',
                    season TEXT DEFAULT 'Autumn / Winter',
                    auto_schedule INTEGER DEFAULT 1,
                    paused INTEGER DEFAULT 0,
                    height_cm REAL DEFAULT 0.0,
                    photo_note TEXT DEFAULT '',
                    plant_color TEXT DEFAULT '#344E41'
                )
                """
            )
            # Safe schema migrations if upgrading an older database
            existing_cols = {
                row[1] for row in conn.execute("PRAGMA table_info(garden_plants)").fetchall()
            }
            migrations = [
                ("variety", "TEXT DEFAULT 'Standard variety'"),
                ("container_type", "TEXT DEFAULT 'Pot / Grow bag'"),
                ("climate_zone", "TEXT DEFAULT 'Warm / Subtropical'"),
                ("season", "TEXT DEFAULT 'Autumn / Winter'"),
                ("auto_schedule", "INTEGER DEFAULT 1"),
                ("paused", "INTEGER DEFAULT 0"),
                ("height_cm", "REAL DEFAULT 0.0"),
                ("photo_note", "TEXT DEFAULT ''"),
                ("plant_color", "TEXT DEFAULT '#344E41'"),
            ]
            for col_name, col_def in migrations:
                if col_name not in existing_cols:
                    conn.execute(f"ALTER TABLE garden_plants ADD COLUMN {col_name} {col_def}")

            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS completed_tasks (
                    task_key TEXT PRIMARY KEY,
                    done INTEGER NOT NULL DEFAULT 1,
                    updated_at TEXT DEFAULT ''
                )
                """
            )
            task_cols = {row[1] for row in conn.execute("PRAGMA table_info(completed_tasks)").fetchall()}
            if "updated_at" not in task_cols:
                conn.execute("ALTER TABLE completed_tasks ADD COLUMN updated_at TEXT DEFAULT ''")

            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS task_meta (
                    task_key TEXT PRIMARY KEY,
                    title_override TEXT DEFAULT '',
                    detail_override TEXT DEFAULT '',
                    priority TEXT DEFAULT 'Normal',
                    missed_reason TEXT DEFAULT '',
                    note TEXT DEFAULT '',
                    photo_name TEXT DEFAULT '',
                    postponed_to TEXT DEFAULT ''
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS reminders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    rem_date TEXT NOT NULL,
                    plant_label TEXT NOT NULL,
                    plant_id TEXT DEFAULT 'custom',
                    title TEXT NOT NULL,
                    detail TEXT DEFAULT '',
                    category TEXT DEFAULT 'Custom note / task',
                    event_type TEXT DEFAULT 'Custom task',
                    time_slot TEXT DEFAULT 'Morning',
                    start_time TEXT DEFAULT '',
                    end_time TEXT DEFAULT '',
                    all_day INTEGER DEFAULT 1,
                    priority TEXT DEFAULT 'Normal',
                    reminder_pref TEXT DEFAULT 'On day (Morning)',
                    recurrence TEXT DEFAULT 'None',
                    tags TEXT DEFAULT '',
                    mood TEXT DEFAULT '',
                    photo_name TEXT DEFAULT '',
                    auto_generated INTEGER DEFAULT 0
                )
                """
            )
            rem_cols = {row[1] for row in conn.execute("PRAGMA table_info(reminders)").fetchall()}
            rem_migrations = [
                ("event_type", "TEXT DEFAULT 'Custom task'"),
                ("start_time", "TEXT DEFAULT ''"),
                ("end_time", "TEXT DEFAULT ''"),
                ("all_day", "INTEGER DEFAULT 1"),
                ("priority", "TEXT DEFAULT 'Normal'"),
                ("reminder_pref", "TEXT DEFAULT 'On day (Morning)'"),
                ("recurrence", "TEXT DEFAULT 'None'"),
                ("tags", "TEXT DEFAULT ''"),
                ("mood", "TEXT DEFAULT ''"),
                ("photo_name", "TEXT DEFAULT ''"),
                ("auto_generated", "INTEGER DEFAULT 0"),
            ]
            for col_name, col_def in rem_migrations:
                if col_name not in rem_cols:
                    conn.execute(f"ALTER TABLE reminders ADD COLUMN {col_name} {col_def}")

            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS compost_21d_logs (
                    day_num INTEGER PRIMARY KEY,
                    log_date TEXT NOT NULL,
                    temp_c REAL DEFAULT 0.0,
                    moisture_cond TEXT DEFAULT 'Wring-out damp',
                    odour TEXT DEFAULT 'Earthy / forest floor',
                    material_added TEXT DEFAULT '',
                    turned INTEGER DEFAULT 0,
                    appearance TEXT DEFAULT 'Warm dark crumb developing',
                    notes TEXT DEFAULT '',
                    done INTEGER DEFAULT 0
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS doctor_outcomes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    log_date TEXT NOT NULL,
                    plant_label TEXT NOT NULL,
                    outcome TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS compost_state (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    weights_json TEXT NOT NULL,
                    day3_temp REAL DEFAULT 0.0,
                    day7_temp REAL DEFAULT 0.0,
                    start_date TEXT DEFAULT '',
                    method_label TEXT DEFAULT 'Turned Pile'
                )
                """
            )
            c_cols = {row[1] for row in conn.execute("PRAGMA table_info(compost_state)").fetchall()}
            if "start_date" not in c_cols:
                conn.execute("ALTER TABLE compost_state ADD COLUMN start_date TEXT DEFAULT ''")
            if "method_label" not in c_cols:
                conn.execute("ALTER TABLE compost_state ADD COLUMN method_label TEXT DEFAULT 'Turned Pile'")

            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS health_reports (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    scope TEXT NOT NULL,
                    date_range TEXT NOT NULL,
                    summary_text TEXT NOT NULL,
                    payload_json TEXT NOT NULL
                )
                """
            )

            existing = conn.execute("SELECT username FROM users WHERE username = 'ria_gardener'").fetchone()
            if not existing:
                conn.execute(
                    "INSERT INTO users (username, display_name, garden_spot, password_hash, created_at) VALUES (?, ?, ?, ?, ?)",
                    ("ria_gardener", "Ria", "Terrace & Balcony", hash_pass("terratwin123"), date.today().isoformat()),
                )
    except sqlite3.Error:
        pass


def load_reminders_from_db() -> List[Dict[str, Any]]:
    rems: List[Dict[str, Any]] = []
    try:
        with sqlite3.connect(DB_FILE) as conn:
            rows = conn.execute(
                """
                SELECT id, rem_date, plant_label, plant_id, title, detail, category,
                       event_type, time_slot, start_time, end_time, all_day, priority,
                       reminder_pref, recurrence, tags, mood, photo_name, auto_generated
                FROM reminders ORDER BY id ASC
                """
            ).fetchall()
            for r in rows:
                rems.append(
                    {
                        "id": r[0],
                        "date": r[1],
                        "plant_label": r[2],
                        "plant_id": r[3] or "custom",
                        "title": r[4],
                        "detail": r[5] or "",
                        "category": r[6] or "Custom note / task",
                        "event_type": r[7] or "Custom task",
                        "time_slot": r[8] or "Morning",
                        "start_time": r[9] or "",
                        "end_time": r[10] or "",
                        "all_day": bool(r[11]),
                        "priority": r[12] or "Normal",
                        "reminder_pref": r[13] or "On day (Morning)",
                        "recurrence": r[14] or "None",
                        "tags": r[15] or "",
                        "mood": r[16] or "",
                        "photo_name": r[17] or "",
                        "auto_generated": bool(r[18]),
                    }
                )
    except sqlite3.Error:
        pass
    return rems


def save_garden_plants(plants_list: List[Dict[str, Any]]) -> None:
    try:
        with sqlite3.connect(DB_FILE) as conn:
            conn.execute("DELETE FROM garden_plants")
            for item in plants_list:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO garden_plants
                    (plant_id, planted_on, note, status, variety, container_type, climate_zone,
                     season, auto_schedule, paused, height_cm, photo_note, plant_color)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        item["plant_id"],
                        item["planted_on"],
                        item.get("note", ""),
                        item.get("status", "Growing"),
                        item.get("variety", "Standard variety"),
                        item.get("container_type", "Pot / Grow bag"),
                        item.get("climate_zone", "Warm / Subtropical"),
                        item.get("season", "Autumn / Winter"),
                        int(item.get("auto_schedule", True)),
                        int(item.get("paused", False)),
                        float(item.get("height_cm", 0.0) or 0.0),
                        item.get("photo_note", ""),
                        item.get("plant_color", "#344E41"),
                    ),
                )
    except sqlite3.Error:
        pass


def save_task_completion(task_key: str, done: bool) -> None:
    try:
        with sqlite3.connect(DB_FILE) as conn:
            conn.execute(
                """
                INSERT INTO completed_tasks (task_key, done, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(task_key) DO UPDATE SET done=excluded.done, updated_at=excluded.updated_at
                """,
                (task_key, int(done), datetime.now().isoformat(timespec="seconds")),
            )
    except sqlite3.Error:
        pass


def save_task_meta_db(task_key: str, meta: Dict[str, str]) -> None:
    try:
        with sqlite3.connect(DB_FILE) as conn:
            conn.execute(
                """
                INSERT INTO task_meta
                (task_key, title_override, detail_override, priority, missed_reason, note, photo_name, postponed_to)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(task_key) DO UPDATE SET
                    title_override=excluded.title_override,
                    detail_override=excluded.detail_override,
                    priority=excluded.priority,
                    missed_reason=excluded.missed_reason,
                    note=excluded.note,
                    photo_name=excluded.photo_name,
                    postponed_to=excluded.postponed_to
                """,
                (
                    task_key,
                    meta.get("title_override", ""),
                    meta.get("detail_override", ""),
                    meta.get("priority", "Normal"),
                    meta.get("missed_reason", ""),
                    meta.get("note", ""),
                    meta.get("photo_name", ""),
                    meta.get("postponed_to", ""),
                ),
            )
    except sqlite3.Error:
        pass


def add_reminder_db(rem: Dict[str, Any], session_reminders: List[Dict[str, Any]]) -> None:
    try:
        with sqlite3.connect(DB_FILE) as conn:
            cur = conn.execute(
                """
                INSERT INTO reminders
                (rem_date, plant_label, plant_id, title, detail, category, event_type,
                 time_slot, start_time, end_time, all_day, priority, reminder_pref,
                 recurrence, tags, mood, photo_name, auto_generated)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    rem["date"],
                    rem["plant_label"],
                    rem.get("plant_id", "custom"),
                    rem["title"],
                    rem.get("detail", ""),
                    rem.get("category", "Custom note / task"),
                    rem.get("event_type", "Custom task"),
                    rem.get("time_slot", "Morning"),
                    rem.get("start_time", ""),
                    rem.get("end_time", ""),
                    int(rem.get("all_day", True)),
                    rem.get("priority", "Normal"),
                    rem.get("reminder_pref", "On day (Morning)"),
                    rem.get("recurrence", "None"),
                    rem.get("tags", ""),
                    rem.get("mood", ""),
                    rem.get("photo_name", ""),
                    int(rem.get("auto_generated", False)),
                ),
            )
            entry = dict(rem)
            entry["id"] = cur.lastrowid
            session_reminders.append(entry)
            return
    except sqlite3.Error:
        pass
    session_reminders.append(rem)


def update_reminder_db(rem_idx: int, updated: Dict[str, Any], session_reminders: List[Dict[str, Any]]) -> None:
    target = session_reminders[rem_idx]
    merged = {**target, **updated}
    session_reminders[rem_idx] = merged
    if merged.get("id") is not None:
        try:
            with sqlite3.connect(DB_FILE) as conn:
                conn.execute(
                    """
                    UPDATE reminders
                    SET rem_date=?, plant_label=?, title=?, detail=?, category=?, event_type=?,
                        time_slot=?, start_time=?, end_time=?, all_day=?, priority=?,
                        reminder_pref=?, recurrence=?, tags=?, mood=?, photo_name=?
                    WHERE id=?
                    """,
                    (
                        merged["date"],
                        merged["plant_label"],
                        merged["title"],
                        merged.get("detail", ""),
                        merged.get("category", "Custom note / task"),
                        merged.get("event_type", "Custom task"),
                        merged.get("time_slot", "Morning"),
                        merged.get("start_time", ""),
                        merged.get("end_time", ""),
                        int(merged.get("all_day", True)),
                        merged.get("priority", "Normal"),
                        merged.get("reminder_pref", "On day (Morning)"),
                        merged.get("recurrence", "None"),
                        merged.get("tags", ""),
                        merged.get("mood", ""),
                        merged.get("photo_name", ""),
                        merged["id"],
                    ),
                )
        except sqlite3.Error:
            pass


def delete_reminder_db(rem_idx: int, session_reminders: List[Dict[str, Any]]) -> None:
    target = session_reminders.pop(rem_idx)
    if target.get("id") is not None:
        try:
            with sqlite3.connect(DB_FILE) as conn:
                conn.execute("DELETE FROM reminders WHERE id=?", (target["id"],))
        except sqlite3.Error:
            pass


def delete_auto_plant_reminders_from_date(plant_id: str, from_date_iso: str, session_reminders: List[Dict[str, Any]]) -> None:
    """Removes future auto-generated reminders for a plant while preserving completed task records."""
    kept: List[Dict[str, Any]] = []
    ids_to_delete: List[Any] = []
    for r in session_reminders:
        if r.get("plant_id") == plant_id and bool(r.get("auto_generated")) and r.get("date", "") >= from_date_iso:
            if r.get("id") is not None:
                ids_to_delete.append(r["id"])
        else:
            kept.append(r)
    session_reminders[:] = kept
    if ids_to_delete:
        try:
            with sqlite3.connect(DB_FILE) as conn:
                q_marks = ",".join("?" for _ in ids_to_delete)
                conn.execute(f"DELETE FROM reminders WHERE id IN ({q_marks})", ids_to_delete)
        except sqlite3.Error:
            pass


def save_compost_21d_log_db(day_num: int, entry: Dict[str, Any]) -> None:
    try:
        with sqlite3.connect(DB_FILE) as conn:
            conn.execute(
                """
                INSERT INTO compost_21d_logs
                (day_num, log_date, temp_c, moisture_cond, odour, material_added, turned, appearance, notes, done)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(day_num) DO UPDATE SET
                    log_date=excluded.log_date,
                    temp_c=excluded.temp_c,
                    moisture_cond=excluded.moisture_cond,
                    odour=excluded.odour,
                    material_added=excluded.material_added,
                    turned=excluded.turned,
                    appearance=excluded.appearance,
                    notes=excluded.notes,
                    done=excluded.done
                """,
                (
                    int(day_num),
                    entry.get("log_date", date.today().isoformat()),
                    float(entry.get("temp_c", 0.0) or 0.0),
                    entry.get("moisture_cond", "Wring-out damp"),
                    entry.get("odour", "Earthy / forest floor"),
                    entry.get("material_added", ""),
                    int(bool(entry.get("turned", False))),
                    entry.get("appearance", "Warm dark crumb developing"),
                    entry.get("notes", ""),
                    int(bool(entry.get("done", False))),
                ),
            )
    except sqlite3.Error:
        pass


def load_compost_21d_logs_db() -> Dict[int, Dict[str, Any]]:
    out: Dict[int, Dict[str, Any]] = {}
    try:
        with sqlite3.connect(DB_FILE) as conn:
            rows = conn.execute(
                """
                SELECT day_num, log_date, temp_c, moisture_cond, odour, material_added, turned, appearance, notes, done
                FROM compost_21d_logs ORDER BY day_num ASC
                """
            ).fetchall()
            for r in rows:
                out[int(r[0])] = {
                    "day_num": int(r[0]),
                    "log_date": r[1],
                    "temp_c": float(r[2] or 0.0),
                    "moisture_cond": r[3] or "Wring-out damp",
                    "odour": r[4] or "Earthy / forest floor",
                    "material_added": r[5] or "",
                    "turned": bool(r[6]),
                    "appearance": r[7] or "",
                    "notes": r[8] or "",
                    "done": bool(r[9]),
                }
    except sqlite3.Error:
        pass
    return out


def save_compost_state_db(
    weights: Dict[str, float],
    d3: float,
    d7: float,
    start_date_iso: str = "",
    method_label: str = "Turned Pile",
) -> None:
    try:
        with sqlite3.connect(DB_FILE) as conn:
            conn.execute(
                """
                INSERT INTO compost_state (id, weights_json, day3_temp, day7_temp, start_date, method_label)
                VALUES (1, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    weights_json=excluded.weights_json,
                    day3_temp=excluded.day3_temp,
                    day7_temp=excluded.day7_temp,
                    start_date=excluded.start_date,
                    method_label=excluded.method_label
                """,
                (json.dumps(weights), float(d3), float(d7), start_date_iso, method_label),
            )
    except sqlite3.Error:
        pass


def save_outcome_db(plant_label: str, status_text: str, outcomes_list: List[Dict[str, str]]) -> None:
    entry = {"date": date.today().isoformat(), "plant": plant_label, "status": status_text}
    outcomes_list.insert(0, entry)
    try:
        with sqlite3.connect(DB_FILE) as conn:
            conn.execute(
                "INSERT INTO doctor_outcomes (log_date, plant_label, outcome) VALUES (?, ?, ?)",
                (entry["date"], entry["plant"], entry["status"]),
            )
    except sqlite3.Error:
        pass


def save_health_report_db(scope: str, date_range: str, summary_text: str, payload: Dict[str, Any]) -> None:
    try:
        with sqlite3.connect(DB_FILE) as conn:
            conn.execute(
                "INSERT INTO health_reports (created_at, scope, date_range, summary_text, payload_json) VALUES (?, ?, ?, ?, ?)",
                (datetime.now().isoformat(timespec="minutes"), scope, date_range, summary_text, json.dumps(payload, default=str)),
            )
    except sqlite3.Error:
        pass


def load_health_reports_db() -> List[Dict[str, Any]]:
    reports: List[Dict[str, Any]] = []
    try:
        with sqlite3.connect(DB_FILE) as conn:
            rows = conn.execute(
                "SELECT id, created_at, scope, date_range, summary_text, payload_json FROM health_reports ORDER BY id DESC LIMIT 20"
            ).fetchall()
            for r in rows:
                try:
                    p_obj = json.loads(r[5])
                except Exception:
                    p_obj = {}
                reports.append(
                    {
                        "id": r[0],
                        "created_at": r[1],
                        "scope": r[2],
                        "date_range": r[3],
                        "summary_text": r[4],
                        "payload": p_obj,
                    }
                )
    except sqlite3.Error:
        pass
    return reports


# ==================== GROWTH TIMELINES & 21-DAY COMPOST SYNC ====================
def get_configured_growth_stages(plant: Dict[str, Any], plant_entry: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    """Returns growth stages tailored to plant type, container vs. ground, season, and climate."""
    base_stages = list(get_plant_growth_stages(plant))
    entry = plant_entry or {}
    container = entry.get("container_type", "Pot / Grow bag")
    climate = entry.get("climate_zone", "Warm / Subtropical")
    season = entry.get("season", "Autumn / Winter")
    variety = entry.get("variety", "Standard variety")

    container_note = (
        "Pots dry faster and need lighter, more frequent moisture checks than ground soil."
        if "Pot" in container or "bag" in container.lower()
        else "Ground soil holds moisture longer; check deeper (3–4 cm) and watch drainage."
    )
    env_tag = f"[{variety} · {container} · {season} · {climate}]"

    tailored: List[Dict[str, Any]] = []
    for stg in base_stages:
        s_copy = dict(stg)
        s_copy["focus"] = f"{s_copy['focus']} {container_note} {env_tag}"
        if "Watering" in s_copy.get("feeding", "") or "water" in s_copy.get("focus", "").lower():
            s_copy["feeding"] = f"{s_copy['feeding']} Only water when topsoil feels dry/cool-to-dry at 2–3 cm depth."
        tailored.append(s_copy)
    return tailored


def sync_plant_growth_schedule_to_calendar(
    plant: Dict[str, Any],
    plant_entry: Dict[str, Any],
    session_reminders: List[Dict[str, Any]],
) -> int:
    """
    Generates a full growth-stage care timeline and populates calendar tasks from today onward
    without duplicating already-completed records or wiping past completed history.
    """
    pid = plant["id"]
    today_iso = date.today().isoformat()
    delete_auto_plant_reminders_from_date(pid, today_iso, session_reminders)

    if not bool(plant_entry.get("auto_schedule", True)) or bool(plant_entry.get("paused", False)):
        return 0

    planted_on = date.fromisoformat(plant_entry["planted_on"])
    stages = get_configured_growth_stages(plant, plant_entry)
    plant_lbl = f"{plant['emoji']} {plant['name']}"
    variety = plant_entry.get("variety", "Standard variety")
    container = plant_entry.get("container_type", "Pot / Grow bag")
    note = plant_entry.get("note", "")

    added = 0
    existing_keys = {(r.get("date"), r.get("plant_id"), r.get("title")) for r in session_reminders}

    # Stage milestone & care reminders
    day_cursor = 1
    for stg in stages:
        target_d = planted_on + timedelta(days=day_cursor - 1)
        if target_d >= date.today():
            title = f"{stg['label']}: {stg['short_goal']} ({variety})"
            if (target_d.isoformat(), pid, title) not in existing_keys:
                add_reminder_db(
                    {
                        "date": target_d.isoformat(),
                        "plant_label": plant_lbl,
                        "plant_id": pid,
                        "title": title,
                        "detail": (
                            f"Check soil moisture first before watering. {stg['focus']} "
                            f"Feeding/care: {stg['feeding']}{(' · ' + note) if note else ''}"
                        ),
                        "category": "Plant care",
                        "event_type": "Plant inspection",
                        "time_slot": "Morning",
                        "priority": "High" if "Harvest" in stg["label"] or "Flowering" in stg["label"] else "Normal",
                        "reminder_pref": "Morning on scheduled day",
                        "recurrence": "None",
                        "tags": f"growth-stage,{container.lower().replace(' ', '-')}",
                        "auto_generated": True,
                    },
                    session_reminders,
                )
                existing_keys.add((target_d.isoformat(), pid, title))
                added += 1
        next_max = min(int(stg.get("max_day", 90)), 120)
        day_cursor = max(day_cursor + 7, next_max + 1)

    # Weekly inspection, moisture check & measurement checkpoints across 10 weeks
    for wk in range(1, 11):
        wk_day = wk * 7
        target_wk = planted_on + timedelta(days=wk_day)
        if target_wk >= date.today():
            cur_stg = get_current_stage_for_plant(plant, wk_day + 1)
            title = f"Week {wk} check: moisture, pests & growth ({cur_stg['short_goal']})"
            if (target_wk.isoformat(), pid, title) not in existing_keys:
                add_reminder_db(
                    {
                        "date": target_wk.isoformat(),
                        "plant_label": plant_lbl,
                        "plant_id": pid,
                        "title": title,
                        "detail": (
                            f"Feel 2–3 cm into soil—water only if dry ({plant['while_growing']['watering']}). "
                            f"Inspect leaf undersides, record plant height/growth, and check {container.lower()} drainage."
                        ),
                        "category": "Plant care",
                        "event_type": "Plant inspection",
                        "time_slot": "Morning",
                        "priority": "Normal",
                        "reminder_pref": "Morning on scheduled day",
                        "recurrence": "Weekly",
                        "tags": "weekly-check,moisture-check",
                        "auto_generated": True,
                    },
                    session_reminders,
                )
                existing_keys.add((target_wk.isoformat(), pid, title))
                added += 1

    return added


def sync_compost_21d_to_calendar(
    start_day: date,
    turning_days: List[int],
    session_reminders: List[Dict[str, Any]],
) -> int:
    """Syncs 21-Day Timeline – Turned Pile activities into the central calendar without duplicates."""
    delete_auto_plant_reminders_from_date("compost_21d", start_day.isoformat(), session_reminders)
    existing = {(r.get("date"), r.get("plant_id"), r.get("title")) for r in session_reminders}
    added = 0

    for d_num in range(1, 22):
        d_date = start_day + timedelta(days=d_num - 1)
        is_turn = d_num in turning_days
        if d_num == 1:
            title = "Day 1: Build & moisten turned compost pile"
            detail = "Layer greens & browns evenly; moisten to wring-out sponge dampness; record starting temperature."
            ev_type = "Added compost"
            prio = "High"
        elif is_turn:
            title = f"Day {d_num}: Turn compost pile for aeration"
            detail = "Move outer material toward the centre for oxygen; check moisture, odour, and temperature; log turning."
            ev_type = "Added compost"
            prio = "High"
        elif d_num in (3, 7, 14, 21):
            maturity_note = (
                "Day 21 checkpoint: Evaluate actual compost condition (dark crumb, earthy smell, cool/stable temp) rather than assuming readiness automatically."
                if d_num == 21
                else "Record core temperature, check moisture & smell, and note pile appearance."
            )
            title = f"Day {d_num}: Compost temperature, moisture & odour check"
            detail = maturity_note
            ev_type = "Garden observation"
            prio = "Normal"
        else:
            title = f"Day {d_num}: Quick compost moisture & smell check"
            detail = "Check that pile stays damp like a wrung-out sponge and smells earthy (not sour/ammonia)."
            ev_type = "Garden observation"
            prio = "Low"

        key = (d_date.isoformat(), "compost_21d", title)
        if key not in existing:
            add_reminder_db(
                {
                    "date": d_date.isoformat(),
                    "plant_label": "♻️ Compost (21d)",
                    "plant_id": "compost_21d",
                    "title": title,
                    "detail": detail,
                    "category": "Compost",
                    "event_type": ev_type,
                    "time_slot": "Morning",
                    "priority": prio,
                    "reminder_pref": "Daily compost check",
                    "recurrence": "None",
                    "tags": "compost,21-day-turned",
                    "auto_generated": True,
                },
                session_reminders,
            )
            existing.add(key)
            added += 1

    return added


# ==================== UNIFIED CHECKLIST & CALENDAR TASKS ====================
def tasks_for_plant_on_date(
    plant: Dict[str, Any],
    plant_entry: Dict[str, Any],
    target_day: date,
    task_meta_map: Dict[str, Dict[str, str]],
) -> List[Dict[str, Any]]:
    if bool(plant_entry.get("paused", False)):
        return []
    planted_on = date.fromisoformat(plant_entry["planted_on"])
    age_days = (target_day - planted_on).days + 1
    if age_days < 1:
        return []

    stage = get_current_stage_for_plant(plant, age_days)
    pid = plant["id"]
    pname = plant["name"]
    d_str = target_day.isoformat()
    container = plant_entry.get("container_type", "Pot / Grow bag")
    variety = plant_entry.get("variety", "Standard variety")

    raw_tasks = [
        {
            "key": f"{d_str}|{pid}|moisture",
            "plant_id": pid,
            "plant_name": pname,
            "plant_label": f"{plant['emoji']} {pname}",
            "emoji": plant["emoji"],
            "color": plant_entry.get("plant_color", "#344E41"),
            "day_num": age_days,
            "date": d_str,
            "time_slot": "Morning",
            "category": "Plant care",
            "stage": stage["label"],
            "default_priority": "High" if "Pot" in container else "Normal",
            "title": f"{pname} — Check soil moisture before watering",
            "detail": (
                f"Feel 2–3 cm into the {container.lower()} soil ({variety}). {plant['while_growing']['watering']} "
                "Do not water automatically; dry soil can reflect sun, wind, pot size, or drainage."
            ),
        },
        {
            "key": f"{d_str}|{pid}|inspect",
            "plant_id": pid,
            "plant_name": pname,
            "plant_label": f"{plant['emoji']} {pname}",
            "emoji": plant["emoji"],
            "color": plant_entry.get("plant_color", "#344E41"),
            "day_num": age_days,
            "date": d_str,
            "time_slot": "Morning",
            "category": "Plant care",
            "stage": stage["label"],
            "default_priority": "Normal",
            "title": f"{pname} — Daily leaf, stem & pest/disease inspection",
            "detail": (
                f"Light: {plant['sunlight']}. Check top & underside of leaves for pests, spots, or wilting. "
                f"Watch-out: {plant['while_growing']['problems']}"
            ),
        },
        {
            "key": f"{d_str}|{pid}|stage",
            "plant_id": pid,
            "plant_name": pname,
            "plant_label": f"{plant['emoji']} {pname}",
            "emoji": plant["emoji"],
            "color": plant_entry.get("plant_color", "#344E41"),
            "day_num": age_days,
            "date": d_str,
            "time_slot": "Evening",
            "category": "Plant care",
            "stage": stage["label"],
            "default_priority": "Normal",
            "title": f"{pname} — {stage['label']}: {stage['short_goal']}",
            "detail": f"Stage guidance: {stage['focus']} Nutrition note: {stage['feeding']}",
        },
    ]

    if age_days % 7 == 0:
        raw_tasks.append(
            {
                "key": f"{d_str}|{pid}|weekly",
                "plant_id": pid,
                "plant_name": pname,
                "plant_label": f"{plant['emoji']} {pname}",
                "emoji": plant["emoji"],
                "color": plant_entry.get("plant_color", "#344E41"),
                "day_num": age_days,
                "date": d_str,
                "time_slot": "Morning",
                "category": "Plant care",
                "stage": stage["label"],
                "default_priority": "Normal",
                "title": f"{pname} — Weekly growth measurement, support & pruning check",
                "detail": f"Measure plant height/progress, check staking/support, and remove spent leaves ({plant['after_growth']['care_storage']}).",
            }
        )

    final_tasks: List[Dict[str, Any]] = []
    for t in raw_tasks:
        meta = task_meta_map.get(t["key"], {})
        postponed_to = meta.get("postponed_to", "")
        if postponed_to and postponed_to != d_str:
            continue
        t_out = dict(t)
        if meta.get("title_override"):
            t_out["title"] = meta["title_override"]
        if meta.get("detail_override"):
            t_out["detail"] = meta["detail_override"]
        t_out["priority"] = meta.get("priority") or t["default_priority"]
        t_out["missed_reason"] = meta.get("missed_reason", "")
        t_out["note"] = meta.get("note", "")
        t_out["photo_name"] = meta.get("photo_name", "")
        final_tasks.append(t_out)

    return final_tasks


def all_tasks_on_date(
    target_day: date,
    garden_plants: List[Dict[str, Any]],
    custom_reminders: List[Dict[str, Any]],
    task_meta_map: Dict[str, Dict[str, str]],
    plant_filter: str = "All plants",
    cat_filter: str = "All categories",
    search_query: str = "",
) -> List[Dict[str, Any]]:
    plant_map = {p["id"]: p for p in PLANTS_DB}
    items: List[Dict[str, Any]] = []
    q_low = search_query.strip().lower()

    for entry in garden_plants:
        pl = plant_map.get(entry["plant_id"])
        if not pl:
            continue
        label_str = f"{pl['emoji']} {pl['name']}"
        if plant_filter != "All plants" and label_str != plant_filter:
            continue
        for t in tasks_for_plant_on_date(pl, entry, target_day, task_meta_map):
            if cat_filter != "All categories" and t["category"] != cat_filter:
                continue
            if q_low and q_low not in f"{t['title']} {t['detail']} {t['stage']} {t['category']}".lower():
                continue
            items.append(t)

    # Also surface any postponed tasks landing on target_day
    for t_key, m_info in task_meta_map.items():
        if m_info.get("postponed_to") == target_day.isoformat():
            parts = t_key.split("|")
            pid = parts[1] if len(parts) > 1 else ""
            pl = plant_map.get(pid)
            if pl:
                label_str = f"{pl['emoji']} {pl['name']}"
                if plant_filter != "All plants" and label_str != plant_filter:
                    continue
                if cat_filter != "All categories" and cat_filter != "Plant care":
                    continue
                items.append(
                    {
                        "key": t_key,
                        "plant_id": pid,
                        "plant_name": pl["name"],
                        "plant_label": label_str,
                        "emoji": pl["emoji"],
                        "color": "#76543B",
                        "day_num": 0,
                        "date": target_day.isoformat(),
                        "time_slot": "Morning",
                        "category": "Plant care",
                        "stage": f"Postponed from {parts[0]}",
                        "priority": m_info.get("priority", "High"),
                        "title": m_info.get("title_override") or f"{pl['name']} — Rescheduled care check",
                        "detail": m_info.get("detail_override") or f"Rescheduled task originally from {parts[0]}. Check soil & plant condition.",
                        "missed_reason": m_info.get("missed_reason", ""),
                        "note": m_info.get("note", ""),
                        "photo_name": m_info.get("photo_name", ""),
                    }
                )

    for idx, rem in enumerate(custom_reminders):
        if rem["date"] == target_day.isoformat():
            if plant_filter != "All plants" and rem["plant_label"] != plant_filter:
                continue
            rem_cat = rem.get("category", "Custom note / task")
            if cat_filter != "All categories" and rem_cat != cat_filter:
                continue
            slot = rem.get("time_slot", "Morning")
            time_str = f"{rem['start_time']}–{rem['end_time']}" if rem.get("start_time") and rem.get("end_time") else (rem.get("start_time") or slot)
            title_txt = f"{rem['plant_label']} — {rem['title']}" if rem.get("plant_label") and rem["plant_label"] != "None (No plant)" else rem["title"]
            detail_txt = rem.get("detail", "")
            if q_low and q_low not in f"{title_txt} {detail_txt} {rem_cat} {rem.get('tags', '')}".lower():
                continue
            items.append(
                {
                    "key": f"{target_day.isoformat()}|rem|{idx}",
                    "rem_idx": idx,
                    "is_custom": True,
                    "plant_id": rem.get("plant_id", "custom"),
                    "plant_name": rem.get("plant_label", "General"),
                    "plant_label": rem.get("plant_label", "General"),
                    "emoji": "📌",
                    "color": CATEGORY_COLORS.get(rem_cat, "#344E41"),
                    "day_num": 0,
                    "date": target_day.isoformat(),
                    "time_slot": time_str,
                    "category": rem_cat,
                    "event_type": rem.get("event_type", "Custom task"),
                    "stage": f"{rem.get('event_type', rem_cat)} · {time_str}",
                    "priority": rem.get("priority", "Normal"),
                    "mood": rem.get("mood", ""),
                    "tags": rem.get("tags", ""),
                    "photo_name": rem.get("photo_name", ""),
                    "title": title_txt,
                    "raw_title": rem["title"],
                    "detail": detail_txt,
                }
            )

    return items


# ==================== HORTICULTURAL GARDEN HEALTH REPORT ====================
def generate_garden_health_report(
    scope: str,
    window_days: int,
    selected_plant_id: Optional[str],
    garden_plants: List[Dict[str, Any]],
    custom_reminders: List[Dict[str, Any]],
    task_completions: Dict[str, bool],
    compost_21d_logs: Dict[int, Dict[str, Any]],
    analysed_weights: Dict[str, float],
    doctor_outcomes: List[Dict[str, str]],
) -> Dict[str, Any]:
    """Builds a structured horticultural diagnostic report using strictly recorded data."""
    today = date.today()
    start_d = today - timedelta(days=max(1, window_days) - 1)
    date_range_str = f"{start_d.isoformat()} to {today.isoformat()} ({window_days}-day window)"

    plant_map = {p["id"]: p for p in PLANTS_DB}
    target_entries = (
        [g for g in garden_plants if g["plant_id"] == selected_plant_id]
        if scope == "Individual Plant Report" and selected_plant_id
        else list(garden_plants)
    )

    total_plants = len(target_entries)
    healthy_count = 0
    attention_count = 0
    problem_count = 0
    harvest_watch_count = 0

    plant_reports: List[Dict[str, Any]] = []
    problem_tally: Dict[str, int] = {}

    for gp in target_entries:
        pid = gp["plant_id"]
        pl = plant_map.get(pid)
        if not pl:
            continue
        p_dt = date.fromisoformat(gp["planted_on"])
        age_d = max(1, (today - p_dt).days + 1)
        cur_stg = get_current_stage_for_plant(pl, age_d)
        status = gp.get("status", "Growing")

        p_rems = [
            r for r in custom_reminders
            if r.get("plant_id") == pid or (pl["name"].lower() in r.get("plant_label", "").lower())
        ]
        p_task_keys = [k for k, done in task_completions.items() if done and f"|{pid}|" in k]
        p_outcomes = [o for o in doctor_outcomes if pl["name"].lower() in o.get("plant", "").lower()]

        problem_events = [
            r for r in p_rems
            if r.get("category") == "Plant problem"
            or any(
                w in f"{r.get('title', '')} {r.get('event_type', '')}".lower()
                for w in ["pest", "disease", "yellow", "wilt", "dry", "wet", "problem", "forgot"]
            )
        ]
        water_events = [r for r in p_rems if "water" in f"{r.get('title', '')} {r.get('event_type', '')}".lower()]
        nutrient_events = [r for r in p_rems if any(w in f"{r.get('title', '')} {r.get('event_type', '')}".lower() for w in ["compost", "fertiliser", "fertilizer"])]

        has_unresolved = status == "Ruined / Struggled" or len(problem_events) > 0
        needs_attention = bool(gp.get("paused")) or status == "Ruined / Struggled" or len(problem_events) > 0 or len(p_task_keys) == 0

        if has_unresolved:
            problem_count += 1
        if needs_attention:
            attention_count += 1
        else:
            healthy_count += 1

        if any(k in cur_stg["label"].lower() for k in ["flower", "fruit", "harvest", "ripen", "mature"]) or status == "Harvested / Grown":
            harvest_watch_count += 1

        possible_causes: List[Dict[str, str]] = []
        evidence_list: List[str] = []

        if p_task_keys:
            evidence_list.append(f"{len(p_task_keys)} care checklist task(s) marked completed in records.")
        else:
            evidence_list.append("No completed care tasks logged yet for this plant.")

        if water_events:
            evidence_list.append(f"{len(water_events)} watering-related log entry/entries recorded.")
        else:
            evidence_list.append("No standalone watering/moisture event logs recorded.")

        if gp.get("height_cm", 0.0) > 0:
            evidence_list.append(f"Recorded height measurement: {gp['height_cm']} cm.")
        else:
            evidence_list.append("No height measurement recorded yet.")

        for pe in problem_events:
            p_name = pe.get("event_type") or pe.get("title") or "Recorded plant issue"
            problem_tally[p_name] = problem_tally.get(p_name, 0) + 1
            evidence_list.append(f"Logged on {pe.get('date')}: '{pe.get('title')}' ({pe.get('detail') or 'no extra notes'}).")
            possible_causes.append(
                {
                    "symptom": p_name,
                    "cause": f"Could relate to moisture balance ({gp.get('container_type', 'container')}), light/heat exposure, nutrient availability, or pests/pathogens.",
                    "confidence": "Tentative / Needs field check",
                    "needed_info": "Confirm topsoil moisture at 2–3 cm depth, inspect leaf undersides, and verify recent watering/weather.",
                }
            )

        if not possible_causes:
            possible_causes.append(
                {
                    "symptom": f"Stage: {cur_stg['label']}",
                    "cause": "No problem entries recorded; continue routine moisture and pest/disease checks.",
                    "confidence": "Observation only",
                    "needed_info": "Periodic soil moisture check and visual inspection.",
                }
            )

        plant_reports.append(
            {
                "plant_id": pid,
                "name": pl["name"],
                "emoji": pl["emoji"],
                "variety": gp.get("variety", "Standard variety"),
                "container": gp.get("container_type", "Pot / Grow bag"),
                "location": gp.get("note", "Home garden"),
                "climate": gp.get("climate_zone", "Warm / Subtropical"),
                "season": gp.get("season", "Autumn / Winter"),
                "planted_on": gp["planted_on"],
                "age_days": age_d,
                "maturity_window": pl["days_to_ready"],
                "current_stage": cur_stg["label"],
                "stage_focus": cur_stg["focus"],
                "status": status,
                "height_cm": gp.get("height_cm", 0.0),
                "photo_note": gp.get("photo_note", ""),
                "watering_summary": f"{len(water_events)} water log(s); {pl['while_growing']['watering']}",
                "nutrient_summary": f"{len(nutrient_events)} compost/fertiliser log(s); {cur_stg['feeding']}",
                "pest_disease_summary": f"{len(problem_events)} issue log(s); watch-out: {pl['while_growing']['problems']}",
                "evidence": evidence_list,
                "possible_causes": possible_causes,
                "next_steps": [
                    f"Check soil moisture 2–3 cm deep before watering ({gp.get('container_type', 'container')}).",
                    f"Complete {cur_stg['short_goal'].lower()} and inspect foliage.",
                ],
                "follow_up_date": (today + timedelta(days=3 if problem_events else 7)).isoformat(),
                "outcomes_count": len(p_outcomes),
            }
        )

    total_done_tasks = sum(1 for v in task_completions.values() if v)
    total_tracked_tasks = max(1, len(task_completions))
    completion_rate_pct = round((total_done_tasks / total_tracked_tasks) * 100, 1) if task_completions else 0.0

    compost_logged_days = len([d for d, v in compost_21d_logs.items() if v.get("done") or v.get("temp_c", 0) > 0 or v.get("turned")])
    compost_total_kg = sum(float(v) for v in analysed_weights.values())

    summary_text = (
        f"Scope: {scope} ({date_range_str}). Tracked plants: {total_plants} "
        f"(Healthy/routine: {healthy_count}, Needs attention: {attention_count}, "
        f"Unresolved/struggled: {problem_count}, Harvest/flowering watch: {harvest_watch_count}). "
        f"Checklist completion rate: {completion_rate_pct}% ({total_done_tasks}/{len(task_completions)} recorded keys). "
        f"Compost mix: {compost_total_kg:.1f} kg analysed; {compost_logged_days}/21 timeline days logged."
    )

    return {
        "generated_at": datetime.now().isoformat(timespec="minutes"),
        "scope": scope,
        "date_range": date_range_str,
        "window_days": window_days,
        "overview": {
            "total_plants": total_plants,
            "healthy_plants": healthy_count,
            "attention_plants": attention_count,
            "problem_plants": problem_count,
            "harvest_watch_plants": harvest_watch_count,
            "total_custom_events": len(custom_reminders),
            "completion_rate_pct": completion_rate_pct,
            "completed_tasks": total_done_tasks,
            "recorded_task_keys": len(task_completions),
            "compost_total_kg": compost_total_kg,
            "compost_logged_days": compost_logged_days,
        },
        "plant_reports": plant_reports,
        "problem_tally": problem_tally,
        "summary_text": summary_text,
    }


def render_report_charts(report: Dict[str, Any], custom_reminders: List[Dict[str, Any]], compost_21d_logs: Dict[int, Dict[str, Any]]) -> None:
    """Renders visual charts grounded strictly in recorded garden, checklist, and compost data."""
    ov = report["overview"]

    c1, c2 = st.columns(2)
    with c1:
        fig, ax = plt.subplots(figsize=(4.6, 3.0))
        fig.patch.set_facecolor("#FFFFFF")
        ax.set_facecolor("#FFFFFF")
        labels = ["Routine / OK", "Needs Attention", "Issue Logged"]
        vals = [
            max(0, ov["healthy_plants"]),
            max(0, ov["attention_plants"] - ov["problem_plants"]),
            max(0, ov["problem_plants"]),
        ]
        if sum(vals) == 0:
            vals = [1, 0, 0]
        ax.bar(labels, vals, color=["#344E41", "#A3B18A", "#B84A39"])
        ax.set_title("Garden Health Distribution", color="#344E41", fontsize=10, fontweight="bold")
        ax.tick_params(axis="both", labelsize=8)
        st.pyplot(fig)
        plt.close(fig)

    with c2:
        fig, ax = plt.subplots(figsize=(4.6, 3.0))
        fig.patch.set_facecolor("#FFFFFF")
        ax.set_facecolor("#FFFFFF")
        done_c = ov["completed_tasks"]
        pending_c = max(0, ov["recorded_task_keys"] - done_c)
        if done_c + pending_c == 0:
            ax.text(0.5, 0.5, "No checklist records yet", ha="center", va="center", fontsize=9, color="#76543B")
            ax.set_xticks([])
            ax.set_yticks([])
        else:
            ax.pie(
                [done_c, pending_c],
                labels=[f"Completed ({done_c})", f"Other/Pending ({pending_c})"],
                autopct="%1.0f%%",
                colors=["#344E41", "#D5D0C0"],
                textprops={"fontsize": 8, "color": "#292D27"},
            )
        ax.set_title("Care Checklist Completion", color="#344E41", fontsize=10, fontweight="bold")
        st.pyplot(fig)
        plt.close(fig)

    # Plant height measurements & 21-day compost temperature progress
    c3, c4 = st.columns(2)
    with c3:
        p_reps = report.get("plant_reports", [])
        fig, ax = plt.subplots(figsize=(4.6, 3.0))
        fig.patch.set_facecolor("#FFFFFF")
        ax.set_facecolor("#FFFFFF")
        measured = [pr for pr in p_reps if pr.get("height_cm", 0.0) > 0]
        if not measured:
            ax.text(0.5, 0.5, "No plant heights logged yet", ha="center", va="center", fontsize=9, color="#76543B")
            ax.set_xticks([])
            ax.set_yticks([])
        else:
            ax.bar([f"{pr['emoji']} {pr['name']}" for pr in measured], [pr["height_cm"] for pr in measured], color="#606C38")
            ax.set_ylabel("Height (cm)", fontsize=8)
            ax.tick_params(axis="x", labelsize=8, rotation=15)
        ax.set_title("Recorded Plant Heights", color="#344E41", fontsize=10, fontweight="bold")
        st.pyplot(fig)
        plt.close(fig)

    with c4:
        logged_temps = [(d, info["temp_c"]) for d, info in sorted(compost_21d_logs.items()) if info.get("temp_c", 0.0) > 0]
        fig, ax = plt.subplots(figsize=(4.6, 3.0))
        fig.patch.set_facecolor("#FFFFFF")
        ax.set_facecolor("#FFFFFF")
        if not logged_temps:
            ax.text(0.5, 0.5, "No 21-day compost temps logged yet", ha="center", va="center", fontsize=9, color="#76543B")
            ax.set_xticks([])
            ax.set_yticks([])
        else:
            ax.plot([f"D{d}" for d, _ in logged_temps], [t for _, t in logged_temps], marker="o", color="#76543B")
            ax.set_ylabel("°C", fontsize=8)
            ax.tick_params(axis="both", labelsize=8)
        ax.set_title("21-Day Compost Temp Logs", color="#344E41", fontsize=10, fontweight="bold")
        st.pyplot(fig)
        plt.close(fig)

    # Calendar activity by category
    if custom_reminders:
        cat_counts: Dict[str, int] = {}
        for r in custom_reminders:
            c_name = r.get("category", "Custom note / task")
            cat_counts[c_name] = cat_counts.get(c_name, 0) + 1
        fig, ax = plt.subplots(figsize=(8.0, 2.5))
        fig.patch.set_facecolor("#FFFFFF")
        ax.set_facecolor("#FFFFFF")
        ax.barh(list(cat_counts.keys()), list(cat_counts.values()), color="#A3B18A", edgecolor="#344E41")
        ax.set_title("Calendar Events & Reminders by Category", color="#344E41", fontsize=10, fontweight="bold")
        ax.tick_params(axis="both", labelsize=8)
        st.pyplot(fig)
        plt.close(fig)


def build_printable_report_html(report: Dict[str, Any]) -> str:
    """Generates a clean standalone HTML/printable horticultural report."""
    ov = report["overview"]
    rows_html = ""
    for pr in report.get("plant_reports", []):
        ev_items = "".join(f"<li>{e}</li>" for e in pr.get("evidence", []))
        cause_items = "".join(
            f"<li><b>{c['symptom']}</b> ({c['confidence']}): {c['cause']} <i>Needed: {c['needed_info']}</i></li>"
            for c in pr.get("possible_causes", [])
        )
        rows_html += f"""
        <div style="border:1px solid #D5D0C0; border-radius:12px; padding:12px; margin-bottom:12px; background:#FFFFFF;">
          <h3 style="margin:0 0 6px 0; color:#344E41;">{pr['emoji']} {pr['name']} — Day {pr['age_days']} ({pr['current_stage']})</h3>
          <p style="margin:2px 0;"><b>Setup:</b> {pr['variety']} · {pr['container']} · {pr['location']} · {pr['season']} ({pr['climate']})</p>
          <p style="margin:2px 0;"><b>Watering:</b> {pr['watering_summary']} | <b>Nutrition:</b> {pr['nutrient_summary']}</p>
          <p style="margin:2px 0;"><b>Pest/Issue status:</b> {pr['pest_disease_summary']} | <b>Status:</b> {pr['status']}</p>
          <p style="margin:6px 0 2px 0;"><b>Evidence:</b></p><ul>{ev_items}</ul>
          <p style="margin:6px 0 2px 0;"><b>Diagnostic Notes:</b></p><ul>{cause_items}</ul>
          <p style="margin:4px 0 0 0;"><b>Follow-up check:</b> {pr['follow_up_date']}</p>
        </div>
        """
    return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>TerraTwin Garden Health Report</title>
<style>body{{font-family:sans-serif;background:#F8F7F0;color:#292D27;padding:24px;max-width:860px;margin:auto;}}
h1,h2{{color:#344E41;}}</style></head>
<body>
  <h1>TerraTwin — Garden Health Report</h1>
  <p><b>Generated:</b> {report['generated_at']} · <b>Scope:</b> {report['scope']} · <b>Window:</b> {report['date_range']}</p>
  <p>{report['summary_text']}</p>
  <p><b>Overview:</b> {ov['total_plants']} plants · {ov['healthy_plants']} routine/healthy · {ov['attention_plants']} needing attention · {ov['problem_plants']} with issue logs · Checklist completion: {ov['completion_rate_pct']}%.</p>
  <h2>Individual Plant Diagnostic Sections</h2>
  {rows_html if rows_html else "<p>No plants matched the selected report scope.</p>"}
</body></html>"""
