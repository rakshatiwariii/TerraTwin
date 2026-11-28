"""
TerraTwin — Growing a Greener Tomorrow
Preserves existing compost pie chart, material inputs, optional Day 3/7 temps,
Turned vs Unturned simulation, Plant Doctor, and core TerraTwin features,
while integrating:
- Daylio x Google Calendar (Day, 3-Day, Week, Month, Agenda + indicators + search/filter)
- Google Calendar-style event/entry creation (+ button)
- Daily Garden Checklist + Complete Checklist system
- Your Plants & Growth Timelines with automatic calendar sync
- 21-Day Timeline – Turned Pile calendar boxes & daily compost log
- Intelligent Garden Health Report with visual analytics & historical snapshots
"""

import calendar
from datetime import date, datetime, timedelta
import hashlib
import json
import sqlite3
from typing import Any, Dict, List, Optional, Tuple

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

from compost_engine import analyze_mix, simulate_compost_21d
from plant_doctor_db import (
    build_adaptive_questions,
    diagnose_plant_doctor,
    get_current_stage_for_plant,
    get_plant_growth_stages,
)
from plants_db import PLANTS_DB

st.set_page_config(
    page_title="TerraTwin — Growing a Greener Tomorrow",
    page_icon="🌿",
    layout="centered",
    initial_sidebar_state="collapsed",
)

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


def _hash_pass(pw: str) -> str:
    return hashlib.sha256(pw.encode("utf-8")).hexdigest()


def _apply_theme(dark_mode: bool) -> None:
    if dark_mode:
        bg_app, bg_card, bg_sage, bg_brown = "#181C18", "#222822", "#263329", "#2F261F"
        ink, ink_muted, heading, line, btn_bg = "#EFF2EC", "#C7B299", "#B8C99F", "#384237", "#283028"
    else:
        bg_app, bg_card, bg_sage, bg_brown = "#F8F7F0", "#FFFFFF", "#ECF1E6", "#F2EAE1"
        ink, ink_muted, heading, line, btn_bg = "#292D27", "#76543B", "#344E41", "#D5D0C0", "#FFFFFF"

    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,600;9..144,700&family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap');

        :root {{
            --sage: #A3B18A;
            --olive: #606C38;
            --forest: #344E41;
            --brown: #76543B;
            --cream: {bg_app};
            --card: {bg_card};
            --ink: {ink};
            --line: {line};
            --sage-tint: {bg_sage};
            --brown-tint: {bg_brown};
        }}

        .stApp {{
            background-color: var(--cream) !important;
            color: var(--ink) !important;
            font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif !important;
            padding-bottom: 5.8rem !important;
        }}

        p, span, label, div, li, caption, .stMarkdown, .stCaption,
        [data-testid="stMetricValue"], [data-testid="stMetricLabel"] {{
            color: var(--ink) !important;
        }}

        h1, h2, h3, h4 {{
            font-family: 'Fraunces', Georgia, serif !important;
            color: {heading} !important;
            font-weight: 700 !important;
            letter-spacing: -0.01em;
        }}

        .tt-card {{
            background-color: var(--card);
            border: 1px solid var(--line);
            border-radius: 16px;
            padding: 14px 16px;
            margin-bottom: 10px;
            box-shadow: 0 2px 8px rgba(41, 45, 39, 0.05);
        }}

        .tt-card-sage {{
            background-color: var(--sage-tint);
            border: 1px solid var(--sage);
            border-radius: 16px;
            padding: 14px 16px;
            margin-bottom: 10px;
        }}

        .tt-card-brown {{
            background-color: var(--brown-tint);
            border: 1px solid #C8B29C;
            border-radius: 16px;
            padding: 14px 16px;
            margin-bottom: 10px;
        }}

        .tt-day-box {{
            background-color: var(--card);
            border: 1px solid var(--line);
            border-radius: 12px;
            padding: 8px 5px;
            margin-bottom: 6px;
            text-align: center;
        }}

        .tt-day-box-turn {{
            background-color: var(--sage-tint);
            border: 1.5px solid #606C38;
            border-radius: 12px;
            padding: 8px 5px;
            margin-bottom: 6px;
            text-align: center;
        }}

        .tt-dot-row {{
            display: flex;
            justify-content: center;
            align-items: center;
            gap: 3px;
            margin-top: 2px;
            min-height: 10px;
            flex-wrap: wrap;
        }}

        .tt-dot {{
            width: 6px;
            height: 6px;
            border-radius: 50%;
            display: inline-block;
        }}

        .tt-mood-tag {{
            font-size: 0.66rem;
            line-height: 1.1;
            color: {ink_muted} !important;
            text-align: center;
            margin-top: 1px;
        }}

        div[data-testid="stHorizontalBlock"]:has(button[key^="yt_nav_"]) {{
            position: fixed !important;
            bottom: 0 !important;
            left: 0 !important;
            right: 0 !important;
            z-index: 999 !important;
            background-color: var(--cream) !important;
            border-top: 1.5px solid var(--sage) !important;
            padding: 8px 10px 10px 10px !important;
            margin: 0 !important;
            box-shadow: 0 -4px 14px rgba(0, 0, 0, 0.14) !important;
        }}

        button[key^="yt_nav_"] {{
            font-size: 0.78rem !important;
            padding: 6px 4px !important;
            border-radius: 12px !important;
            white-space: nowrap !important;
        }}

        button[key^="yt_chip_"] {{
            border-radius: 999px !important;
            padding: 4px 10px !important;
            font-size: 0.78rem !important;
            white-space: nowrap !important;
        }}

        .stButton > button {{
            border-radius: 12px !important;
            border: 1px solid var(--brown) !important;
            background-color: {btn_bg} !important;
            color: var(--ink) !important;
            font-weight: 600 !important;
        }}

        .stButton > button:hover {{
            background-color: var(--sage-tint) !important;
            border-color: #606C38 !important;
        }}

        .stButton > button[kind="primary"] {{
            background-color: #344E41 !important;
            color: #F8F7F0 !important;
            border: 1px solid #344E41 !important;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


# ==================== SQLITE PERSISTENCE ====================
def _init_db() -> None:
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
            existing_cols = {row[1] for row in conn.execute("PRAGMA table_info(garden_plants)").fetchall()}
            for col_name, col_def in [
                ("variety", "TEXT DEFAULT 'Standard variety'"),
                ("container_type", "TEXT DEFAULT 'Pot / Grow bag'"),
                ("climate_zone", "TEXT DEFAULT 'Warm / Subtropical'"),
                ("season", "TEXT DEFAULT 'Autumn / Winter'"),
                ("auto_schedule", "INTEGER DEFAULT 1"),
                ("paused", "INTEGER DEFAULT 0"),
                ("height_cm", "REAL DEFAULT 0.0"),
                ("photo_note", "TEXT DEFAULT ''"),
                ("plant_color", "TEXT DEFAULT '#344E41'"),
            ]:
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
            for col_name, col_def in [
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
            ]:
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
                    ("ria_gardener", "Ria", "Terrace & Balcony", _hash_pass("terratwin123"), date.today().isoformat()),
                )
    except sqlite3.Error:
        pass


def _load_reminders_from_db() -> List[Dict[str, Any]]:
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


def _save_garden_plants(plants_list: List[Dict[str, Any]]) -> None:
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


def _save_task_completion(task_key: str, done: bool) -> None:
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


def _save_task_meta_db(task_key: str, meta: Dict[str, str]) -> None:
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


def _add_reminder_db(rem: Dict[str, Any]) -> None:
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
            st.session_state.custom_reminders.append(entry)
            return
    except sqlite3.Error:
        pass
    st.session_state.custom_reminders.append(rem)


def _update_reminder_db(rem_idx: int, updated: Dict[str, Any]) -> None:
    target = st.session_state.custom_reminders[rem_idx]
    merged = {**target, **updated}
    st.session_state.custom_reminders[rem_idx] = merged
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


def _delete_reminder_db(rem_idx: int) -> None:
    target = st.session_state.custom_reminders.pop(rem_idx)
    if target.get("id") is not None:
        try:
            with sqlite3.connect(DB_FILE) as conn:
                conn.execute("DELETE FROM reminders WHERE id=?", (target["id"],))
        except sqlite3.Error:
            pass


def _delete_auto_plant_reminders_from_date(plant_id: str, from_date_iso: str) -> None:
    kept: List[Dict[str, Any]] = []
    ids_to_delete: List[Any] = []
    for r in st.session_state.custom_reminders:
        if r.get("plant_id") == plant_id and bool(r.get("auto_generated")) and r.get("date", "") >= from_date_iso:
            if r.get("id") is not None:
                ids_to_delete.append(r["id"])
        else:
            kept.append(r)
    st.session_state.custom_reminders = kept
    if ids_to_delete:
        try:
            with sqlite3.connect(DB_FILE) as conn:
                q_marks = ",".join("?" for _ in ids_to_delete)
                conn.execute(f"DELETE FROM reminders WHERE id IN ({q_marks})", ids_to_delete)
        except sqlite3.Error:
            pass


def _save_compost_21d_log_db(day_num: int, entry: Dict[str, Any]) -> None:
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


def _load_compost_21d_logs_db() -> Dict[int, Dict[str, Any]]:
    out: Dict[int, Dict[str, Any]] = {}
    try:
        with sqlite3.connect(DB_FILE) as conn:
            rows = conn.execute(
                "SELECT day_num, log_date, temp_c, moisture_cond, odour, material_added, turned, appearance, notes, done FROM compost_21d_logs ORDER BY day_num ASC"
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


def _save_compost_state_db(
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


def _save_outcome_db(plant_label: str, status_text: str) -> None:
    entry = {"date": date.today().isoformat(), "plant": plant_label, "status": status_text}
    st.session_state.pd_outcomes.insert(0, entry)
    try:
        with sqlite3.connect(DB_FILE) as conn:
            conn.execute(
                "INSERT INTO doctor_outcomes (log_date, plant_label, outcome) VALUES (?, ?, ?)",
                (entry["date"], entry["plant"], entry["status"]),
            )
    except sqlite3.Error:
        pass


def _save_health_report_db(scope: str, date_range: str, summary_text: str, payload: Dict[str, Any]) -> None:
    try:
        with sqlite3.connect(DB_FILE) as conn:
            conn.execute(
                "INSERT INTO health_reports (created_at, scope, date_range, summary_text, payload_json) VALUES (?, ?, ?, ?, ?)",
                (datetime.now().isoformat(timespec="minutes"), scope, date_range, summary_text, json.dumps(payload, default=str)),
            )
    except sqlite3.Error:
        pass


def _load_health_reports_db() -> List[Dict[str, Any]]:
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


def _load_initial_state() -> None:
    _init_db()

    if "dark_mode" not in st.session_state:
        st.session_state.dark_mode = False
    if "yt_tab" not in st.session_state:
        st.session_state.yt_tab = "Home"
    if "home_chip" not in st.session_state:
        st.session_state.home_chip = "Calendar & Today"
    if "lib_chip" not in st.session_state:
        st.session_state.lib_chip = "My Plants"
    if "add_chip" not in st.session_state:
        st.session_state.add_chip = "Plant Entry"
    if "cal_view_mode" not in st.session_state:
        st.session_state.cal_view_mode = "Month"
    if "selected_day" not in st.session_state:
        st.session_state.selected_day = date.today()
    if "cal_plant_filter" not in st.session_state:
        st.session_state.cal_plant_filter = "All plants"
    if "cal_cat_filter" not in st.session_state:
        st.session_state.cal_cat_filter = "All categories"
    if "cal_search" not in st.session_state:
        st.session_state.cal_search = ""
    if "editing_rem_idx" not in st.session_state:
        st.session_state.editing_rem_idx = None
    if "selected_21d_day" not in st.session_state:
        st.session_state.selected_21d_day = 1

    if "current_user" not in st.session_state:
        st.session_state.current_user = {
            "username": "ria_gardener",
            "display_name": "Ria",
            "garden_spot": "Terrace & Balcony",
        }

    if "garden_plants" not in st.session_state:
        loaded_plants: List[Dict[str, Any]] = []
        try:
            with sqlite3.connect(DB_FILE) as conn:
                rows = conn.execute(
                    """
                    SELECT plant_id, planted_on, note, status, variety, container_type,
                           climate_zone, season, auto_schedule, paused, height_cm, photo_note, plant_color
                    FROM garden_plants
                    """
                ).fetchall()
                for r in rows:
                    loaded_plants.append(
                        {
                            "plant_id": r[0],
                            "planted_on": r[1],
                            "note": r[2] or "",
                            "status": r[3] or "Growing",
                            "variety": r[4] or "Standard variety",
                            "container_type": r[5] or "Pot / Grow bag",
                            "climate_zone": r[6] or "Warm / Subtropical",
                            "season": r[7] or "Autumn / Winter",
                            "auto_schedule": bool(r[8]) if r[8] is not None else True,
                            "paused": bool(r[9]) if r[9] is not None else False,
                            "height_cm": float(r[10] or 0.0),
                            "photo_note": r[11] or "",
                            "plant_color": r[12] or "#344E41",
                        }
                    )
        except sqlite3.Error:
            loaded_plants = []

        if not loaded_plants:
            loaded_plants = [
                {
                    "plant_id": "tomato",
                    "planted_on": date.today().isoformat(),
                    "note": "Terrace grow",
                    "status": "Growing",
                    "variety": "Cherry / Determinate",
                    "container_type": "Pot / Grow bag",
                    "climate_zone": "Warm / Subtropical",
                    "season": "Autumn / Winter",
                    "auto_schedule": True,
                    "paused": False,
                    "height_cm": 14.0,
                    "photo_note": "Healthy cotyledons & first true leaves",
                    "plant_color": "#B84A39",
                },
                {
                    "plant_id": "marigold",
                    "planted_on": date.today().isoformat(),
                    "note": "Sunny spot",
                    "status": "Growing",
                    "variety": "French Marigold",
                    "container_type": "Pot / Grow bag",
                    "climate_zone": "Warm / Subtropical",
                    "season": "Autumn / Winter",
                    "auto_schedule": True,
                    "paused": False,
                    "height_cm": 10.0,
                    "photo_note": "Bright foliage on sunny ledge",
                    "plant_color": "#606C38",
                },
            ]
            _save_garden_plants(loaded_plants)
        st.session_state.garden_plants = loaded_plants

    if "task_completions" not in st.session_state:
        done_map: Dict[str, bool] = {}
        try:
            with sqlite3.connect(DB_FILE) as conn:
                for k, v in conn.execute("SELECT task_key, done FROM completed_tasks").fetchall():
                    done_map[k] = bool(v)
        except sqlite3.Error:
            pass
        st.session_state.task_completions = done_map

    if "task_meta" not in st.session_state:
        meta_map: Dict[str, Dict[str, str]] = {}
        try:
            with sqlite3.connect(DB_FILE) as conn:
                rows = conn.execute(
                    "SELECT task_key, title_override, detail_override, priority, missed_reason, note, photo_name, postponed_to FROM task_meta"
                ).fetchall()
                for r in rows:
                    meta_map[r[0]] = {
                        "title_override": r[1] or "",
                        "detail_override": r[2] or "",
                        "priority": r[3] or "Normal",
                        "missed_reason": r[4] or "",
                        "note": r[5] or "",
                        "photo_name": r[6] or "",
                        "postponed_to": r[7] or "",
                    }
        except sqlite3.Error:
            pass
        st.session_state.task_meta = meta_map

    if "custom_reminders" not in st.session_state:
        st.session_state.custom_reminders = _load_reminders_from_db()

    if "compost_21d_logs" not in st.session_state:
        st.session_state.compost_21d_logs = _load_compost_21d_logs_db()

    if "waste_weights" not in st.session_state:
        w_init = {"Kitchen scraps": 2.0, "Dry leaves": 3.0}
        d3_init, d7_init = 0.0, 0.0
        s_date_init = date.today().isoformat()
        m_lbl_init = "Turned Pile"
        try:
            with sqlite3.connect(DB_FILE) as conn:
                row = conn.execute(
                    "SELECT weights_json, day3_temp, day7_temp, start_date, method_label FROM compost_state WHERE id = 1"
                ).fetchone()
                if row:
                    parsed = json.loads(row[0])
                    if isinstance(parsed, dict) and parsed:
                        w_init = {str(k): float(v) for k, v in parsed.items() if float(v) > 0}
                    d3_init = float(row[1] or 0.0)
                    d7_init = float(row[2] or 0.0)
                    if row[3]:
                        s_date_init = row[3]
                    if row[4]:
                        m_lbl_init = row[4]
        except (sqlite3.Error, ValueError, TypeError):
            pass
        st.session_state.waste_weights = w_init
        st.session_state.analysed_weights = dict(w_init)
        st.session_state.day3_temp = d3_init
        st.session_state.day7_temp = d7_init
        st.session_state.compost_start_date = date.fromisoformat(s_date_init)
        st.session_state.compost_method_label = m_lbl_init

    if "pd_step" not in st.session_state:
        st.session_state.pd_step = 0
    if "pd_plant_id" not in st.session_state:
        st.session_state.pd_plant_id = "tomato"
    if "pd_answers" not in st.session_state:
        st.session_state.pd_answers = {}
    if "pd_report" not in st.session_state:
        st.session_state.pd_report = None

    if "pd_outcomes" not in st.session_state:
        outs: List[Dict[str, str]] = []
        try:
            with sqlite3.connect(DB_FILE) as conn:
                for d_str, p_lbl, out_txt in conn.execute(
                    "SELECT log_date, plant_label, outcome FROM doctor_outcomes ORDER BY id DESC LIMIT 20"
                ).fetchall():
                    outs.append({"date": d_str, "plant": p_lbl, "status": out_txt})
        except sqlite3.Error:
            pass
        st.session_state.pd_outcomes = outs

    if "active_health_report" not in st.session_state:
        st.session_state.active_health_report = None
    if "saved_health_reports" not in st.session_state:
        st.session_state.saved_health_reports = _load_health_reports_db()


_load_initial_state()
_apply_theme(st.session_state.dark_mode)


# ==================== GROWTH TIMELINE & 21-DAY COMPOST SYNC ====================
def _configured_growth_stages(plant: Dict[str, Any], plant_entry: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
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

    out: List[Dict[str, Any]] = []
    for stg in base_stages:
        s_copy = dict(stg)
        s_copy["focus"] = f"{s_copy['focus']} {container_note} {env_tag}"
        s_copy["feeding"] = f"{s_copy['feeding']} Check soil moisture first; water only when needed."
        out.append(s_copy)
    return out


def _sync_plant_growth_schedule_to_calendar(plant: Dict[str, Any], plant_entry: Dict[str, Any]) -> int:
    pid = plant["id"]
    _delete_auto_plant_reminders_from_date(pid, date.today().isoformat())

    if not bool(plant_entry.get("auto_schedule", True)) or bool(plant_entry.get("paused", False)):
        return 0

    planted_on = date.fromisoformat(plant_entry["planted_on"])
    stages = _configured_growth_stages(plant, plant_entry)
    plant_lbl = f"{plant['emoji']} {plant['name']}"
    variety = plant_entry.get("variety", "Standard variety")
    container = plant_entry.get("container_type", "Pot / Grow bag")
    note = plant_entry.get("note", "")

    added = 0
    existing_keys = {(r.get("date"), r.get("plant_id"), r.get("title")) for r in st.session_state.custom_reminders}

    day_cursor = 1
    for stg in stages:
        target_d = planted_on + timedelta(days=day_cursor - 1)
        if target_d >= date.today():
            title = f"{stg['label']}: {stg['short_goal']} ({variety})"
            if (target_d.isoformat(), pid, title) not in existing_keys:
                _add_reminder_db(
                    {
                        "date": target_d.isoformat(),
                        "plant_label": plant_lbl,
                        "plant_id": pid,
                        "title": title,
                        "detail": (
                            f"Check soil moisture before watering. {stg['focus']} "
                            f"Care/feeding: {stg['feeding']}{(' · ' + note) if note else ''}"
                        ),
                        "category": "Plant care",
                        "event_type": "Plant inspection",
                        "time_slot": "Morning",
                        "priority": "High" if "Harvest" in stg["label"] or "Flowering" in stg["label"] else "Normal",
                        "reminder_pref": "Morning on scheduled day",
                        "recurrence": "None",
                        "tags": f"growth-stage,{container.lower().replace(' ', '-')}",
                        "auto_generated": True,
                    }
                )
                existing_keys.add((target_d.isoformat(), pid, title))
                added += 1
        next_max = min(int(stg.get("max_day", 90)), 120)
        day_cursor = max(day_cursor + 7, next_max + 1)

    for wk in range(1, 11):
        wk_day = wk * 7
        target_wk = planted_on + timedelta(days=wk_day)
        if target_wk >= date.today():
            cur_stg = get_current_stage_for_plant(plant, wk_day + 1)
            title = f"Week {wk} check: moisture, pests & growth ({cur_stg['short_goal']})"
            if (target_wk.isoformat(), pid, title) not in existing_keys:
                _add_reminder_db(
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
                    }
                )
                existing_keys.add((target_wk.isoformat(), pid, title))
                added += 1

    return added


def _sync_compost_21d_to_calendar(start_day: date, turning_days: List[int]) -> int:
    _delete_auto_plant_reminders_from_date("compost_21d", start_day.isoformat())
    existing = {(r.get("date"), r.get("plant_id"), r.get("title")) for r in st.session_state.custom_reminders}
    added = 0

    for d_num in range(1, 22):
        d_date = start_day + timedelta(days=d_num - 1)
        is_turn = d_num in turning_days
        if d_num == 1:
            title = "Day 1: Build & moisten turned compost pile"
            detail = "Layer greens & browns evenly; moisten to wring-out sponge dampness; record starting temperature."
            ev_type, prio = "Added compost", "High"
        elif is_turn:
            title = f"Day {d_num}: Turn compost pile for aeration"
            detail = "Move outer material toward the centre for oxygen; check moisture, odour, and temperature; log turning."
            ev_type, prio = "Added compost", "High"
        elif d_num in (3, 7, 14, 21):
            maturity_note = (
                "Day 21 checkpoint: Evaluate actual compost condition (dark crumb, earthy smell, cool/stable temp) rather than assuming readiness automatically."
                if d_num == 21
                else "Record core temperature, check moisture & smell, and note pile appearance."
            )
            title = f"Day {d_num}: Compost temperature, moisture & odour check"
            detail = maturity_note
            ev_type, prio = "Garden observation", "Normal"
        else:
            title = f"Day {d_num}: Quick compost moisture & smell check"
            detail = "Check that pile stays damp like a wrung-out sponge and smells earthy (not sour/ammonia)."
            ev_type, prio = "Garden observation", "Low"

        key = (d_date.isoformat(), "compost_21d", title)
        if key not in existing:
            _add_reminder_db(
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
                }
            )
            existing.add(key)
            added += 1

    return added


# ==================== UNIFIED CHECKLIST & CALENDAR TASKS ====================
def _tasks_for_plant_on_date(plant: Dict[str, Any], plant_entry: Dict[str, Any], target_day: date) -> List[Dict[str, Any]]:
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
        meta = st.session_state.task_meta.get(t["key"], {})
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


def _all_tasks_on_date(
    target_day: date,
    plant_filter: str = "All plants",
    cat_filter: str = "All categories",
    search_query: str = "",
) -> List[Dict[str, Any]]:
    plant_map = {p["id"]: p for p in PLANTS_DB}
    items: List[Dict[str, Any]] = []
    q_low = search_query.strip().lower()

    for entry in st.session_state.garden_plants:
        pl = plant_map.get(entry["plant_id"])
        if not pl:
            continue
        label_str = f"{pl['emoji']} {pl['name']}"
        if plant_filter != "All plants" and label_str != plant_filter:
            continue
        for t in _tasks_for_plant_on_date(pl, entry, target_day):
            if cat_filter != "All categories" and t["category"] != cat_filter:
                continue
            if q_low and q_low not in f"{t['title']} {t['detail']} {t['stage']} {t['category']}".lower():
                continue
            items.append(t)

    for t_key, m_info in st.session_state.task_meta.items():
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

    for idx, rem in enumerate(st.session_state.custom_reminders):
        if rem["date"] == target_day.isoformat():
            if plant_filter != "All plants" and rem["plant_label"] != plant_filter:
                continue
            rem_cat = rem.get("category", "Custom note / task")
            if cat_filter != "All categories" and rem_cat != cat_filter:
                continue
            slot = rem.get("time_slot", "Morning")
            time_str = (
                f"{rem['start_time']}–{rem['end_time']}"
                if rem.get("start_time") and rem.get("end_time")
                else (rem.get("start_time") or slot)
            )
            title_txt = (
                f"{rem['plant_label']} — {rem['title']}"
                if rem.get("plant_label") and rem["plant_label"] != "None (No plant)"
                else rem["title"]
            )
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


# ==================== CALENDAR (DAYLIO × GOOGLE CALENDAR) ====================
def _day_indicators(d_obj: date) -> Tuple[List[Dict[str, Any]], List[str], List[str], str]:
    tasks = _all_tasks_on_date(
        d_obj,
        st.session_state.cal_plant_filter,
        st.session_state.cal_cat_filter,
        st.session_state.cal_search,
    )
    dots: List[str] = []
    moods: List[str] = []
    for t in tasks:
        cat = t.get("category", "Custom note / task")
        is_done = bool(st.session_state.task_completions.get(t["key"], False))
        dot_color = (
            t.get("color")
            if t.get("plant_id") not in (None, "custom", "compost_21d")
            else CATEGORY_COLORS.get(cat, "#344E41")
        )
        dots.append(dot_color)
        if t.get("mood"):
            moods.append(t["mood"])
        if is_done:
            dots.append("#2E7D32")
    unique_dots = list(dict.fromkeys(dots))[:5]
    mood_badge = moods[0].split(" ")[0] if moods else ""
    return tasks, unique_dots, moods, mood_badge


def _render_calendar_views(focus_day: date) -> None:
    view_modes = ["Day", "3-Day", "Week", "Month", "Agenda"]
    v_cols = st.columns(len(view_modes))
    for col, vm in zip(v_cols, view_modes):
        with col:
            if st.button(
                vm,
                key=f"cal_vm_{vm}",
                use_container_width=True,
                type="primary" if st.session_state.cal_view_mode == vm else "secondary",
            ):
                st.session_state.cal_view_mode = vm
                st.rerun()

    mode = st.session_state.cal_view_mode
    year, month = focus_day.year, focus_day.month

    nav_l, nav_mid, nav_today, nav_r = st.columns([1.0, 2.3, 1.0, 1.0])
    with nav_l:
        if st.button("◀", key="gcal_prev", use_container_width=True):
            if mode == "Day":
                st.session_state.selected_day = focus_day - timedelta(days=1)
            elif mode == "3-Day":
                st.session_state.selected_day = focus_day - timedelta(days=3)
            elif mode == "Week":
                st.session_state.selected_day = focus_day - timedelta(days=7)
            else:
                st.session_state.selected_day = date(year, month, 1) - timedelta(days=1)
            st.session_state.editing_rem_idx = None
            st.rerun()
    with nav_mid:
        header_txt = f"{calendar.month_name[month]} {year}" if mode in ("Month", "Agenda") else focus_day.strftime("%d %b %Y")
        st.markdown(
            f"<div style='text-align:center; font-family:\"Fraunces\",serif; font-size:1.15rem; font-weight:700; padding-top:4px;'>{header_txt}</div>",
            unsafe_allow_html=True,
        )
    with nav_today:
        if st.button("Today", key="gcal_today", use_container_width=True):
            st.session_state.selected_day = date.today()
            st.session_state.editing_rem_idx = None
            st.rerun()
    with nav_r:
        if st.button("▶", key="gcal_next", use_container_width=True):
            if mode == "Day":
                st.session_state.selected_day = focus_day + timedelta(days=1)
            elif mode == "3-Day":
                st.session_state.selected_day = focus_day + timedelta(days=3)
            elif mode == "Week":
                st.session_state.selected_day = focus_day + timedelta(days=7)
            else:
                last_d = calendar.monthrange(year, month)[1]
                st.session_state.selected_day = date(year, month, last_d) + timedelta(days=1)
            st.session_state.editing_rem_idx = None
            st.rerun()

    if mode == "Month":
        cols_h = st.columns(7)
        for col, day_h in zip(cols_h, ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]):
            with col:
                st.markdown(
                    f"<div style='text-align:center; font-size:0.76rem; font-weight:700; color:#76543B; padding:2px 0 4px 0;'>{day_h}</div>",
                    unsafe_allow_html=True,
                )

        cal = calendar.Calendar(firstweekday=0)
        for week in cal.monthdayscalendar(year, month):
            row_cols = st.columns(7)
            for i, d_num in enumerate(week):
                with row_cols[i]:
                    if d_num == 0:
                        st.write("")
                    else:
                        d_obj = date(year, month, d_num)
                        ev_list, dots, _, mood_ico = _day_indicators(d_obj)
                        is_sel = d_obj == st.session_state.selected_day
                        is_real_today = d_obj == date.today()
                        lbl = f"{d_num}•" if is_real_today and not is_sel else f"{d_num}"
                        if ev_list:
                            lbl = f"{lbl} ({len(ev_list)})"
                        if st.button(
                            lbl,
                            key=f"gcal_m_{d_obj.isoformat()}",
                            use_container_width=True,
                            type="primary" if is_sel else "secondary",
                        ):
                            st.session_state.selected_day = d_obj
                            st.session_state.editing_rem_idx = None
                            st.rerun()
                        dots_html = "".join(f"<span class='tt-dot' style='background:{dc};'></span>" for dc in dots)
                        mood_html = f"<div class='tt-mood-tag'>{mood_ico}</div>" if mood_ico else ""
                        st.markdown(f"<div class='tt-dot-row'>{dots_html}</div>{mood_html}", unsafe_allow_html=True)

    elif mode in ("3-Day", "Week"):
        span = 3 if mode == "3-Day" else 7
        s_cols = st.columns(span)
        for offset in range(span):
            d_obj = focus_day + timedelta(days=offset)
            ev_list, dots, _, mood_ico = _day_indicators(d_obj)
            done_n = sum(1 for x in ev_list if st.session_state.task_completions.get(x["key"], False))
            with s_cols[offset]:
                if st.button(
                    f"{d_obj.strftime('%a %d')}\n{done_n}/{len(ev_list)}",
                    key=f"gcal_span_{d_obj.isoformat()}",
                    use_container_width=True,
                    type="primary" if d_obj == st.session_state.selected_day else "secondary",
                ):
                    st.session_state.selected_day = d_obj
                    st.rerun()
                dots_html = "".join(f"<span class='tt-dot' style='background:{dc};'></span>" for dc in dots)
                st.markdown(f"<div class='tt-dot-row'>{dots_html}</div><div class='tt-mood-tag'>{mood_ico}</div>", unsafe_allow_html=True)

    elif mode == "Day":
        ev_list, _, moods, _ = _day_indicators(focus_day)
        done_n = sum(1 for x in ev_list if st.session_state.task_completions.get(x["key"], False))
        st.markdown(
            f"<div class='tt-card-sage'><b>{focus_day.strftime('%A, %d %B %Y')}</b> · {done_n}/{len(ev_list)} items completed"
            f"{(' · Mood/condition: ' + ', '.join(moods)) if moods else ''}</div>",
            unsafe_allow_html=True,
        )

    else:
        st.markdown("#### Upcoming Agenda (14 Days)")
        any_ag = False
        for off in range(14):
            d_obj = focus_day + timedelta(days=off)
            ev_list = _all_tasks_on_date(d_obj, st.session_state.cal_plant_filter, st.session_state.cal_cat_filter, st.session_state.cal_search)
            if ev_list:
                any_ag = True
                done_ag = sum(1 for x in ev_list if st.session_state.task_completions.get(x["key"], False))
                st.markdown(f"**{d_obj.strftime('%a, %d %b')}** ({done_ag}/{len(ev_list)} done)")
                for item in ev_list[:4]:
                    st.caption(f"• [{item['category']}] {item['title']} ({item.get('time_slot', 'Morning')})")
        if not any_ag:
            st.caption("No scheduled items in the next 14 days for the active filters.")

    legend_html = " · ".join(
        f"<span><span class='tt-dot' style='background:{hc}; margin-right:3px;'></span>{cn}</span>"
        for cn, hc in CATEGORY_COLORS.items()
    )
    st.markdown(
        f"<div style='font-size:0.74rem; color:#76543B; margin-top:6px;'>{legend_html} · <span class='tt-dot' style='background:#2E7D32;'></span>Completed</div>",
        unsafe_allow_html=True,
    )


# ==================== GOOGLE CALENDAR-STYLE EVENT CREATOR (+) ====================
def _render_google_event_creator(default_day: date, entry_mode: str = "Plant Entry", key_prefix: str = "ev_create") -> None:
    plant_options = ["None (No plant)", "General Garden"] + [f"{p['emoji']} {p['name']}" for p in PLANTS_DB]
    plant_id_map = {f"{p['emoji']} {p['name']}": p["id"] for p in PLANTS_DB}

    if entry_mode == "Plant Entry":
        ev_type = st.selectbox("Plant entry type", PLANT_EVENT_TYPES, key=f"{key_prefix}_ptype")
        default_cat = "Plant problem" if any(
            k in ev_type.lower()
            for k in ["pest", "disease", "yellow", "wilt", "poor growth", "dry", "wet", "forgot", "problem"]
        ) else ("Plant care" if ev_type != "Added compost" else "Compost")
        default_plant = plant_options[2] if len(plant_options) > 2 else "General Garden"
    else:
        ev_type = st.selectbox("Custom entry type", CUSTOM_EVENT_TYPES, key=f"{key_prefix}_ctype")
        default_cat = "Custom note / task"
        default_plant = "None (No plant)"

    ev_title = st.text_input(
        "Title",
        value="" if entry_mode == "Plant Entry" else f"{ev_type}",
        placeholder="e.g., Lower leaf yellowing on tomato / Checked compost warmth",
        key=f"{key_prefix}_title",
    )

    c1, c2 = st.columns(2)
    with c1:
        cat_choices = EVENT_CATEGORIES + ["Custom category"]
        cat_pick = st.selectbox(
            "Category",
            cat_choices,
            index=cat_choices.index(default_cat) if default_cat in cat_choices else 4,
            key=f"{key_prefix}_cat",
        )
        custom_cat_txt = ""
        if cat_pick == "Custom category":
            custom_cat_txt = st.text_input("Custom category name", placeholder="e.g., Monsoon prep", key=f"{key_prefix}_custom_cat")
        ev_date = st.date_input("Date", value=default_day, key=f"{key_prefix}_date")
    with c2:
        p_idx = plant_options.index(default_plant) if default_plant in plant_options else 0
        ev_plant = st.selectbox("Associated plant (optional)", plant_options, index=p_idx, key=f"{key_prefix}_plant")
        ev_prio = st.selectbox("Priority", ["Low", "Normal", "High"], index=1, key=f"{key_prefix}_prio")

    all_day = st.checkbox("All-day event", value=True, key=f"{key_prefix}_allday")
    start_t, end_t, slot_t = "", "", "Morning"
    if not all_day:
        tc1, tc2 = st.columns(2)
        with tc1:
            start_t = st.time_input("Start time", key=f"{key_prefix}_st").strftime("%H:%M")
        with tc2:
            end_t = st.time_input("End time", key=f"{key_prefix}_et").strftime("%H:%M")
        slot_t = f"{start_t}–{end_t}"
    else:
        slot_t = st.selectbox("Time of day", ["Morning", "Afternoon", "Evening", "All day"], key=f"{key_prefix}_slot")

    rc1, rc2 = st.columns(2)
    with rc1:
        ev_rec = st.selectbox("Recurrence", ["None", "Daily", "Every 3 days", "Weekly", "Monthly"], key=f"{key_prefix}_rec")
        ev_rem = st.selectbox("Reminder", ["On day (Morning)", "Evening before", "None"], key=f"{key_prefix}_rem")
    with rc2:
        ev_mood = st.selectbox("Garden mood / condition", [""] + MOOD_CONDITIONS, key=f"{key_prefix}_mood")
        ev_tags = st.text_input("Custom tags", placeholder="e.g., terrace, nitrogen, watch", key=f"{key_prefix}_tags")

    ev_detail = st.text_area(
        "Description & observations",
        placeholder="Record soil feel, leaf signs, weather, or care notes...",
        height=70,
        key=f"{key_prefix}_detail",
    )
    photo_up = st.file_uploader("Attach photograph (optional)", type=["jpg", "jpeg", "png"], key=f"{key_prefix}_photo")
    photo_name = photo_up.name if photo_up is not None else ""
    if photo_up is not None:
        st.image(photo_up, caption=f"Attached: {photo_name}", width=220)

    if st.button("Save Event", type="primary", use_container_width=True, key=f"{key_prefix}_save"):
        final_title = ev_title.strip() or ev_type
        final_cat = custom_cat_txt.strip() if cat_pick == "Custom category" and custom_cat_txt.strip() else cat_pick
        pid_val = plant_id_map.get(ev_plant, "custom")

        rec_offsets = {
            "None": [0],
            "Daily": list(range(0, 7)),
            "Every 3 days": [0, 3, 6, 9, 12],
            "Weekly": [0, 7, 14, 21],
            "Monthly": [0, 30],
        }.get(ev_rec, [0])

        for off in rec_offsets:
            d_occ = ev_date + timedelta(days=off)
            _add_reminder_db(
                {
                    "date": d_occ.isoformat(),
                    "plant_label": ev_plant,
                    "plant_id": pid_val,
                    "title": final_title,
                    "detail": ev_detail.strip() or f"{ev_type} recorded.",
                    "category": final_cat,
                    "event_type": ev_type,
                    "time_slot": slot_t,
                    "start_time": start_t,
                    "end_time": end_t,
                    "all_day": all_day,
                    "priority": ev_prio,
                    "reminder_pref": ev_rem,
                    "recurrence": ev_rec,
                    "tags": ev_tags.strip(),
                    "mood": ev_mood,
                    "photo_name": photo_name,
                    "auto_generated": False,
                }
            )

        if pid_val in plant_id_map and final_cat == "Plant problem":
            for gp in st.session_state.garden_plants:
                if gp["plant_id"] == pid_val and gp.get("status") == "Growing":
                    gp["status"] = "Ruined / Struggled"
            _save_garden_plants(st.session_state.garden_plants)

        st.session_state.selected_day = ev_date
        st.success(f"Saved '{final_title}' ({len(rec_offsets)} occurrence(s)) to calendar!")
        st.rerun()


# ==================== DAILY CHECKLIST ====================
def _render_daily_checklist(sel_day: date, show_split_sections: bool = False) -> None:
    day_tasks = _all_tasks_on_date(sel_day)
    done_tasks = [t for t in day_tasks if st.session_state.task_completions.get(t["key"], False)]
    pending_tasks = [t for t in day_tasks if not st.session_state.task_completions.get(t["key"], False)]
    done_c = len(done_tasks)
    tot_c = len(day_tasks)
    pct = int((done_c / tot_c) * 100) if tot_c else 0

    st.markdown(f"### Today's Garden Checklist · {sel_day.strftime('%d %b %Y')}")
    st.progress(pct / 100.0, text=f"Today's progress: {done_c}/{tot_c} tasks completed ({pct}%)")

    if not day_tasks:
        st.markdown(
            "<div class='tt-card'>No checklist tasks on this date yet. Add a plant in <b>Lib → My Plants</b> or create an event via <b>➕ Add</b>.</div>",
            unsafe_allow_html=True,
        )
        return

    ordered_groups = [("Pending Tasks", pending_tasks), ("Completed Tasks", done_tasks)] if show_split_sections else [("Checklist", day_tasks)]

    for grp_title, grp_items in ordered_groups:
        if show_split_sections:
            st.markdown(f"#### {grp_title} ({len(grp_items)})")
        for t in grp_items:
            t_key = t["key"]
            was_done = bool(st.session_state.task_completions.get(t_key, False))
            prio = t.get("priority", "Normal")
            extra_badges = []
            if t.get("missed_reason"):
                extra_badges.append(f"Missed note: {t['missed_reason']}")
            if t.get("note"):
                extra_badges.append(f"Note: {t['note']}")
            if t.get("photo_name"):
                extra_badges.append(f"Photo: {t['photo_name']}")
            extra_html = f"<div style='font-size:0.8rem; color:#76543B; margin-top:4px;'>{' · '.join(extra_badges)}</div>" if extra_badges else ""

            st.markdown(
                f"""
                <div class="tt-card">
                  <div style="font-weight:700; color:#344E41;">{t['emoji']} {t['title']}</div>
                  <div style="font-size:0.78rem; color:#76543B; margin-top:2px;">
                    Plant: <b>{t.get('plant_label', t['plant_name'])}</b> · Time: <b>{t.get('time_slot', 'Morning')}</b> ·
                    Priority: <b>{prio}</b> · {t['stage']}
                  </div>
                  <div style="margin-top:6px; font-size:0.9rem;">{t['detail']}</div>
                  {extra_html}
                </div>
                """,
                unsafe_allow_html=True,
            )

            chk_label = "Completed (tap to undo)" if was_done else "Mark task completed"
            new_done = st.checkbox(chk_label, value=was_done, key=f"chk_{t_key}")
            if new_done != was_done:
                st.session_state.task_completions[t_key] = new_done
                _save_task_completion(t_key, new_done)
                st.rerun()

            with st.expander("Edit / Postpone / Log missed reason or photo", expanded=False):
                cur_m = st.session_state.task_meta.get(t_key, {})
                m_title = st.text_input("Task title", value=t["title"], key=f"mt_{t_key}")
                m_prio = st.selectbox(
                    "Priority",
                    ["Low", "Normal", "High"],
                    index=["Low", "Normal", "High"].index(prio) if prio in ("Low", "Normal", "High") else 1,
                    key=f"mp_{t_key}",
                )
                m_reason = st.text_input("Why missed (if applicable)", value=cur_m.get("missed_reason", ""), key=f"mr_{t_key}")
                m_note = st.text_area("Observation / note", value=cur_m.get("note", ""), height=60, key=f"mn_{t_key}")
                m_post = st.date_input(
                    "Postpone to date",
                    value=date.fromisoformat(cur_m["postponed_to"]) if cur_m.get("postponed_to") else sel_day,
                    key=f"md_{t_key}",
                )
                m_photo = st.file_uploader("Attach photo", type=["jpg", "jpeg", "png"], key=f"mph_{t_key}")
                p_name = m_photo.name if m_photo is not None else cur_m.get("photo_name", "")

                ec1, ec2, ec3 = st.columns(3)
                with ec1:
                    if st.button("Save details", type="primary", key=f"msave_{t_key}", use_container_width=True):
                        updated_meta = {
                            "title_override": m_title.strip() or t["title"],
                            "detail_override": t["detail"],
                            "priority": m_prio,
                            "missed_reason": m_reason.strip(),
                            "note": m_note.strip(),
                            "photo_name": p_name,
                            "postponed_to": m_post.isoformat() if m_post != sel_day else cur_m.get("postponed_to", ""),
                        }
                        st.session_state.task_meta[t_key] = updated_meta
                        _save_task_meta_db(t_key, updated_meta)
                        st.rerun()
                with ec2:
                    if st.button("Postpone +1d", key=f"mpost1_{t_key}", use_container_width=True):
                        nxt_d = (sel_day + timedelta(days=1)).isoformat()
                        updated_meta = {**cur_m, "postponed_to": nxt_d, "missed_reason": m_reason.strip() or "Postponed by user"}
                        st.session_state.task_meta[t_key] = updated_meta
                        _save_task_meta_db(t_key, updated_meta)
                        st.rerun()
                with ec3:
                    if t.get("is_custom") and "rem_idx" in t and st.button("Delete task", key=f"mdel_{t_key}", use_container_width=True):
                        _delete_reminder_db(t["rem_idx"])
                        st.rerun()


# ==================== UNIFIED CHECKLIST SYSTEM ====================
def _render_unified_checklist_system() -> None:
    st.markdown("### Complete Checklist System")
    today = date.today()

    scope_view = st.selectbox(
        "Checklist scope",
        [
            "Today's checklist",
            "Tomorrow's checklist",
            "Weekly checklist (7 days)",
            "Monthly checklist (30 days)",
            "Individual plant checklist",
            "Compost checklist",
            "Custom checklist",
        ],
        key="uni_scope",
    )

    f1, f2, f3 = st.columns(3)
    with f1:
        status_filter = st.selectbox("Filter", ["All", "Pending", "Completed", "Overdue", "High priority"], key="uni_status_f")
    with f2:
        plant_opts = ["All plants"] + [f"{p['emoji']} {p['name']}" for p in PLANTS_DB]
        plant_filter = st.selectbox("Plant filter", plant_opts, key="uni_plant_f")
    with f3:
        bulk_action = st.selectbox("Bulk action", ["None", "Mark visible completed", "Mark visible pending", "Postpone visible +1d"], key="uni_bulk")

    if scope_view == "Today's checklist":
        dates_to_scan = [today]
    elif scope_view == "Tomorrow's checklist":
        dates_to_scan = [today + timedelta(days=1)]
    elif scope_view == "Weekly checklist (7 days)":
        dates_to_scan = [today + timedelta(days=i) for i in range(7)]
    elif scope_view == "Monthly checklist (30 days)":
        dates_to_scan = [today + timedelta(days=i) for i in range(30)]
    else:
        dates_to_scan = [today + timedelta(days=i) for i in range(-7, 15)]

    collected: List[Dict[str, Any]] = []
    for d_scan in dates_to_scan:
        for item in _all_tasks_on_date(d_scan, plant_filter=plant_filter):
            if scope_view == "Compost checklist" and item.get("category") != "Compost" and item.get("plant_id") != "compost_21d":
                continue
            if scope_view == "Custom checklist" and not item.get("is_custom"):
                continue
            is_done = bool(st.session_state.task_completions.get(item["key"], False))
            is_overdue = (not is_done) and (item.get("date", "") < today.isoformat())
            if status_filter == "Pending" and is_done:
                continue
            if status_filter == "Completed" and not is_done:
                continue
            if status_filter == "Overdue" and not is_overdue:
                continue
            if status_filter == "High priority" and item.get("priority") != "High":
                continue
            item["is_done"] = is_done
            item["is_overdue"] = is_overdue
            collected.append(item)

    all_today = _all_tasks_on_date(today)
    today_done = sum(1 for x in all_today if st.session_state.task_completions.get(x["key"], False))
    garden_pct = int((today_done / len(all_today)) * 100) if all_today else 0
    st.progress(garden_pct / 100.0, text=f"Overall garden today: {today_done}/{len(all_today)} ({garden_pct}%) · Showing {len(collected)} items")

    if bulk_action != "None" and collected and st.button(f"Apply '{bulk_action}' to {len(collected)} items", type="primary"):
        for c_item in collected:
            ck = c_item["key"]
            if bulk_action == "Mark visible completed":
                st.session_state.task_completions[ck] = True
                _save_task_completion(ck, True)
            elif bulk_action == "Mark visible pending":
                st.session_state.task_completions[ck] = False
                _save_task_completion(ck, False)
            elif bulk_action == "Postpone visible +1d":
                cur_m = st.session_state.task_meta.get(ck, {})
                base_d = date.fromisoformat(c_item.get("date", today.isoformat()))
                upd = {**cur_m, "postponed_to": (base_d + timedelta(days=1)).isoformat()}
                st.session_state.task_meta[ck] = upd
                _save_task_meta_db(ck, upd)
        st.rerun()

    for c_item in collected[:40]:
        ck = c_item["key"]
        badge = "✅ Done" if c_item["is_done"] else ("⚠️ Overdue" if c_item["is_overdue"] else "⬜ Pending")
        nd = st.checkbox(
            f"[{badge}] {c_item.get('date')} · {c_item['emoji']} {c_item['title']} ({c_item.get('priority', 'Normal')})",
            value=c_item["is_done"],
            key=f"uni_chk_{ck}",
        )
        if nd != c_item["is_done"]:
            st.session_state.task_completions[ck] = nd
            _save_task_completion(ck, nd)
            st.rerun()


# ==================== YOUR PLANTS & GROWTH TIMELINES ====================
def _render_my_plants_and_timelines() -> None:
    st.markdown("## Your Plants & Growth Timelines")
    st.caption("Configure growing conditions, generate automatic growth schedules, and sync tasks to the calendar.")

    plant_lookup = {p["id"]: p for p in PLANTS_DB}
    labels_all = [f"{p['emoji']} {p['name']} ({p['category']} · {p['days_to_ready']})" for p in PLANTS_DB]
    label_to_id = {f"{p['emoji']} {p['name']} ({p['category']} · {p['days_to_ready']})": p["id"] for p in PLANTS_DB}

    st.markdown("<div class='tt-card-sage'><b>Register a New Plant &amp; Generate Growth Timeline</b></div>", unsafe_allow_html=True)
    new_plant_lbl = st.selectbox("Choose plant (up to 50 supported)", labels_all, key="mp_new_plant")
    p_c1, p_c2 = st.columns(2)
    with p_c1:
        new_plant_dt = st.date_input("Planting / transplanting date", value=date.today(), key="mp_new_dt")
        new_variety = st.text_input("Variety / cultivar", value="Standard variety", key="mp_new_var")
        new_container = st.selectbox("Growing setup", ["Pot / Grow bag", "Ground bed", "Raised bed"], key="mp_new_cont")
    with p_c2:
        new_climate = st.selectbox("Local climate", ["Warm / Subtropical", "Temperate / Mild", "Hot & Dry", "Humid / Monsoon"], key="mp_new_clim")
        new_season = st.selectbox("Season", ["Autumn / Winter", "Spring / Summer", "Monsoon"], key="mp_new_seas")
        new_color = st.selectbox("Calendar colour indicator", ["#344E41", "#B84A39", "#606C38", "#76543B", "#4A6B7C"], key="mp_new_col")

    new_note = st.text_input("Growing location / note", value="Terrace grow", placeholder="e.g., Sunny terrace grow bag", key="mp_new_note")
    new_height = st.number_input("Initial height (cm, optional)", min_value=0.0, max_value=400.0, value=0.0, step=1.0, key="mp_new_h")
    auto_sync = st.checkbox("Automatically generate & sync growth schedule to calendar", value=True, key="mp_new_sync")

    if st.button("Register Plant & Generate Timeline", type="primary", use_container_width=True):
        pid_sel = label_to_id[new_plant_lbl]
        pl_obj = plant_lookup[pid_sel]
        entry_obj = {
            "plant_id": pid_sel,
            "planted_on": new_plant_dt.isoformat(),
            "note": new_note.strip() or "Terrace grow",
            "status": "Growing",
            "variety": new_variety.strip() or "Standard variety",
            "container_type": new_container,
            "climate_zone": new_climate,
            "season": new_season,
            "auto_schedule": auto_sync,
            "paused": False,
            "height_cm": float(new_height),
            "photo_note": "",
            "plant_color": new_color,
        }
        st.session_state.garden_plants = [g for g in st.session_state.garden_plants if g["plant_id"] != pid_sel]
        st.session_state.garden_plants.append(entry_obj)
        _save_garden_plants(st.session_state.garden_plants)

        added_n = _sync_plant_growth_schedule_to_calendar(pl_obj, entry_obj) if auto_sync else 0
        st.success(f"Registered {pl_obj['emoji']} {pl_obj['name']} and synced {added_n} growth timeline reminders to calendar!")
        st.rerun()

    st.markdown("### Registered Plant Cards & Growth Timelines")
    for idx, gp in enumerate(list(st.session_state.garden_plants)):
        pl = plant_lookup.get(gp["plant_id"])
        if not pl:
            continue
        p_dt = date.fromisoformat(gp["planted_on"])
        age_d = max(1, (date.today() - p_dt).days + 1)
        cur_stg = get_current_stage_for_plant(pl, age_d)
        stages = _configured_growth_stages(pl, gp)
        stages_html = "".join(
            f"<li><b>{s['label']}:</b> {s['focus']} — <i>Watering &amp; feeding: {s['feeding']}</i></li>"
            for s in stages
        )

        pause_tag = " · <b>PAUSED</b>" if gp.get("paused") else ("" if gp.get("auto_schedule", True) else " · <i>Auto-sync off</i>")
        h_txt = f"{gp.get('height_cm', 0.0):.1f} cm" if gp.get("height_cm", 0.0) > 0 else "Not logged"

        st.markdown(
            f"""
            <div class="tt-card" style="border-left: 5px solid {gp.get('plant_color', '#344E41')};">
              <div style="font-weight:700; font-size:1.08rem; color:#344E41;">
                {pl['emoji']} {pl['name']} — Day {age_d}{pause_tag}
              </div>
              <div style="font-size:0.86rem; color:#76543B; margin-top:2px;">
                Maturity: <b>{pl['days_to_ready']}</b> · Current stage: <b>{cur_stg['label']}</b> ({cur_stg['short_goal']}) ·
                Growing location: <b>{gp.get('note', 'Home garden')}</b>
              </div>
              <div style="font-size:0.82rem; margin-top:4px;">
                Variety: <b>{gp.get('variety', 'Standard variety')}</b> · Setup: <b>{gp.get('container_type', 'Pot / Grow bag')}</b> ·
                Season/Climate: <b>{gp.get('season', '')} / {gp.get('climate_zone', '')}</b> · Height: <b>{h_txt}</b>
              </div>
              <ul style="margin:8px 0 0 0; padding-left:18px; font-size:0.89rem;">{stages_html}</ul>
            </div>
            """,
            unsafe_allow_html=True,
        )

        with st.expander(f"Update date, schedule settings, measurements or remove {pl['name']}", expanded=False):
            ed_dt = st.date_input("Planting / transplanting date", value=p_dt, key=f"ed_pdt_{idx}")
            ed_note = st.text_input("Growing location / note", value=gp.get("note", ""), key=f"ed_pnote_{idx}")
            ed_h = st.number_input("Growth measurement — height (cm)", min_value=0.0, max_value=400.0, value=float(gp.get("height_cm", 0.0)), step=0.5, key=f"ed_ph_{idx}")
            ed_pphoto = st.file_uploader("Plant progress photograph", type=["jpg", "jpeg", "png"], key=f"ed_pimg_{idx}")
            if ed_pphoto is not None:
                st.image(ed_pphoto, caption=f"{pl['name']} — {ed_pphoto.name}", width=200)
                gp["photo_note"] = ed_pphoto.name

            st_opts = ["Growing", "Harvested / Grown", "Ruined / Struggled"]
            cur_st = gp.get("status", "Growing")
            ed_st = st.selectbox("Plant status", st_opts, index=st_opts.index(cur_st) if cur_st in st_opts else 0, key=f"ed_pst_{idx}")
            ed_auto = st.checkbox("Automatic calendar scheduling enabled", value=bool(gp.get("auto_schedule", True)), key=f"ed_pauto_{idx}")
            ed_paused = st.checkbox("Pause automatic care schedule for this plant", value=bool(gp.get("paused", False)), key=f"ed_ppause_{idx}")

            c_save, c_del = st.columns(2)
            with c_save:
                if st.button("Save & Recalculate Future Schedule", type="primary", key=f"save_pl_{idx}", use_container_width=True):
                    gp["planted_on"] = ed_dt.isoformat()
                    gp["note"] = ed_note.strip() or "Home garden"
                    gp["height_cm"] = float(ed_h)
                    gp["status"] = ed_st
                    gp["auto_schedule"] = ed_auto
                    gp["paused"] = ed_paused
                    st.session_state.garden_plants[idx] = gp
                    _save_garden_plants(st.session_state.garden_plants)
                    n_synced = _sync_plant_growth_schedule_to_calendar(pl, gp)
                    st.success(f"Updated {pl['name']} and recalculated {n_synced} future calendar items.")
                    st.rerun()
            with c_del:
                if st.button("Remove plant", key=f"del_pl_{idx}", use_container_width=True):
                    st.session_state.garden_plants.pop(idx)
                    _save_garden_plants(st.session_state.garden_plants)
                    st.rerun()


# ==================== COMPOST (PIE CHART + ORIGINAL + 21-DAY TURNED PILE) ====================
def _render_compost_and_21d_timeline() -> None:
    st.markdown("## Compost")
    st.markdown("### Your compost mix")
    st.caption("Enter the materials you currently have (kg). You do not need to fill every field.")

    mat_keys = list(MATERIAL_LABELS.keys())
    cols = st.columns(2)
    for idx, m_key in enumerate(mat_keys):
        disp_lbl = MATERIAL_LABELS[m_key]
        cur_val = float(st.session_state.waste_weights.get(m_key, 0.0))
        with cols[idx % 2]:
            val = st.number_input(f"{disp_lbl} (kg)", min_value=0.0, max_value=500.0, value=cur_val, step=0.5, key=f"w_in_{m_key}")
            if val > 0:
                st.session_state.waste_weights[m_key] = val
            elif m_key in st.session_state.waste_weights:
                del st.session_state.waste_weights[m_key]

    cs_c1, cs_c2 = st.columns(2)
    with cs_c1:
        st.session_state.compost_start_date = st.date_input("21-day pile start date", value=st.session_state.compost_start_date, key="c21_start")
    with cs_c2:
        st.session_state.compost_method_label = st.selectbox("Compost method", ["Turned Pile", "Thermophilic Turned Bin"], key="c21_method")

    if st.button("Analyse my materials", type="primary", use_container_width=True):
        st.session_state.analysed_weights = dict(st.session_state.waste_weights)
        _save_compost_state_db(
            st.session_state.analysed_weights,
            st.session_state.day3_temp,
            st.session_state.day7_temp,
            st.session_state.compost_start_date.isoformat(),
            st.session_state.compost_method_label,
        )
        mix_tmp = analyze_mix(st.session_state.analysed_weights)
        sim_tmp = simulate_compost_21d(mix=mix_tmp, ambient_temp_c=28.0, enable_smart_turning=True)
        n_c = _sync_compost_21d_to_calendar(st.session_state.compost_start_date, sim_tmp.turning_days)
        st.success(f"Analysed mix and synced {n_c} compost days to the central calendar!")

    mix = analyze_mix(st.session_state.analysed_weights)

    # Restored Mixing Recipe Pie Chart
    st.markdown("### Mixing recipe")
    rec_items = {MATERIAL_LABELS.get(k, k): v for k, v in mix.recommended_weights.items() if v > 0}
    if rec_items:
        fig, ax = plt.subplots(figsize=(5.4, 3.4))
        fig.patch.set_facecolor("#FFFFFF")
        ax.set_facecolor("#FFFFFF")
        colors = ["#344E41", "#76543B", "#606C38", "#A3B18A", "#8B6B4A", "#4A6B5D", "#9B7B56", "#BAC6A5"]
        ax.pie(
            list(rec_items.values()),
            labels=[f"{k} ({v:.1f} kg)" for k, v in rec_items.items()],
            autopct="%1.0f%%",
            startangle=140,
            colors=colors[: len(rec_items)],
            textprops={"color": "#292D27", "fontsize": 9},
        )
        ax.set_title("Recommended Mixing Recipe", color="#344E41", fontsize=11, fontweight="bold")
        st.pyplot(fig)
        plt.close(fig)

    advice_html = "".join(f"<li>{item}</li>" for item in mix.plain_advice)
    st.markdown(
        f"""
        <div class="tt-card-sage">
          <b>Mix assessment: {mix.status_label}</b> · Total: <b>{mix.total_kg:.1f} kg</b> ·
          Moisture: <b>{mix.moisture_pct:.0f}%</b> · Wet/Dry balance: <b>{mix.cn_ratio:.0f}:1</b>
          <ul style="margin:6px 0 0 0; padding-left:18px;">{advice_html}</ul>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown("### Optional temperature check")
    st.caption("Optional: If you have a compost thermometer, enter your Day 3 and Day 7 centre readings. Skip if you don't have one.")
    t_c1, t_c2 = st.columns(2)
    with t_c1:
        st.session_state.day3_temp = st.number_input("Day 3 centre reading (°C)", min_value=0.0, max_value=80.0, value=float(st.session_state.day3_temp), step=0.5)
    with t_c2:
        st.session_state.day7_temp = st.number_input("Day 7 centre reading (°C)", min_value=0.0, max_value=80.0, value=float(st.session_state.day7_temp), step=0.5)
    _save_compost_state_db(
        st.session_state.analysed_weights,
        st.session_state.day3_temp,
        st.session_state.day7_temp,
        st.session_state.compost_start_date.isoformat(),
        st.session_state.compost_method_label,
    )

    obs_temp: Optional[tuple] = None
    if st.session_state.day7_temp > 0:
        obs_temp = (7, float(st.session_state.day7_temp))
    elif st.session_state.day3_temp > 0:
        obs_temp = (3, float(st.session_state.day3_temp))

    st.markdown("### 21-Day Pile Simulation: Turned vs. Unturned")
    st.markdown(
        """
        <div class="tt-card">
          <b>Turned pile</b>: regular mixing for fresh air · <b>Unturned pile</b>: left unmixed ·
          <b>Temperature</b>: estimated centre warmth · <b>Moisture</b>: wet/dry balance · <b>Turning days</b>: suggested days to mix.
        </div>
        """,
        unsafe_allow_html=True,
    )

    sim_turned = simulate_compost_21d(mix=mix, ambient_temp_c=28.0, enable_smart_turning=True, observed_reading=obs_temp)
    sim_unturned = simulate_compost_21d(mix=mix, ambient_temp_c=28.0, enable_smart_turning=False, observed_reading=obs_temp)

    s_c1, s_c2 = st.columns(2)
    with s_c1:
        st.markdown(
            f"""
            <div class="tt-card-sage">
              <b>Turned pile</b><br>
              • Temperature (peak): <b>{sim_turned.core_temp_c.max():.0f} °C</b><br>
              • Moisture: <b>{mix.moisture_pct:.0f}%</b> ({mix.status_label})<br>
              • Turning days: <b>{sim_turned.turning_days if sim_turned.turning_days else "None needed"}</b><br>
              • Low-air days: <b>{sim_turned.low_air_days_count} of 21</b>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with s_c2:
        st.markdown(
            f"""
            <div class="tt-card-brown">
              <b>Unturned pile</b><br>
              • Temperature (peak): <b>{sim_unturned.core_temp_c.max():.0f} °C</b><br>
              • Moisture: <b>{mix.moisture_pct:.0f}%</b><br>
              • Turning days: <b>None (unturned)</b><br>
              • Low-air days: <b>{sim_unturned.low_air_days_count} of 21</b>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown("### 21-Day Timeline – Turned Pile")
    st.caption("Each box shows the day, estimated centre temperature, lowest air %, and suggested turning days. Tap any day to log observations. Maturity depends on actual compost condition—not day 21 alone.")

    logs_21d = st.session_state.compost_21d_logs
    completed_21d_days = sum(1 for d_i in range(1, 22) if logs_21d.get(d_i, {}).get("done"))
    st.progress(completed_21d_days / 21.0, text=f"21-day timeline progress: {completed_21d_days}/21 days logged ({int((completed_21d_days/21)*100)}%)")

    for row_start in range(0, 21, 7):
        box_cols = st.columns(7)
        for offset in range(7):
            idx_d = row_start + offset
            day_val = int(sim_turned.days[idx_d])
            d_date = st.session_state.compost_start_date + timedelta(days=day_val - 1)
            d_log = logs_21d.get(day_val, {})
            temp_val = float(d_log.get("temp_c") or sim_turned.core_temp_c[idx_d])
            o2_val = float(sim_turned.min_oxygen_pct[idx_d])
            is_turn = day_val in sim_turned.turning_days
            is_done_d = bool(d_log.get("done"))
            status_ico = "✅" if is_done_d else ("🔄" if is_turn else "⬜")
            with box_cols[offset]:
                if st.button(
                    f"D{day_val} {status_ico}\n{temp_val:.0f}°C",
                    key=f"c21_box_{day_val}",
                    use_container_width=True,
                    type="primary" if st.session_state.selected_21d_day == day_val else "secondary",
                ):
                    st.session_state.selected_21d_day = day_val
                    st.rerun()
                st.markdown(f"<div class='tt-mood-tag'>{d_date.strftime('%d %b')} · {o2_val:.0f}%O₂</div>", unsafe_allow_html=True)

    sel_d21 = st.session_state.selected_21d_day
    sel_d21_date = st.session_state.compost_start_date + timedelta(days=sel_d21 - 1)
    cur_d21 = logs_21d.get(sel_d21, {})
    is_sug_turn = sel_d21 in sim_turned.turning_days

    st.markdown(f"#### Day {sel_d21} Compost Checklist & Observations ({sel_d21_date.strftime('%d %b %Y')})")
    st.markdown(
        f"<div class='tt-card'><b>Scheduled activity:</b> {'Turn pile for aeration + moisture/temp check' if is_sug_turn else 'Moisture, odour & temperature check'} · "
        f"<b>Est. core temp:</b> {sim_turned.core_temp_c[sel_d21 - 1]:.0f}°C · <b>Est. min air:</b> {sim_turned.min_oxygen_pct[sel_d21 - 1]:.0f}%</div>",
        unsafe_allow_html=True,
    )

    d21_c1, d21_c2 = st.columns(2)
    with d21_c1:
        d21_temp = st.number_input("Temperature (°C)", min_value=0.0, max_value=85.0, value=float(cur_d21.get("temp_c", 0.0)), step=0.5, key="d21_in_temp")
        d21_moist = st.selectbox(
            "Moisture condition",
            ["Wring-out damp", "Too dry", "Too wet / soggy"],
            index=["Wring-out damp", "Too dry", "Too wet / soggy"].index(cur_d21.get("moisture_cond", "Wring-out damp"))
            if cur_d21.get("moisture_cond", "Wring-out damp") in ["Wring-out damp", "Too dry", "Too wet / soggy"]
            else 0,
            key="d21_in_moist",
        )
        d21_odour = st.selectbox(
            "Odour observation",
            ["Earthy / forest floor", "Mild / neutral", "Sour / anaerobic", "Strong ammonia"],
            index=["Earthy / forest floor", "Mild / neutral", "Sour / anaerobic", "Strong ammonia"].index(cur_d21.get("odour", "Earthy / forest floor"))
            if cur_d21.get("odour", "Earthy / forest floor") in ["Earthy / forest floor", "Mild / neutral", "Sour / anaerobic", "Strong ammonia"]
            else 0,
            key="d21_in_odour",
        )
    with d21_c2:
        d21_mat = st.text_input("Material added", value=cur_d21.get("material_added", ""), placeholder="e.g., 0.5 kg dry leaves", key="d21_in_mat")
        d21_turned = st.checkbox("Turning activity completed", value=bool(cur_d21.get("turned", is_sug_turn)), key="d21_in_turned")
        d21_app = st.text_input("Compost appearance", value=cur_d21.get("appearance", "Warm dark crumb developing"), key="d21_in_app")

    d21_notes = st.text_area("Other observations & maturity notes", value=cur_d21.get("notes", ""), height=65, key="d21_in_notes")
    d21_done = st.checkbox("Mark Day checklist completed", value=bool(cur_d21.get("done", False)), key="d21_in_done")

    if st.button(f"Save Day {sel_d21} Compost Log", type="primary", use_container_width=True):
        entry_21 = {
            "day_num": sel_d21,
            "log_date": sel_d21_date.isoformat(),
            "temp_c": float(d21_temp),
            "moisture_cond": d21_moist,
            "odour": d21_odour,
            "material_added": d21_mat.strip(),
            "turned": bool(d21_turned),
            "appearance": d21_app.strip(),
            "notes": d21_notes.strip(),
            "done": bool(d21_done),
        }
        st.session_state.compost_21d_logs[sel_d21] = entry_21
        _save_compost_21d_log_db(sel_d21, entry_21)
        st.success(f"Saved Day {sel_d21} compost log!")
        st.rerun()


# ==================== GARDEN HEALTH REPORT ====================
def _build_health_report(scope: str, window_days: int, selected_plant_id: Optional[str]) -> Dict[str, Any]:
    today = date.today()
    start_d = today - timedelta(days=max(1, window_days) - 1)
    date_range_str = f"{start_d.isoformat()} to {today.isoformat()} ({window_days}-day window)"

    plant_map = {p["id"]: p for p in PLANTS_DB}
    target_entries = (
        [g for g in st.session_state.garden_plants if g["plant_id"] == selected_plant_id]
        if scope == "Individual Plant Report" and selected_plant_id
        else list(st.session_state.garden_plants)
    )

    healthy_count = attention_count = problem_count = harvest_watch_count = 0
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
            r for r in st.session_state.custom_reminders
            if r.get("plant_id") == pid or (pl["name"].lower() in r.get("plant_label", "").lower())
        ]
        p_task_keys = [k for k, done in st.session_state.task_completions.items() if done and f"|{pid}|" in k]
        problem_events = [
            r for r in p_rems
            if r.get("category") == "Plant problem"
            or any(w in f"{r.get('title', '')} {r.get('event_type', '')}".lower() for w in ["pest", "disease", "yellow", "wilt", "dry", "wet", "problem", "forgot"])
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

        evidence_list = [
            f"{len(p_task_keys)} completed care task(s) recorded." if p_task_keys else "No completed care tasks logged yet for this plant.",
            f"{len(water_events)} watering-related log(s) recorded." if water_events else "No standalone watering event logs recorded.",
            f"Recorded height: {gp['height_cm']} cm." if gp.get("height_cm", 0.0) > 0 else "No plant height measurement recorded yet.",
        ]
        possible_causes: List[Dict[str, str]] = []
        for pe in problem_events:
            p_name = pe.get("event_type") or pe.get("title") or "Recorded plant issue"
            problem_tally[p_name] = problem_tally.get(p_name, 0) + 1
            evidence_list.append(f"Logged {pe.get('date')}: '{pe.get('title')}' ({pe.get('detail') or 'no details'}).")
            possible_causes.append(
                {
                    "symptom": p_name,
                    "cause": f"Could relate to moisture balance ({gp.get('container_type', 'container')}), sun/wind/heat stress, nutrient balance, or pests/disease.",
                    "confidence": "Tentative / Needs field check",
                    "needed_info": "Feel soil 2–3 cm deep, check pot drainage, and inspect leaf undersides.",
                }
            )
        if not possible_causes:
            possible_causes.append(
                {
                    "symptom": f"Stage: {cur_stg['label']}",
                    "cause": "No problem logs recorded; continue routine moisture and pest/disease checks.",
                    "confidence": "Observation only",
                    "needed_info": "Periodic soil moisture & visual check.",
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
                "status": status,
                "height_cm": gp.get("height_cm", 0.0),
                "watering_summary": f"{len(water_events)} water log(s); {pl['while_growing']['watering']}",
                "nutrient_summary": f"{len(nutrient_events)} compost/fertiliser log(s); {cur_stg['feeding']}",
                "pest_disease_summary": f"{len(problem_events)} issue log(s); watch-out: {pl['while_growing']['problems']}",
                "evidence": evidence_list,
                "possible_causes": possible_causes,
                "follow_up_date": (today + timedelta(days=3 if problem_events else 7)).isoformat(),
            }
        )

    total_done = sum(1 for v in st.session_state.task_completions.values() if v)
    total_rec = len(st.session_state.task_completions)
    comp_rate = round((total_done / total_rec) * 100, 1) if total_rec else 0.0
    comp_logged_days = len([d for d, v in st.session_state.compost_21d_logs.items() if v.get("done") or v.get("temp_c", 0) > 0 or v.get("turned")])
    comp_kg = sum(float(v) for v in st.session_state.analysed_weights.values())

    summary_text = (
        f"Scope: {scope} ({date_range_str}). Plants: {len(target_entries)} "
        f"(Routine/healthy: {healthy_count}, Attention: {attention_count}, Issue logs: {problem_count}, Harvest/flowering watch: {harvest_watch_count}). "
        f"Checklist completion: {comp_rate}% ({total_done}/{total_rec}). Compost: {comp_kg:.1f} kg mix, {comp_logged_days}/21 days logged."
    )

    return {
        "generated_at": datetime.now().isoformat(timespec="minutes"),
        "scope": scope,
        "date_range": date_range_str,
        "overview": {
            "total_plants": len(target_entries),
            "healthy_plants": healthy_count,
            "attention_plants": attention_count,
            "problem_plants": problem_count,
            "harvest_watch_plants": harvest_watch_count,
            "total_custom_events": len(st.session_state.custom_reminders),
            "completion_rate_pct": comp_rate,
            "completed_tasks": total_done,
            "recorded_task_keys": total_rec,
            "compost_total_kg": comp_kg,
            "compost_logged_days": comp_logged_days,
        },
        "plant_reports": plant_reports,
        "problem_tally": problem_tally,
        "summary_text": summary_text,
    }


def _render_garden_health_report_section() -> None:
    st.markdown("## Garden Health Report")
    st.caption("Structured horticultural diagnostic report grounded in your recorded data.")

    r_c1, r_c2, r_c3 = st.columns(3)
    with r_c1:
        r_scope = st.selectbox("Report type", ["Full Garden Report", "Weekly Report", "Monthly Report", "Individual Plant Report"], key="hr_scope")
    with r_c2:
        r_win = st.number_input("Window (days)", min_value=1, max_value=365, value=7 if r_scope == "Weekly Report" else 30, key="hr_window")
    with r_c3:
        plant_choices = {f"{p['emoji']} {p['name']}": p["id"] for p in PLANTS_DB}
        sel_p_lbl = st.selectbox("Plant (for individual report)", list(plant_choices.keys()), key="hr_p_lbl")

    gb1, gb2 = st.columns(2)
    with gb1:
        if st.button("Generate Report Now", type="primary", use_container_width=True):
            st.session_state.active_health_report = _build_health_report(r_scope, int(r_win), plant_choices[sel_p_lbl])
            st.rerun()
    with gb2:
        if st.button("Save Report Snapshot", use_container_width=True):
            rep_snap = _build_health_report(r_scope, int(r_win), plant_choices[sel_p_lbl])
            st.session_state.active_health_report = rep_snap
            _save_health_report_db(rep_snap["scope"], rep_snap["date_range"], rep_snap["summary_text"], rep_snap)
            st.session_state.saved_health_reports = _load_health_reports_db()
            st.success("Saved report snapshot!")
            st.rerun()

    rep = st.session_state.active_health_report or _build_health_report(r_scope, int(r_win), plant_choices[sel_p_lbl])
    ov = rep["overview"]

    st.markdown(f"<div class='tt-card-sage'><b>Date Range:</b> {rep['date_range']} · Generated {rep['generated_at']}<br><span style='font-size:0.88rem;'>{rep['summary_text']}</span></div>", unsafe_allow_html=True)

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Plants", ov["total_plants"])
    m2.metric("Routine / OK", ov["healthy_plants"])
    m3.metric("Attention", ov["attention_plants"])
    m4.metric("Issue Logs", ov["problem_plants"])

    for pr in rep.get("plant_reports", []):
        ev_li = "".join(f"<li>{e}</li>" for e in pr.get("evidence", []))
        cause_li = "".join(
            f"<li><b>{c['symptom']}</b> (<i>{c['confidence']}</i>): {c['cause']} — <u>Check:</u> {c['needed_info']}</li>"
            for c in pr.get("possible_causes", [])
        )
        st.markdown(
            f"""
            <div class="tt-card">
              <div style="font-weight:700; font-size:1.03rem; color:#344E41;">
                {pr['emoji']} {pr['name']} — Day {pr['age_days']} · {pr['current_stage']}
              </div>
              <div style="font-size:0.84rem; color:#76543B;">
                Planted: <b>{pr['planted_on']}</b> · Maturity: <b>{pr['maturity_window']}</b> ·
                Location: <b>{pr['location']}</b> ({pr['container']}) · Status: <b>{pr['status']}</b>
              </div>
              <div style="font-size:0.88rem; margin-top:6px;">
                • <b>Watering:</b> {pr['watering_summary']}<br>
                • <b>Soil &amp; nutrients:</b> {pr['nutrient_summary']}<br>
                • <b>Pest/issue watch:</b> {pr['pest_disease_summary']}<br>
                • <b>Follow-up date:</b> {pr['follow_up_date']}
              </div>
              <div style="font-size:0.85rem; margin-top:6px;"><b>Evidence:</b><ul style="margin:2px 0 6px 0; padding-left:18px;">{ev_li}</ul></div>
              <div style="font-size:0.85rem;"><b>Possible causes:</b><ul style="margin:2px 0 0 0; padding-left:18px;">{cause_li}</ul></div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    ch1, ch2 = st.columns(2)
    with ch1:
        fig, ax = plt.subplots(figsize=(4.5, 2.8))
        fig.patch.set_facecolor("#FFFFFF")
        ax.set_facecolor("#FFFFFF")
        vals = [ov["healthy_plants"], max(0, ov["attention_plants"] - ov["problem_plants"]), ov["problem_plants"]]
        if sum(vals) == 0:
            vals = [1, 0, 0]
        ax.bar(["Routine", "Attention", "Issues"], vals, color=["#344E41", "#A3B18A", "#B84A39"])
        ax.set_title("Garden Health Distribution", color="#344E41", fontsize=9.5, fontweight="bold")
        ax.tick_params(labelsize=8)
        st.pyplot(fig)
        plt.close(fig)

    with ch2:
        fig, ax = plt.subplots(figsize=(4.5, 2.8))
        fig.patch.set_facecolor("#FFFFFF")
        ax.set_facecolor("#FFFFFF")
        done_c = ov["completed_tasks"]
        pend_c = max(0, ov["recorded_task_keys"] - done_c)
        if done_c + pend_c == 0:
            ax.text(0.5, 0.5, "No checklist records yet", ha="center", va="center", fontsize=8.5, color="#76543B")
            ax.set_xticks([])
            ax.set_yticks([])
        else:
            ax.pie([done_c, pend_c], labels=[f"Done ({done_c})", f"Other ({pend_c})"], autopct="%1.0f%%", colors=["#344E41", "#D5D0C0"], textprops={"fontsize": 8})
        ax.set_title("Checklist Completion", color="#344E41", fontsize=9.5, fontweight="bold")
        st.pyplot(fig)
        plt.close(fig)

    hist_list = st.session_state.saved_health_reports
    if len(hist_list) >= 2:
        st.markdown("#### Compare Saved Reports")
        cmp_opts = {f"#{h['id']} ({h['created_at']} · {h['scope']})": h for h in hist_list}
        ca, cb = st.columns(2)
        with ca:
            pa = st.selectbox("Report A", list(cmp_opts.keys()), index=min(1, len(cmp_opts) - 1), key="cmp_ra")
        with cb:
            pb = st.selectbox("Report B", list(cmp_opts.keys()), index=0, key="cmp_rb")
        ova = cmp_opts[pa]["payload"].get("overview", {})
        ovb = cmp_opts[pb]["payload"].get("overview", {})
        st.caption(f"Report A: {ova.get('completion_rate_pct', 0)}% done, {ova.get('problem_plants', 0)} issues → Report B: {ovb.get('completion_rate_pct', 0)}% done, {ovb.get('problem_plants', 0)} issues.")

    st.download_button(
        "Download Report JSON",
        data=json.dumps(rep, indent=2, default=str),
        file_name=f"terratwin_health_report_{date.today().isoformat()}.json",
        mime="application/json",
        use_container_width=True,
    )


# ==================== PLANT DOCTOR ====================
def _render_plant_doctor() -> None:
    st.markdown("## Plant Doctor")
    st.caption("Adaptive quiz tailored to your plant and symptoms—most checks take 7–11 questions.")

    if st.session_state.pd_report is None:
        plant_lookup = {p["id"]: p for p in PLANTS_DB}
        questions = build_adaptive_questions(plant_id=st.session_state.pd_plant_id, answers=st.session_state.pd_answers)
        total_q = len(questions)
        step = min(st.session_state.pd_step, total_q - 1)
        q = questions[step]

        st.progress((step + 1) / total_q, text=f"Question {step + 1} of {total_q} ({int(((step + 1) / total_q) * 100)}%)")
        st.markdown(f"<div class='tt-card-sage'><b>{q['text']}</b></div>", unsafe_allow_html=True)

        if q["kind"] == "plant":
            q_cols = st.columns(4)
            for col, qid in zip(q_cols, ["tomato", "rose", "marigold", "spinach"]):
                pl = plant_lookup[qid]
                with col:
                    if st.button(f"{pl['emoji']} {pl['name']}", key=f"pd_quick_{qid}", use_container_width=True, type="primary" if st.session_state.pd_plant_id == qid else "secondary"):
                        st.session_state.pd_plant_id = qid
                        st.rerun()
            all_map = {f"{p['emoji']} {p['name']} ({p['category']})": p["id"] for p in PLANTS_DB}
            cur_pl = plant_lookup[st.session_state.pd_plant_id]
            cur_lbl = f"{cur_pl['emoji']} {cur_pl['name']} ({cur_pl['category']})"
            picked_lbl = st.selectbox("Or choose from all 50 plants", list(all_map.keys()), index=list(all_map.keys()).index(cur_lbl))
            st.session_state.pd_plant_id = all_map[picked_lbl]
        else:
            opt_labels = list(q["options"].keys())
            prev_val = st.session_state.pd_answers.get(q["id"])
            def_idx = next((i for i, lbl in enumerate(opt_labels) if q["options"][lbl] == prev_val), 0)
            chosen = st.radio("Choose an option:", opt_labels, index=def_idx, key=f"pd_opt_{q['id']}")
            st.session_state.pd_answers[q["id"]] = q["options"][chosen]

        b1, b2 = st.columns(2)
        with b1:
            if step > 0 and st.button("Back", use_container_width=True):
                st.session_state.pd_step = step - 1
                st.rerun()
        with b2:
            if step < total_q - 1:
                if st.button("Next", type="primary", use_container_width=True):
                    st.session_state.pd_step = step + 1
                    st.rerun()
            else:
                if st.button("Get Plant Doctor Report", type="primary", use_container_width=True):
                    st.session_state.pd_report = diagnose_plant_doctor(plant_id=st.session_state.pd_plant_id, answers=st.session_state.pd_answers)
                    st.rerun()
    else:
        rep = st.session_state.pd_report
        pl = rep["plant"]
        if st.button("← Start another Plant Doctor check"):
            st.session_state.pd_report = None
            st.session_state.pd_step = 0
            st.session_state.pd_answers = {}
            st.rerun()

        causes_html = "".join(f"<li><b>{c['title']}</b> — <i>{c['likelihood']}</i>: {c['why']}</li>" for c in rep["ranked_causes"])
        checks_html = "".join(f"<li>{c}</li>" for c in rep["checks_first"])
        actions_html = "".join(f"<li>{a}</li>" for a in rep["immediate_actions"])
        plan_html = "".join(f"<li><b>{p['when']}:</b> {p['title']} — {p['detail']}</li>" for p in rep["follow_up_plan"])

        st.markdown(
            f"""
            <div class="tt-card-sage">
              <div style="font-size:1.25rem; font-weight:700; color:#344E41;">{pl['emoji']} {pl['name']} — Plant Doctor Report</div>
              <div style="margin-top:4px; font-size:0.9rem;">{rep['uncertainty_note']}</div>
            </div>
            <div class="tt-card">
              <b>Most likely explanations</b><ul style="margin:6px 0 12px 0; padding-left:18px;">{causes_html}</ul>
              <b>Checks first</b><ul style="margin:6px 0 12px 0; padding-left:18px;">{checks_html}</ul>
              <b>Immediate actions</b><ul style="margin:6px 0 12px 0; padding-left:18px;">{actions_html}</ul>
              <b>Natural treatment &amp; prevention</b><div style="margin-top:4px;">{rep['plant_specific_treatment']}</div>
            </div>
            <div class="tt-card-brown">
              <b>Follow-up care checklist</b><ul style="margin:6px 0 10px 0; padding-left:18px;">{plan_html}</ul>
              <div style="font-size:0.88rem;"><b>Expert boundary:</b> {rep['when_to_ask_expert']}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        if st.button("Add care checklist to Calendar", type="primary", use_container_width=True):
            for item in rep["follow_up_plan"]:
                d_step = date.today() + timedelta(days=item["day_offset"])
                _add_reminder_db(
                    {
                        "date": d_step.isoformat(),
                        "plant_label": f"{pl['emoji']} {pl['name']}",
                        "plant_id": pl["id"],
                        "title": item["title"],
                        "detail": item["detail"],
                        "category": "Plant problem",
                        "event_type": "Other plant problem",
                        "time_slot": "Morning",
                    }
                )
            st.success(f"Added care checklist steps for {pl['name']} to your calendar!")

        st.video(rep["video_url"])
        out_sel = st.radio("Record follow-up outcome:", ["Improved — healthier growth", "Partially improved — still monitoring", "Not improved — needs closer check"], key="pd_outcome_choice")
        if st.button("Save outcome"):
            _save_outcome_db(f"{pl['emoji']} {pl['name']}", out_sel)
            st.success("Outcome saved.")


# ==================== ACCOUNT & SUMMARY (ME) ====================
def _render_account_and_insights_panel() -> None:
    st.markdown("## My Account, Backup & Garden Report")
    u = st.session_state.current_user
    c1, c2 = st.columns([3, 1])
    with c1:
        st.markdown(f"<div class='tt-card-sage'><b>Signed in as:</b> {u['display_name']} (<code>{u['username']}</code>) · <b>Garden spot:</b> {u['garden_spot']}</div>", unsafe_allow_html=True)
    with c2:
        dm_new = st.toggle("Dark mode", value=st.session_state.dark_mode, key="dm_toggle")
        if dm_new != st.session_state.dark_mode:
            st.session_state.dark_mode = dm_new
            st.rerun()

    tab_acc, tab_rep, tab_bak = st.tabs(["🔐 Sign In / My Account", "📊 Analyzed Garden Report", "💾 Backup & Restore"])
    with tab_acc:
        mode = st.radio("Account action", ["My Account profile", "Sign In", "Create Account"], horizontal=True, key="acc_mode_r")
        if mode == "My Account profile":
            new_disp = st.text_input("Display name", value=u["display_name"], key="acc_disp_in")
            new_spot = st.text_input("Garden spot", value=u["garden_spot"], key="acc_spot_in")
            if st.button("Update My Account", type="primary"):
                st.session_state.current_user["display_name"] = new_disp.strip() or u["display_name"]
                st.session_state.current_user["garden_spot"] = new_spot.strip() or u["garden_spot"]
                st.success("Profile updated.")
        elif mode == "Sign In":
            in_user = st.text_input("Username", value="ria_gardener", key="signin_user")
            in_pass = st.text_input("Password", type="password", key="signin_pass")
            if st.button("Log In", type="primary"):
                try:
                    with sqlite3.connect(DB_FILE) as conn:
                        row = conn.execute("SELECT username, display_name, garden_spot, password_hash FROM users WHERE username=?", (in_user.strip(),)).fetchone()
                    if row and row[3] == _hash_pass(in_pass):
                        st.session_state.current_user = {"username": row[0], "display_name": row[1], "garden_spot": row[2]}
                        st.success(f"Welcome back, {row[1]}!")
                        st.rerun()
                    else:
                        st.error("Check username or password.")
                except sqlite3.Error:
                    st.warning("Could not read user table.")
        else:
            su_user = st.text_input("Choose username", key="signup_user")
            su_name = st.text_input("Your name", key="signup_name")
            su_spot = st.text_input("Garden spot", value="Terrace", key="signup_spot")
            su_pass = st.text_input("Create password", type="password", key="signup_pass")
            if st.button("Sign Up", type="primary"):
                if su_user.strip() and su_name.strip() and su_pass:
                    try:
                        with sqlite3.connect(DB_FILE) as conn:
                            conn.execute(
                                "INSERT OR REPLACE INTO users (username, display_name, garden_spot, password_hash, created_at) VALUES (?, ?, ?, ?, ?)",
                                (su_user.strip(), su_name.strip(), su_spot.strip() or "Home Garden", _hash_pass(su_pass), date.today().isoformat()),
                            )
                        st.session_state.current_user = {"username": su_user.strip(), "display_name": su_name.strip(), "garden_spot": su_spot.strip() or "Home Garden"}
                        st.success("Account created and signed in!")
                        st.rerun()
                    except sqlite3.Error:
                        st.warning("Could not create account.")

    with tab_rep:
        plant_map = {p["id"]: p for p in PLANTS_DB}
        tracked = st.session_state.garden_plants
        growing_list = [g for g in tracked if g.get("status", "Growing") == "Growing"]
        ruined_list = [g for g in tracked if g.get("status") == "Ruined / Struggled"]
        harvested_list = [g for g in tracked if g.get("status") == "Harvested / Grown"]
        done_tasks_total = sum(1 for v in st.session_state.task_completions.values() if v)

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Tracked Plants", len(tracked))
        m2.metric("Growing Now", len(growing_list))
        m3.metric("Grown / Harvested", len(harvested_list))
        m4.metric("Ruined / Struggled", len(ruined_list))

        growing_names = ", ".join(f"{plant_map[g['plant_id']]['emoji']} {plant_map[g['plant_id']]['name']}" for g in growing_list if g["plant_id"] in plant_map) or "None"
        ruined_names = ", ".join(f"{plant_map[g['plant_id']]['emoji']} {plant_map[g['plant_id']]['name']}" for g in ruined_list if g["plant_id"] in plant_map) or "None"
        grown_names = ", ".join(f"{plant_map[g['plant_id']]['emoji']} {plant_map[g['plant_id']]['name']}" for g in harvested_list if g["plant_id"] in plant_map) or "None"

        st.markdown(
            f"""
            <div class="tt-card">
              <b>Garden Analysis Summary</b>
              <ul style="margin:8px 0 0 0; padding-left:18px; font-size:0.92rem;">
                <li><b>Currently growing:</b> {growing_names}</li>
                <li><b>Harvested / grown well:</b> {grown_names}</li>
                <li><b>Ruined / struggled:</b> {ruined_names}</li>
                <li><b>Completed checklist items:</b> {done_tasks_total} checked</li>
              </ul>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with tab_bak:
        payload = {
            "app": "TerraTwin",
            "exported_on": date.today().isoformat(),
            "garden_plants": st.session_state.garden_plants,
            "task_completions": st.session_state.task_completions,
            "custom_reminders": st.session_state.custom_reminders,
            "compost_21d_logs": st.session_state.compost_21d_logs,
        }
        st.download_button("Download JSON Backup", data=json.dumps(payload, indent=2, default=str), file_name=f"terratwin_backup_{date.today().isoformat()}.json", mime="application/json", use_container_width=True)
        if st.session_state.custom_reminders:
            st.download_button("Download Calendar CSV", data=pd.DataFrame(st.session_state.custom_reminders).to_csv(index=False), file_name=f"terratwin_calendar_{date.today().isoformat()}.csv", mime="text/csv", use_container_width=True)


# ==================== TOP HEADER ====================
st.markdown(
    """
    <div class="tt-card-sage" style="display:flex; justify-content:space-between; align-items:center;">
      <div>
        <div style="font-family:'Fraunces',serif; font-size:1.55rem; font-weight:700; color:#344E41;">
          TerraTwin
        </div>
        <div style="font-size:0.88rem;">
          Growing a Greener Tomorrow — A little care, every day.
        </div>
      </div>
      <div style="font-size:0.8rem; font-weight:600; color:#76543B;">
        50 Plants · Compost &amp; Care
      </div>
    </div>
    """,
    unsafe_allow_html=True,
)

yt_tab = st.session_state.yt_tab


# ==================== 1. HOME ====================
if yt_tab == "Home":
    h_chips = ["Calendar & Today", "Complete Checklist", "Health Report"]
    hc_cols = st.columns(len(h_chips))
    for col, c_lbl in zip(hc_cols, h_chips):
        with col:
            if st.button(c_lbl, key=f"yt_chip_h_{c_lbl}", use_container_width=True, type="primary" if st.session_state.home_chip == c_lbl else "secondary"):
                st.session_state.home_chip = c_lbl
                st.rerun()

    sel_day = st.session_state.selected_day

    if st.session_state.home_chip == "Calendar & Today":
        f_col1, f_col2, f_col3 = st.columns([1.2, 1.2, 1.4])
        plant_filter_list = ["All plants"] + [f"{p['emoji']} {p['name']}" for p in PLANTS_DB if any(gp["plant_id"] == p["id"] for gp in st.session_state.garden_plants)]
        if st.session_state.cal_plant_filter not in plant_filter_list:
            st.session_state.cal_plant_filter = "All plants"
        with f_col1:
            st.session_state.cal_plant_filter = st.selectbox("Plant", plant_filter_list, index=plant_filter_list.index(st.session_state.cal_plant_filter))
        cat_filter_list = ["All categories"] + EVENT_CATEGORIES
        with f_col2:
            st.session_state.cal_cat_filter = st.selectbox("Category", cat_filter_list, index=cat_filter_list.index(st.session_state.cal_cat_filter))
        with f_col3:
            st.session_state.cal_search = st.text_input("Search", value=st.session_state.cal_search, placeholder="Keyword...")

        _render_calendar_views(sel_day)

        filtered_day_tasks = _all_tasks_on_date(sel_day, st.session_state.cal_plant_filter, st.session_state.cal_cat_filter, st.session_state.cal_search)
        st.markdown(f"#### Scheduled on {sel_day.strftime('%d %b %Y')}")
        if not filtered_day_tasks:
            st.caption("No events or tasks on this date for the active filters.")
        else:
            for ft in filtered_day_tasks:
                dot_hex = ft.get("color") or CATEGORY_COLORS.get(ft["category"], "#344E41")
                mood_str = f" · {ft['mood']}" if ft.get("mood") else ""
                st.markdown(
                    f"""
                    <div class="tt-card">
                      <div style="font-weight:700; color:#344E41;">
                        <span class="tt-dot" style="background:{dot_hex}; margin-right:6px;"></span>{ft['emoji']} {ft['title']}
                      </div>
                      <div style="font-size:0.8rem; color:#76543B;">{ft['category']} · {ft['stage']} · Priority: {ft.get('priority', 'Normal')}{mood_str}</div>
                      <div style="font-size:0.9rem; margin-top:4px;">{ft['detail']}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
                if ft.get("is_custom") and "rem_idx" in ft:
                    r_idx = ft["rem_idx"]
                    act_c1, act_c2 = st.columns(2)
                    with act_c1:
                        if st.button("Edit event", key=f"edit_rem_{r_idx}", use_container_width=True):
                            st.session_state.editing_rem_idx = None if st.session_state.editing_rem_idx == r_idx else r_idx
                            st.rerun()
                    with act_c2:
                        if st.button("Delete", key=f"del_rem_{r_idx}", use_container_width=True):
                            if st.session_state.editing_rem_idx == r_idx:
                                st.session_state.editing_rem_idx = None
                            _delete_reminder_db(r_idx)
                            st.rerun()

                    if st.session_state.editing_rem_idx == r_idx and r_idx < len(st.session_state.custom_reminders):
                        cur_r = st.session_state.custom_reminders[r_idx]
                        ed_title = st.text_input("Title", value=cur_r["title"], key=f"ed_t_{r_idx}")
                        ed_cat = st.selectbox("Category", EVENT_CATEGORIES, index=EVENT_CATEGORIES.index(cur_r.get("category", "Custom note / task")) if cur_r.get("category", "Custom note / task") in EVENT_CATEGORIES else 4, key=f"ed_c_{r_idx}")
                        ed_detail = st.text_area("Notes", value=cur_r.get("detail", ""), height=65, key=f"ed_d_{r_idx}")
                        if st.button("Save changes", type="primary", key=f"save_ed_{r_idx}"):
                            _update_reminder_db(r_idx, {"title": ed_title.strip() or cur_r["title"], "category": ed_cat, "detail": ed_detail.strip()})
                            st.session_state.editing_rem_idx = None
                            st.rerun()

        st.markdown("---")
        _render_daily_checklist(sel_day, show_split_sections=True)

    elif st.session_state.home_chip == "Complete Checklist":
        _render_unified_checklist_system()
    else:
        _render_garden_health_report_section()


# ==================== 2. LIB ====================
elif yt_tab == "Lib":
    l_chips = ["My Plants", "Compost", "Plant Doctor", "Health Report"]
    lc_cols = st.columns(len(l_chips))
    for col, c_lbl in zip(lc_cols, l_chips):
        with col:
            if st.button(c_lbl, key=f"yt_chip_l_{c_lbl}", use_container_width=True, type="primary" if st.session_state.lib_chip == c_lbl else "secondary"):
                st.session_state.lib_chip = c_lbl
                st.rerun()

    sub = st.session_state.lib_chip
    if sub == "My Plants":
        _render_my_plants_and_timelines()
    elif sub == "Compost":
        _render_compost_and_21d_timeline()
    elif sub == "Plant Doctor":
        _render_plant_doctor()
    else:
        _render_garden_health_report_section()


# ==================== 3. ADD ====================
elif yt_tab == "Add":
    st.markdown("## Create Event or Entry")
    a_chips = ["Plant Entry", "Custom Entry"]
    ac_cols = st.columns(len(a_chips))
    for col, c_lbl in zip(ac_cols, a_chips):
        with col:
            if st.button(c_lbl, key=f"yt_chip_a_{c_lbl}", use_container_width=True, type="primary" if st.session_state.add_chip == c_lbl else "secondary"):
                st.session_state.add_chip = c_lbl
                st.rerun()
    _render_google_event_creator(st.session_state.selected_day, entry_mode=st.session_state.add_chip, key_prefix="plus_gcal")


# ==================== 4. ME ====================
elif yt_tab == "Me":
    _render_account_and_insights_panel()


# ==================== BOTTOM NAVIGATION BAR ====================
nav_cols = st.columns(4)
for col, (t_key, t_lbl) in zip(
    nav_cols,
    [
        ("Home", "🏠 Home"),
        ("Lib", "🪴 Lib"),
        ("Add", "➕ Add"),
        ("Me", "👤 Me"),
    ],
):
    with col:
        if st.button(t_lbl, key=f"yt_nav_{t_key}", use_container_width=True, type="primary" if st.session_state.yt_tab == t_key else "secondary"):
            st.session_state.yt_tab = t_key
            st.rerun()
