"""
TerraTwin — Growing a Greener Tomorrow
Includes:
- Chic sage / olive / forest / warm-brown / cream palette with high-contrast dark text
- YouTube-inspired layout: top sub-view chips + docked bottom icon bar (Home, Lib, Add, Me)
- Local SQLite storage for accounts, garden plants, calendar events/reminders, task completions, compost & outcomes
- Home: Active & complete checklists + Google Calendar-style month grid & event creator/editor with categories
- Lib: Top sub-chips for My Plants (growth timelines + calendar reminders), Compost (mix, pie chart, optional temp, 21-day turned box grid), and Plant Doctor (adaptive quiz + report + video)
- Add: Quick Google-style event / reminder composer or add plant
- Me: Sign in / Sign up / My Account, JSON/CSV backup & restore, and analyzed garden report
"""

import calendar
from datetime import date, timedelta
import hashlib
import json
import sqlite3
from typing import Dict, List, Optional
import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

from compost_engine import MATERIALS, analyze_mix, simulate_compost_21d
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

# ==================== BOTANICAL THEME (#A3B18A, #606C38, #344E41, #76543B, #F8F7F0, #292D27) ====================
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,600;9..144,700&family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap');

    :root {
        --sage: #A3B18A;
        --olive: #606C38;
        --forest: #344E41;
        --brown: #76543B;
        --cream: #F8F7F0;
        --card: #FFFFFF;
        --ink: #292D27;
        --line: #D5D0C0;
        --sage-tint: #ECF1E6;
        --brown-tint: #F2EAE1;
    }

    .stApp {
        background-color: var(--cream) !important;
        color: var(--ink) !important;
        font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif !important;
        padding-bottom: 5.8rem !important;
    }

    p, span, label, div, li, caption, .stMarkdown, .stCaption,
    [data-testid="stMetricValue"], [data-testid="stMetricLabel"] {
        color: var(--ink) !important;
    }

    h1, h2, h3, h4 {
        font-family: 'Fraunces', Georgia, serif !important;
        color: var(--forest) !important;
        font-weight: 700 !important;
        letter-spacing: -0.01em;
    }

    .tt-card {
        background-color: var(--card);
        border: 1px solid var(--line);
        border-radius: 16px;
        padding: 15px 18px;
        margin-bottom: 12px;
        box-shadow: 0 2px 8px rgba(41, 45, 39, 0.04);
    }

    .tt-card-sage {
        background-color: var(--sage-tint);
        border: 1px solid var(--sage);
        border-radius: 16px;
        padding: 15px 18px;
        margin-bottom: 12px;
    }

    .tt-card-brown {
        background-color: var(--brown-tint);
        border: 1px solid #C8B29C;
        border-radius: 16px;
        padding: 15px 18px;
        margin-bottom: 12px;
    }

    .tt-day-box {
        background-color: var(--card);
        border: 1px solid var(--line);
        border-radius: 12px;
        padding: 9px 6px;
        margin-bottom: 8px;
        text-align: center;
    }

    .tt-day-box-turn {
        background-color: var(--sage-tint);
        border: 1.5px solid var(--forest);
        border-radius: 12px;
        padding: 9px 6px;
        margin-bottom: 8px;
        text-align: center;
    }

    .tt-dot-row {
        display: flex;
        justify-content: center;
        gap: 3px;
        margin-top: 3px;
    }

    .tt-dot {
        width: 6px;
        height: 6px;
        border-radius: 50%;
        display: inline-block;
    }

    /* Docked bottom navigation bar like YT */
    div[data-testid="stHorizontalBlock"]:has(button[key^="yt_nav_"]) {
        position: fixed !important;
        bottom: 0 !important;
        left: 0 !important;
        right: 0 !important;
        z-index: 999 !important;
        background-color: var(--cream) !important;
        border-top: 1.5px solid var(--sage) !important;
        padding: 8px 10px 10px 10px !important;
        margin: 0 !important;
        box-shadow: 0 -4px 14px rgba(41, 45, 39, 0.08) !important;
    }

    button[key^="yt_nav_"] {
        font-size: 0.78rem !important;
        padding: 6px 4px !important;
        border-radius: 12px !important;
        white-space: nowrap !important;
    }

    /* Top chip pills */
    button[key^="yt_chip_"] {
        border-radius: 999px !important;
        padding: 4px 12px !important;
        font-size: 0.8rem !important;
        white-space: nowrap !important;
    }

    .stButton > button {
        border-radius: 12px !important;
        border: 1px solid var(--brown) !important;
        background-color: var(--card) !important;
        color: var(--ink) !important;
        font-weight: 600 !important;
    }

    .stButton > button:hover {
        background-color: var(--sage-tint) !important;
        border-color: var(--forest) !important;
    }

    .stButton > button[kind="primary"] {
        background-color: var(--forest) !important;
        color: var(--cream) !important;
        border: 1px solid var(--forest) !important;
    }

    input, textarea, select, [data-baseweb="input"] > div, [data-baseweb="select"] > div {
        background-color: #FFFFFF !important;
        color: var(--ink) !important;
        border-color: var(--line) !important;
        border-radius: 10px !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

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

DB_FILE = "terratwin.db"


def _hash_pass(pw: str) -> str:
    return hashlib.sha256(pw.encode("utf-8")).hexdigest()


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
                    status TEXT DEFAULT 'Growing'
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS completed_tasks (
                    task_key TEXT PRIMARY KEY,
                    done INTEGER NOT NULL DEFAULT 1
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
                    time_slot TEXT DEFAULT 'Morning'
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
                    day7_temp REAL DEFAULT 0.0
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


def _reload_reminders_from_db() -> List[Dict]:
    rems: List[Dict] = []
    try:
        with sqlite3.connect(DB_FILE) as conn:
            for db_id, d_str, p_lbl, p_id, title, detail, cat, slot in conn.execute(
                "SELECT id, rem_date, plant_label, plant_id, title, detail, category, time_slot FROM reminders ORDER BY id ASC"
            ).fetchall():
                rems.append(
                    {
                        "id": db_id,
                        "date": d_str,
                        "plant_label": p_lbl,
                        "plant_id": p_id,
                        "title": title,
                        "detail": detail,
                        "category": cat or "Custom note / task",
                        "time_slot": slot or "Morning",
                    }
                )
    except sqlite3.Error:
        rems = list(st.session_state.get("custom_reminders", []))
    return rems


def _save_garden_plants(plants_list: List[Dict]) -> None:
    try:
        with sqlite3.connect(DB_FILE) as conn:
            conn.execute("DELETE FROM garden_plants")
            for item in plants_list:
                conn.execute(
                    "INSERT OR REPLACE INTO garden_plants (plant_id, planted_on, note, status) VALUES (?, ?, ?, ?)",
                    (item["plant_id"], item["planted_on"], item.get("note", ""), item.get("status", "Growing")),
                )
    except sqlite3.Error:
        pass


def _save_task_completion(task_key: str, done: bool) -> None:
    try:
        with sqlite3.connect(DB_FILE) as conn:
            conn.execute(
                "INSERT INTO completed_tasks (task_key, done) VALUES (?, ?) ON CONFLICT(task_key) DO UPDATE SET done=excluded.done",
                (task_key, int(done)),
            )
    except sqlite3.Error:
        pass


def _add_reminder_db(rem: Dict) -> None:
    try:
        with sqlite3.connect(DB_FILE) as conn:
            cur = conn.execute(
                "INSERT INTO reminders (rem_date, plant_label, plant_id, title, detail, category, time_slot) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    rem["date"],
                    rem["plant_label"],
                    rem.get("plant_id", "custom"),
                    rem["title"],
                    rem.get("detail", ""),
                    rem.get("category", "Custom note / task"),
                    rem.get("time_slot", "Morning"),
                ),
            )
            rem_copy = dict(rem)
            rem_copy["id"] = cur.lastrowid
            st.session_state.custom_reminders.append(rem_copy)
            return
    except sqlite3.Error:
        pass
    st.session_state.custom_reminders.append(rem)


def _update_reminder_db(rem_idx: int, updated: Dict) -> None:
    target = st.session_state.custom_reminders[rem_idx]
    merged = {**target, **updated}
    st.session_state.custom_reminders[rem_idx] = merged
    if "id" in merged and merged["id"] is not None:
        try:
            with sqlite3.connect(DB_FILE) as conn:
                conn.execute(
                    """
                    UPDATE reminders
                    SET rem_date=?, plant_label=?, title=?, detail=?, category=?, time_slot=?
                    WHERE id=?
                    """,
                    (
                        merged["date"],
                        merged["plant_label"],
                        merged["title"],
                        merged.get("detail", ""),
                        merged.get("category", "Custom note / task"),
                        merged.get("time_slot", "Morning"),
                        merged["id"],
                    ),
                )
        except sqlite3.Error:
            pass


def _delete_reminder_db(rem_idx: int) -> None:
    target = st.session_state.custom_reminders.pop(rem_idx)
    if "id" in target and target["id"] is not None:
        try:
            with sqlite3.connect(DB_FILE) as conn:
                conn.execute("DELETE FROM reminders WHERE id=?", (target["id"],))
        except sqlite3.Error:
            pass


def _save_compost_db(weights: Dict[str, float], d3: float, d7: float) -> None:
    try:
        with sqlite3.connect(DB_FILE) as conn:
            conn.execute(
                """
                INSERT INTO compost_state (id, weights_json, day3_temp, day7_temp)
                VALUES (1, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    weights_json=excluded.weights_json,
                    day3_temp=excluded.day3_temp,
                    day7_temp=excluded.day7_temp
                """,
                (json.dumps(weights), float(d3), float(d7)),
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


def _load_initial_state() -> None:
    _init_db()

    # Bottom tabs inspired by YT: Home | Lib | Add | Me
    if "yt_tab" not in st.session_state:
        st.session_state.yt_tab = "Home"
    if "home_chip" not in st.session_state:
        st.session_state.home_chip = "Today & Calendar"
    if "lib_chip" not in st.session_state:
        st.session_state.lib_chip = "My Plants"
    if "add_chip" not in st.session_state:
        st.session_state.add_chip = "Calendar Event"
    if "editing_rem_idx" not in st.session_state:
        st.session_state.editing_rem_idx = None
    if "current_user" not in st.session_state:
        st.session_state.current_user = {
            "username": "ria_gardener",
            "display_name": "Ria",
            "garden_spot": "Terrace & Balcony",
        }
    if "selected_day" not in st.session_state:
        st.session_state.selected_day = date.today()
    if "cal_plant_filter" not in st.session_state:
        st.session_state.cal_plant_filter = "All plants"
    if "cal_cat_filter" not in st.session_state:
        st.session_state.cal_cat_filter = "All categories"

    if "garden_plants" not in st.session_state:
        loaded_plants = []
        try:
            with sqlite3.connect(DB_FILE) as conn:
                rows = conn.execute("SELECT plant_id, planted_on, note, status FROM garden_plants").fetchall()
                loaded_plants = [
                    {"plant_id": r[0], "planted_on": r[1], "note": r[2], "status": r[3] or "Growing"}
                    for r in rows
                ]
        except sqlite3.Error:
            loaded_plants = []

        if not loaded_plants:
            loaded_plants = [
                {"plant_id": "tomato", "planted_on": date.today().isoformat(), "note": "Terrace grow", "status": "Growing"},
                {"plant_id": "marigold", "planted_on": date.today().isoformat(), "note": "Sunny spot", "status": "Growing"},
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

    if "custom_reminders" not in st.session_state:
        st.session_state.custom_reminders = _reload_reminders_from_db()

    if "waste_weights" not in st.session_state:
        w_init = {"Kitchen scraps": 2.0, "Dry leaves": 3.0}
        d3_init, d7_init = 0.0, 0.0
        try:
            with sqlite3.connect(DB_FILE) as conn:
                row = conn.execute("SELECT weights_json, day3_temp, day7_temp FROM compost_state WHERE id = 1").fetchone()
                if row:
                    parsed = json.loads(row[0])
                    if isinstance(parsed, dict) and parsed:
                        w_init = {str(k): float(v) for k, v in parsed.items() if float(v) > 0}
                    d3_init = float(row[1] or 0.0)
                    d7_init = float(row[2] or 0.0)
        except (sqlite3.Error, ValueError, TypeError):
            pass
        st.session_state.waste_weights = w_init
        st.session_state.analysed_weights = dict(w_init)
        st.session_state.day3_temp = d3_init
        st.session_state.day7_temp = d7_init

    if "pd_step" not in st.session_state:
        st.session_state.pd_step = 0
    if "pd_plant_id" not in st.session_state:
        st.session_state.pd_plant_id = "tomato"
    if "pd_answers" not in st.session_state:
        st.session_state.pd_answers = {}
    if "pd_report" not in st.session_state:
        st.session_state.pd_report = None

    if "pd_outcomes" not in st.session_state:
        outs: List[Dict] = []
        try:
            with sqlite3.connect(DB_FILE) as conn:
                for d_str, p_lbl, out_txt in conn.execute(
                    "SELECT log_date, plant_label, outcome FROM doctor_outcomes ORDER BY id DESC LIMIT 15"
                ).fetchall():
                    outs.append({"date": d_str, "plant": p_lbl, "status": out_txt})
        except sqlite3.Error:
            pass
        st.session_state.pd_outcomes = outs


_load_initial_state()


# ==================== TASK & GOOGLE-STYLE CALENDAR HELPERS ====================
def _tasks_for_plant_on_date(plant: Dict, planted_on: date, target_day: date) -> List[Dict]:
    age_days = (target_day - planted_on).days + 1
    if age_days < 1:
        return []

    stage = get_current_stage_for_plant(plant, age_days)
    pid = plant["id"]
    pname = plant["name"]
    d_str = target_day.isoformat()

    tasks = [
        {
            "key": f"{d_str}|{pid}|moisture",
            "plant_id": pid,
            "plant_name": pname,
            "emoji": plant["emoji"],
            "day_num": age_days,
            "category": "Plant care",
            "stage": stage["label"],
            "title": f"{pname} — Check if topsoil needs water (avoid automatic daily watering)",
            "detail": (
                f"Feel 2–3 cm into the soil first. {plant['while_growing']['watering']} "
                "Dryness can come from strong afternoon sun, wind, a small pot, water retention, or root issues."
            ),
        },
        {
            "key": f"{d_str}|{pid}|inspect",
            "plant_id": pid,
            "plant_name": pname,
            "emoji": plant["emoji"],
            "day_num": age_days,
            "category": "Plant care",
            "stage": stage["label"],
            "title": f"{pname} — Inspect leaves, stems & sun/wind conditions",
            "detail": (
                f"Sunlight need: {plant['sunlight']}. Watch for spots, pests, or heat stress. "
                f"Common watch-out: {plant['while_growing']['problems']}"
            ),
        },
        {
            "key": f"{d_str}|{pid}|stage",
            "plant_id": pid,
            "plant_name": pname,
            "emoji": plant["emoji"],
            "day_num": age_days,
            "category": "Plant care",
            "stage": stage["label"],
            "title": f"{pname} — {stage['label']}: {stage['short_goal']}",
            "detail": f"Stage care: {stage['focus']} Feeding note: {stage['feeding']}",
        },
    ]

    if age_days % 7 == 0:
        tasks.append(
            {
                "key": f"{d_str}|{pid}|weekly",
                "plant_id": pid,
                "plant_name": pname,
                "emoji": plant["emoji"],
                "day_num": age_days,
                "category": "Plant care",
                "stage": stage["label"],
                "title": f"{pname} — Weekly growth & support check",
                "detail": f"Check support/staking and tidy spent or damaged parts ({plant['after_growth']['care_storage']}).",
            }
        )

    return tasks


def _all_tasks_on_date(
    target_day: date,
    plant_filter: str = "All plants",
    cat_filter: str = "All categories",
) -> List[Dict]:
    plant_map = {p["id"]: p for p in PLANTS_DB}
    items: List[Dict] = []

    for entry in st.session_state.garden_plants:
        pl = plant_map.get(entry["plant_id"])
        if not pl:
            continue
        label_str = f"{pl['emoji']} {pl['name']}"
        if plant_filter != "All plants" and label_str != plant_filter:
            continue
        for t in _tasks_for_plant_on_date(pl, date.fromisoformat(entry["planted_on"]), target_day):
            if cat_filter != "All categories" and t["category"] != cat_filter:
                continue
            items.append(t)

    for idx, rem in enumerate(st.session_state.custom_reminders):
        if rem["date"] == target_day.isoformat():
            if plant_filter != "All plants" and rem["plant_label"] != plant_filter:
                continue
            rem_cat = rem.get("category", "Custom note / task")
            if cat_filter != "All categories" and rem_cat != cat_filter:
                continue
            slot = rem.get("time_slot", "Morning")
            items.append(
                {
                    "key": f"{target_day.isoformat()}|rem|{idx}",
                    "rem_idx": idx,
                    "is_custom": True,
                    "plant_id": rem.get("plant_id", "custom"),
                    "plant_name": rem["plant_label"],
                    "emoji": "📌",
                    "day_num": 0,
                    "category": rem_cat,
                    "stage": f"{rem_cat} · {slot}",
                    "title": f"{rem['plant_label']} — {rem['title']}",
                    "raw_title": rem["title"],
                    "detail": rem.get("detail", ""),
                }
            )

    return items


def _add_full_growth_cycle_to_calendar(plant: Dict, planted_on: date, note: str = "") -> int:
    stages = get_plant_growth_stages(plant)
    added = 0
    plant_lbl = f"{plant['emoji']} {plant['name']}"

    day_cursor = 1
    for stg in stages:
        target_d = planted_on + timedelta(days=day_cursor - 1)
        _add_reminder_db(
            {
                "date": target_d.isoformat(),
                "plant_label": plant_lbl,
                "plant_id": plant["id"],
                "title": f"Start {stg['label']} ({stg['short_goal']})",
                "detail": f"{stg['focus']} Feeding: {stg['feeding']}{' · Note: ' + note if note else ''}",
                "category": "Plant care",
                "time_slot": "Morning",
            }
        )
        added += 1
        next_max = min(stg["max_day"], 120)
        day_cursor = max(day_cursor + 7, next_max + 1)

    for wk in range(1, 9):
        wk_day = wk * 7
        target_wk = planted_on + timedelta(days=wk_day)
        cur_stg = get_current_stage_for_plant(plant, wk_day + 1)
        _add_reminder_db(
            {
                "date": target_wk.isoformat(),
                "plant_label": plant_lbl,
                "plant_id": plant["id"],
                "title": f"Week {wk} check ({cur_stg['short_goal']})",
                "detail": f"Check topsoil moisture 2–3 cm deep, sun/wind exposure, and pests. {plant['while_growing']['watering']}",
                "category": "Plant care",
                "time_slot": "Morning",
            }
        )
        added += 1

    return added


def _render_google_style_calendar(focus_day: date) -> None:
    """Google Calendar-inspired month grid with category dots, day pills, and today jump."""
    year, month = focus_day.year, focus_day.month
    nav_l, nav_mid, nav_today, nav_r = st.columns([1.0, 2.3, 1.0, 1.0])
    with nav_l:
        if st.button("◀", key="gcal_prev_m", use_container_width=True):
            first_this = date(year, month, 1)
            st.session_state.selected_day = first_this - timedelta(days=1)
            st.session_state.editing_rem_idx = None
            st.rerun()
    with nav_mid:
        st.markdown(
            f"<div style='text-align:center; font-family:\"Fraunces\",serif; font-size:1.2rem; font-weight:700; color:#344E41; padding-top:4px;'>{calendar.month_name[month]} {year}</div>",
            unsafe_allow_html=True,
        )
    with nav_today:
        if st.button("Today", key="gcal_jump_today", use_container_width=True):
            st.session_state.selected_day = date.today()
            st.session_state.editing_rem_idx = None
            st.rerun()
    with nav_r:
        if st.button("▶", key="gcal_next_m", use_container_width=True):
            last_day_num = calendar.monthrange(year, month)[1]
            st.session_state.selected_day = date(year, month, last_day_num) + timedelta(days=1)
            st.session_state.editing_rem_idx = None
            st.rerun()

    cols_h = st.columns(7)
    for col, day_h in zip(cols_h, ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]):
        with col:
            st.markdown(
                f"<div style='text-align:center; font-size:0.78rem; font-weight:700; color:#76543B; padding:2px 0 6px 0;'>{day_h}</div>",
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
                    ev_list = _all_tasks_on_date(d_obj, st.session_state.cal_plant_filter, st.session_state.cal_cat_filter)
                    is_sel = d_obj == st.session_state.selected_day
                    cats_present = list(dict.fromkeys(x.get("category", "Custom note / task") for x in ev_list[:4]))
                    dots_html = "".join(
                        f"<span class='tt-dot' style='background:{CATEGORY_COLORS.get(c, '#344E41')};'></span>"
                        for c in cats_present
                    )
                    btn_lbl = f"{d_num}" if not ev_list else f"{d_num} ({len(ev_list)})"
                    if st.button(
                        btn_lbl,
                        key=f"gcal_cell_{d_obj.isoformat()}",
                        use_container_width=True,
                        type="primary" if is_sel else "secondary",
                    ):
                        st.session_state.selected_day = d_obj
                        st.session_state.editing_rem_idx = None
                        st.rerun()
                    if dots_html:
                        st.markdown(f"<div class='tt-dot-row'>{dots_html}</div>", unsafe_allow_html=True)

    legend_html = " · ".join(
        f"<span><span class='tt-dot' style='background:{hex_c}; margin-right:4px;'></span>{cat_n}</span>"
        for cat_n, hex_c in CATEGORY_COLORS.items()
    )
    st.markdown(f"<div style='font-size:0.75rem; color:#76543B; margin-top:6px;'>{legend_html}</div>", unsafe_allow_html=True)


def _render_event_composer(default_day: date, key_prefix: str = "gcal") -> None:
    """Google Calendar-style event / log / custom task form with categories."""
    st.markdown("<div class='tt-card-brown'><b>New Calendar Event or Log</b></div>", unsafe_allow_html=True)
    ev_title = st.text_input(
        "Event or task title",
        placeholder="e.g., Didn't water terrace pots / Aphids on rose / Turn compost",
        key=f"{key_prefix}_title",
    )
    c1, c2 = st.columns(2)
    with c1:
        ev_cat = st.selectbox("Category", EVENT_CATEGORIES, key=f"{key_prefix}_cat")
        ev_date = st.date_input("Date", value=default_day, key=f"{key_prefix}_date")
    with c2:
        ev_plant = st.selectbox(
            "Related plant",
            ["General Garden"] + [f"{p['emoji']} {p['name']}" for p in PLANTS_DB],
            key=f"{key_prefix}_plant",
        )
        ev_slot = st.selectbox("Time", ["Morning", "Afternoon", "Evening", "All day"], key=f"{key_prefix}_slot")
    ev_detail = st.text_area(
        "Notes / details",
        placeholder="Write a custom note, what happened, or next steps...",
        height=75,
        key=f"{key_prefix}_detail",
    )
    if st.button("Save to Calendar", type="primary", use_container_width=True, key=f"{key_prefix}_save"):
        if ev_title.strip():
            _add_reminder_db(
                {
                    "date": ev_date.isoformat(),
                    "plant_label": ev_plant,
                    "plant_id": "custom",
                    "title": ev_title.strip(),
                    "detail": ev_detail.strip() or f"{ev_cat} entry.",
                    "category": ev_cat,
                    "time_slot": ev_slot,
                }
            )
            st.session_state.selected_day = ev_date
            st.success(f"Saved '{ev_title.strip()}' under {ev_cat}.")
            st.rerun()
        else:
            st.warning("Please enter an event or task title.")


def _render_add_plant_form(default_day: date, key_prefix: str = "add_plant") -> None:
    plant_lookup = {p["id"]: p for p in PLANTS_DB}
    labels_all = [f"{p['emoji']} {p['name']} ({p['category']} · {p['days_to_ready']})" for p in PLANTS_DB]
    label_to_id = {f"{p['emoji']} {p['name']} ({p['category']} · {p['days_to_ready']})": p["id"] for p in PLANTS_DB}

    st.markdown("<div class='tt-card-sage'><b>Add a Plant to Your Garden</b></div>", unsafe_allow_html=True)
    new_plant_lbl = st.selectbox("Choose from 50 plants", labels_all, key=f"{key_prefix}_sel")
    new_plant_dt = st.date_input("Start / planting date", value=default_day, key=f"{key_prefix}_dt")
    new_plant_note = st.text_input("Note", placeholder="e.g., Terrace grow bag", key=f"{key_prefix}_note")
    auto_rem = st.checkbox("Add reminders all the way through growth to calendar", value=True, key=f"{key_prefix}_rem")
    if st.button("Add Plant", type="primary", use_container_width=True, key=f"{key_prefix}_btn"):
        pid_sel = label_to_id[new_plant_lbl]
        st.session_state.garden_plants.append(
            {
                "plant_id": pid_sel,
                "planted_on": new_plant_dt.isoformat(),
                "note": new_plant_note.strip() or "Terrace grow",
                "status": "Growing",
            }
        )
        _save_garden_plants(st.session_state.garden_plants)
        if auto_rem:
            added_n = _add_full_growth_cycle_to_calendar(plant_lookup[pid_sel], new_plant_dt, new_plant_note.strip())
            st.success(f"Added plant and {added_n} growth reminders to your calendar!")
        else:
            st.success("Plant added.")
        st.rerun()


def _build_backup_payload() -> Dict:
    return {
        "app": "TerraTwin",
        "exported_on": date.today().isoformat(),
        "account": st.session_state.current_user,
        "garden_plants": st.session_state.garden_plants,
        "task_completions": st.session_state.task_completions,
        "custom_reminders": st.session_state.custom_reminders,
        "compost": {
            "weights": st.session_state.analysed_weights,
            "day3_temp": st.session_state.day3_temp,
            "day7_temp": st.session_state.day7_temp,
        },
        "doctor_outcomes": st.session_state.pd_outcomes,
    }


def _render_account_and_insights_panel() -> None:
    st.markdown("## My Account, Backup & Garden Report")

    u = st.session_state.current_user
    st.markdown(
        f"""
        <div class="tt-card-sage">
          <b>Signed in as:</b> {u['display_name']} (<code>{u['username']}</code>) ·
          <b>Garden spot:</b> {u['garden_spot']}
        </div>
        """,
        unsafe_allow_html=True,
    )

    tab_acc, tab_rep, tab_bak = st.tabs(["🔐 Sign In / My Account", "📊 Analyzed Garden Report", "💾 Backup & Restore"])

    with tab_acc:
        mode = st.radio("Account action", ["My Account profile", "Sign In", "Create Account"], horizontal=True, key="acc_mode_r")
        if mode == "My Account profile":
            new_disp = st.text_input("Display name", value=u["display_name"], key="acc_disp_in")
            new_spot = st.text_input("Garden spot", value=u["garden_spot"], key="acc_spot_in")
            if st.button("Update My Account", type="primary"):
                st.session_state.current_user["display_name"] = new_disp.strip() or u["display_name"]
                st.session_state.current_user["garden_spot"] = new_spot.strip() or u["garden_spot"]
                try:
                    with sqlite3.connect(DB_FILE) as conn:
                        conn.execute(
                            "UPDATE users SET display_name=?, garden_spot=? WHERE username=?",
                            (st.session_state.current_user["display_name"], st.session_state.current_user["garden_spot"], u["username"]),
                        )
                except sqlite3.Error:
                    pass
                st.success("Profile updated.")
        elif mode == "Sign In":
            in_user = st.text_input("Username", value="ria_gardener", key="signin_user")
            in_pass = st.text_input("Password", type="password", key="signin_pass")
            if st.button("Log In", type="primary"):
                try:
                    with sqlite3.connect(DB_FILE) as conn:
                        row = conn.execute(
                            "SELECT username, display_name, garden_spot, password_hash FROM users WHERE username=?",
                            (in_user.strip(),),
                        ).fetchone()
                    if row and row[3] == _hash_pass(in_pass):
                        st.session_state.current_user = {"username": row[0], "display_name": row[1], "garden_spot": row[2]}
                        st.success(f"Welcome back, {row[1]}!")
                        st.rerun()
                    else:
                        st.error("Check username or password (default demo: ria_gardener / terratwin123).")
                except sqlite3.Error:
                    st.warning("Could not read user table.")
        else:
            su_user = st.text_input("Choose username", key="signup_user")
            su_name = st.text_input("Your name", key="signup_name")
            su_spot = st.text_input("Garden spot (e.g., Terrace, Balcony)", value="Terrace", key="signup_spot")
            su_pass = st.text_input("Create password", type="password", key="signup_pass")
            if st.button("Sign Up", type="primary"):
                if su_user.strip() and su_name.strip() and su_pass:
                    try:
                        with sqlite3.connect(DB_FILE) as conn:
                            conn.execute(
                                "INSERT OR REPLACE INTO users (username, display_name, garden_spot, password_hash, created_at) VALUES (?, ?, ?, ?, ?)",
                                (su_user.strip(), su_name.strip(), su_spot.strip() or "Home Garden", _hash_pass(su_pass), date.today().isoformat()),
                            )
                        st.session_state.current_user = {
                            "username": su_user.strip(),
                            "display_name": su_name.strip(),
                            "garden_spot": su_spot.strip() or "Home Garden",
                        }
                        st.success("Account created and signed in!")
                        st.rerun()
                    except sqlite3.Error:
                        st.warning("Could not create account.")
                else:
                    st.warning("Please fill username, name, and password.")

    with tab_rep:
        plant_map = {p["id"]: p for p in PLANTS_DB}
        tracked = st.session_state.garden_plants
        growing_list = [g for g in tracked if g.get("status", "Growing") == "Growing"]
        ruined_list = [g for g in tracked if g.get("status") == "Ruined / Struggled"]
        harvested_list = [g for g in tracked if g.get("status") == "Harvested / Grown"]

        done_tasks_total = sum(1 for v in st.session_state.task_completions.values() if v)
        total_recorded_tasks = len(st.session_state.task_completions)
        missed_water_events = sum(1 for r in st.session_state.custom_reminders if r.get("category") == "Didn't water plants")
        problem_events = sum(1 for r in st.session_state.custom_reminders if r.get("category") == "Plant problem")

        data_points = len(tracked) + total_recorded_tasks + len(st.session_state.custom_reminders) + len(st.session_state.pd_outcomes)
        maturity_msg = (
            "Rich dataset logged — your home-gardening analysis reflects ongoing patterns across plants, tasks, and reminders."
            if data_points >= 10
            else "Early snapshot — log more daily checkmarks, plants, compost entries, or calendar notes to deepen trend accuracy."
        )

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
              <div style="font-size:0.88rem; color:#76543B; margin-top:2px;">{maturity_msg}</div>
              <ul style="margin:8px 0 0 0; padding-left:18px; font-size:0.92rem;">
                <li><b>Currently growing:</b> {growing_names}</li>
                <li><b>Harvested / grown well:</b> {grown_names}</li>
                <li><b>Ruined / struggled:</b> {ruined_names}</li>
                <li><b>Completed checklist items:</b> {done_tasks_total} checked</li>
                <li><b>Calendar logs:</b> {problem_events} plant-problem notes · {missed_water_events} "didn't water plants" logs</li>
              </ul>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with tab_bak:
        payload = _build_backup_payload()
        st.download_button(
            "Download JSON Backup",
            data=json.dumps(payload, indent=2),
            file_name=f"terratwin_backup_{date.today().isoformat()}.json",
            mime="application/json",
            use_container_width=True,
        )

        if st.session_state.custom_reminders or st.session_state.garden_plants:
            rem_df = pd.DataFrame(st.session_state.custom_reminders or [{"date": "", "category": "", "plant_label": "", "title": ""}])
            st.download_button(
                "Download Calendar Events CSV",
                data=rem_df.to_csv(index=False),
                file_name=f"terratwin_calendar_{date.today().isoformat()}.csv",
                mime="text/csv",
                use_container_width=True,
            )

        up_bak = st.file_uploader("Restore from JSON backup", type=["json"], key="restore_json_up")
        if up_bak is not None and st.button("Restore Backup Data", type="primary"):
            try:
                data = json.loads(up_bak.getvalue().decode("utf-8"))
                if isinstance(data.get("garden_plants"), list):
                    st.session_state.garden_plants = data["garden_plants"]
                    _save_garden_plants(st.session_state.garden_plants)
                if isinstance(data.get("task_completions"), dict):
                    st.session_state.task_completions = {str(k): bool(v) for k, v in data["task_completions"].items()}
                    for k, v in st.session_state.task_completions.items():
                        _save_task_completion(k, v)
                if isinstance(data.get("custom_reminders"), list):
                    st.session_state.custom_reminders = data["custom_reminders"]
                if isinstance(data.get("compost"), dict):
                    st.session_state.analysed_weights = data["compost"].get("weights", st.session_state.analysed_weights)
                    st.session_state.waste_weights = dict(st.session_state.analysed_weights)
                    st.session_state.day3_temp = float(data["compost"].get("day3_temp", 0.0))
                    st.session_state.day7_temp = float(data["compost"].get("day7_temp", 0.0))
                    _save_compost_db(st.session_state.analysed_weights, st.session_state.day3_temp, st.session_state.day7_temp)
                st.success("Backup restored!")
                st.rerun()
            except Exception as exc:
                st.error(f"Could not restore backup: {exc}")


# ==================== TOP HEADER ====================
st.markdown(
    """
    <div class="tt-card-sage" style="display:flex; justify-content:space-between; align-items:center;">
      <div>
        <div style="font-family:'Fraunces',serif; font-size:1.55rem; font-weight:700; color:#344E41;">
          TerraTwin
        </div>
        <div style="font-size:0.88rem; color:#292D27;">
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


# ==================== 1. HOME (YT-STYLE CHIPS: TODAY & CALENDAR / COMPLETE CHECKLIST) ====================
if yt_tab == "Home":
    h_chips = ["Today & Calendar", "Complete Checklist"]
    hc_cols = st.columns(len(h_chips))
    for col, c_lbl in zip(hc_cols, h_chips):
        with col:
            if st.button(
                c_lbl,
                key=f"yt_chip_h_{c_lbl}",
                use_container_width=True,
                type="primary" if st.session_state.home_chip == c_lbl else "secondary",
            ):
                st.session_state.home_chip = c_lbl
                st.rerun()

    sel_day = st.session_state.selected_day
    day_tasks = _all_tasks_on_date(sel_day)
    done_count = sum(1 for t in day_tasks if st.session_state.task_completions.get(t["key"], False))
    total_count = len(day_tasks)
    progress_pct = int((done_count / total_count) * 100) if total_count else 0

    if st.session_state.home_chip == "Today & Calendar":
        st.markdown(f"### Today's Checklist · {sel_day.strftime('%d %b %Y')}")
        st.progress(progress_pct / 100.0, text=f"{done_count} of {total_count} completed ({progress_pct}%)")

        if not day_tasks:
            st.markdown(
                '<div class="tt-card">No tasks scheduled for this date yet. Add plants in <b>Lib → My Plants</b> or tap <b>➕ Add</b> below.</div>',
                unsafe_allow_html=True,
            )
        else:
            for t in day_tasks:
                was_done = bool(st.session_state.task_completions.get(t["key"], False))
                st.markdown(
                    f"""
                    <div class="tt-card">
                      <div style="font-weight:700; color:#344E41;">{t['emoji']} {t['title']}</div>
                      <div style="font-size:0.8rem; color:#76543B; margin-top:2px;">{t['stage']} · {t['category']}</div>
                      <div style="margin-top:6px; font-size:0.92rem;">{t['detail']}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
                new_done = st.checkbox("Completed", value=was_done, key=f"chk_{t['key']}")
                if new_done != was_done:
                    st.session_state.task_completions[t["key"]] = new_done
                    _save_task_completion(t["key"], new_done)

        if total_count > 0 and st.button("Reset checklist for this day"):
            for t in day_tasks:
                st.session_state.task_completions[t["key"]] = False
                _save_task_completion(t["key"], False)
            st.rerun()

        st.markdown("---")
        st.markdown("### Calendar")
        f_col1, f_col2 = st.columns(2)
        plant_filter_list = ["All plants"] + [
            f"{p['emoji']} {p['name']}"
            for p in PLANTS_DB
            if any(gp["plant_id"] == p["id"] for gp in st.session_state.garden_plants)
        ]
        if st.session_state.cal_plant_filter not in plant_filter_list:
            st.session_state.cal_plant_filter = "All plants"
        with f_col1:
            st.session_state.cal_plant_filter = st.selectbox(
                "Plant",
                plant_filter_list,
                index=plant_filter_list.index(st.session_state.cal_plant_filter),
            )
        cat_filter_list = ["All categories"] + EVENT_CATEGORIES
        with f_col2:
            st.session_state.cal_cat_filter = st.selectbox(
                "Category",
                cat_filter_list,
                index=cat_filter_list.index(st.session_state.cal_cat_filter),
            )

        _render_google_style_calendar(sel_day)

        filtered_day_tasks = _all_tasks_on_date(sel_day, st.session_state.cal_plant_filter, st.session_state.cal_cat_filter)
        st.markdown(f"#### Schedule · {sel_day.strftime('%d %b %Y')}")
        if not filtered_day_tasks:
            st.caption("No events or tasks on this date.")
        else:
            for ft in filtered_day_tasks:
                dot_hex = CATEGORY_COLORS.get(ft["category"], "#344E41")
                st.markdown(
                    f"""
                    <div class="tt-card">
                      <div style="font-weight:700; color:#344E41;">
                        <span class="tt-dot" style="background:{dot_hex}; margin-right:6px;"></span>{ft['emoji']} {ft['title']}
                      </div>
                      <div style="font-size:0.8rem; color:#76543B;">{ft['category']} · {ft['stage']}</div>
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
                        ed_cat = st.selectbox(
                            "Category",
                            EVENT_CATEGORIES,
                            index=EVENT_CATEGORIES.index(cur_r.get("category", "Custom note / task"))
                            if cur_r.get("category", "Custom note / task") in EVENT_CATEGORIES
                            else 4,
                            key=f"ed_c_{r_idx}",
                        )
                        ed_detail = st.text_area("Notes", value=cur_r.get("detail", ""), height=65, key=f"ed_d_{r_idx}")
                        if st.button("Save changes", type="primary", key=f"save_ed_{r_idx}"):
                            _update_reminder_db(
                                r_idx,
                                {
                                    "title": ed_title.strip() or cur_r["title"],
                                    "category": ed_cat,
                                    "detail": ed_detail.strip(),
                                },
                            )
                            st.session_state.editing_rem_idx = None
                            st.rerun()

        _render_event_composer(sel_day, key_prefix="home_gcal")

    else:
        st.markdown("### Complete Checklist")
        st.caption(f"All items for {sel_day.strftime('%d %b %Y')} plus your completed task log.")
        if not day_tasks:
            st.caption("No tasks scheduled on this selected date.")
        for t in day_tasks:
            was_done = bool(st.session_state.task_completions.get(t["key"], False))
            tag = "✅ Done" if was_done else "⬜ Pending"
            new_done = st.checkbox(f"[{tag}] {t['emoji']} {t['title']}", value=was_done, key=f"cchk_{t['key']}")
            if new_done != was_done:
                st.session_state.task_completions[t["key"]] = new_done
                _save_task_completion(t["key"], new_done)
                st.rerun()

        completed_keys = [k for k, v in st.session_state.task_completions.items() if v]
        st.markdown(f"#### Completed History ({len(completed_keys)} checked)")
        for ck in reversed(completed_keys[-20:]):
            st.caption(f"✓ {ck}")


# ==================== 2. LIB (YT-STYLE CHIPS: MY PLANTS / COMPOST / PLANT DOCTOR) ====================
elif yt_tab == "Lib":
    l_chips = ["My Plants", "Compost", "Plant Doctor"]
    lc_cols = st.columns(len(l_chips))
    for col, c_lbl in zip(lc_cols, l_chips):
        with col:
            if st.button(
                c_lbl,
                key=f"yt_chip_l_{c_lbl}",
                use_container_width=True,
                type="primary" if st.session_state.lib_chip == c_lbl else "secondary",
            ):
                st.session_state.lib_chip = c_lbl
                st.rerun()

    sub = st.session_state.lib_chip

    if sub == "My Plants":
        st.markdown("## My Plants")
        st.caption("Your plants, growth timelines, and full-cycle calendar reminders.")

        plant_lookup = {p["id"]: p for p in PLANTS_DB}
        _render_add_plant_form(date.today(), key_prefix="lib_mp")

        st.markdown("### Your plants & growth timelines")
        for idx, gp in enumerate(list(st.session_state.garden_plants)):
            pl = plant_lookup.get(gp["plant_id"])
            if not pl:
                continue
            p_dt = date.fromisoformat(gp["planted_on"])
            age_d = max(1, (date.today() - p_dt).days + 1)
            cur_stg = get_current_stage_for_plant(pl, age_d)
            all_stgs = get_plant_growth_stages(pl)
            stgs_html = "".join(f"<li><b>{s['label']}:</b> {s['focus']} — <i>{s['feeding']}</i></li>" for s in all_stgs)

            st.markdown(
                f"""
                <div class="tt-card">
                  <div style="font-weight:700; font-size:1.05rem; color:#344E41;">
                    {pl['emoji']} {pl['name']} · Day {age_d} · Maturity: {pl['days_to_ready']}
                  </div>
                  <div style="font-size:0.86rem; color:#76543B; margin-top:2px;">
                    Current stage: <b>{cur_stg['label']}</b> · Note: {gp.get('note', '')} · Status: <b>{gp.get('status', 'Growing')}</b>
                  </div>
                  <ul style="margin:8px 0 0 0; padding-left:18px; font-size:0.9rem;">{stgs_html}</ul>
                </div>
                """,
                unsafe_allow_html=True,
            )

            b1, b2, b3 = st.columns([2, 1.5, 1])
            with b1:
                if st.button("Add growth reminders", key=f"add_rem_btn_{idx}", type="primary", use_container_width=True):
                    cnt_r = _add_full_growth_cycle_to_calendar(pl, p_dt, gp.get("note", ""))
                    st.success(f"Added {cnt_r} reminders for {pl['name']} to your calendar!")
            with b2:
                st_opts = ["Growing", "Harvested / Grown", "Ruined / Struggled"]
                cur_st = gp.get("status", "Growing")
                picked_st = st.selectbox(
                    "Status",
                    st_opts,
                    index=st_opts.index(cur_st) if cur_st in st_opts else 0,
                    key=f"mp_status_{idx}",
                    label_visibility="collapsed",
                )
                if picked_st != cur_st:
                    st.session_state.garden_plants[idx]["status"] = picked_st
                    _save_garden_plants(st.session_state.garden_plants)
                    st.rerun()
            with b3:
                if st.button("Remove", key=f"mp_rm_{idx}", use_container_width=True):
                    st.session_state.garden_plants.pop(idx)
                    _save_garden_plants(st.session_state.garden_plants)
                    st.rerun()

    elif sub == "Compost":
        st.markdown("## Compost")
        st.markdown("### Your compost mix")
        st.caption("Enter the materials you currently have (kg). You do not need to fill every field.")

        mat_keys = list(MATERIAL_LABELS.keys())
        cols = st.columns(2)
        for idx, m_key in enumerate(mat_keys):
            disp_lbl = MATERIAL_LABELS[m_key]
            cur_val = float(st.session_state.waste_weights.get(m_key, 0.0))
            with cols[idx % 2]:
                val = st.number_input(
                    f"{disp_lbl} (kg)",
                    min_value=0.0,
                    max_value=500.0,
                    value=cur_val,
                    step=0.5,
                    key=f"w_in_{m_key}",
                )
                if val > 0:
                    st.session_state.waste_weights[m_key] = val
                elif m_key in st.session_state.waste_weights:
                    del st.session_state.waste_weights[m_key]

        if st.button("Analyse my materials", type="primary", use_container_width=True):
            st.session_state.analysed_weights = dict(st.session_state.waste_weights)
            _save_compost_db(st.session_state.analysed_weights, st.session_state.day3_temp, st.session_state.day7_temp)

        mix = analyze_mix(st.session_state.analysed_weights)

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
        _save_compost_db(st.session_state.analysed_weights, st.session_state.day3_temp, st.session_state.day7_temp)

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

        st.markdown("### 21-day timeline (Turned pile)")
        st.caption("Each box shows the day, estimated centre temperature, lowest air %, and suggested turning days.")
        for row_start in range(0, 21, 7):
            box_cols = st.columns(7)
            for offset in range(7):
                idx_d = row_start + offset
                day_val = int(sim_turned.days[idx_d])
                temp_val = sim_turned.core_temp_c[idx_d]
                o2_val = sim_turned.min_oxygen_pct[idx_d]
                is_turn = day_val in sim_turned.turning_days
                box_cls = "tt-day-box-turn" if is_turn else "tt-day-box"
                turn_tag = "<div style='font-size:0.7rem; font-weight:700; color:#344E41; margin-top:2px;'>🔄 Turn</div>" if is_turn else ""
                with box_cols[offset]:
                    st.markdown(
                        f"""
                        <div class="{box_cls}">
                          <div style="font-size:0.74rem; font-weight:700; color:#76543B;">Day {day_val}</div>
                          <div style="font-size:0.92rem; font-weight:700; color:#292D27;">{temp_val:.0f}°C</div>
                          <div style="font-size:0.7rem; color:#292D27;">{o2_val:.0f}% air</div>
                          {turn_tag}
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

    else:
        st.markdown("## Plant Doctor")
        st.caption("Adaptive quiz tailored to your plant and symptoms—most checks take 7–11 questions.")

        if st.session_state.pd_report is None:
            plant_lookup = {p["id"]: p for p in PLANTS_DB}
            questions = build_adaptive_questions(
                plant_id=st.session_state.pd_plant_id,
                answers=st.session_state.pd_answers,
            )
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
                        if st.button(
                            f"{pl['emoji']} {pl['name']}",
                            key=f"pd_quick_{qid}",
                            use_container_width=True,
                            type="primary" if st.session_state.pd_plant_id == qid else "secondary",
                        ):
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
                def_idx = 0
                for i, lbl in enumerate(opt_labels):
                    if q["options"][lbl] == prev_val:
                        def_idx = i
                        break
                chosen = st.radio("Choose an option:", opt_labels, index=def_idx, key=f"pd_opt_{q['id']}")
                st.session_state.pd_answers[q["id"]] = q["options"][chosen]

            with st.expander("📷 Optional photo clue (visual reference only)", expanded=False):
                photo_clue = st.file_uploader("Upload a leaf or plant photo", type=["jpg", "jpeg", "png"])
                if photo_clue is not None:
                    st.image(photo_clue, caption="Visual clue attached—not a confirmed diagnosis.", width=240)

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
                        st.session_state.pd_report = diagnose_plant_doctor(
                            plant_id=st.session_state.pd_plant_id,
                            answers=st.session_state.pd_answers,
                        )
                        st.rerun()
        else:
            rep = st.session_state.pd_report
            pl = rep["plant"]

            if st.button("← Start another Plant Doctor check"):
                st.session_state.pd_report = None
                st.session_state.pd_step = 0
                st.session_state.pd_answers = {}
                st.rerun()

            causes_html = "".join(
                f"<li><b>{c['title']}</b> — <i>{c['likelihood']}</i>: {c['why']}</li>"
                for c in rep["ranked_causes"]
            )
            checks_html = "".join(f"<li>{c}</li>" for c in rep["checks_first"])
            actions_html = "".join(f"<li>{a}</li>" for a in rep["immediate_actions"])
            plan_html = "".join(
                f"<li><b>{p['when']}:</b> {p['title']} — {p['detail']}</li>"
                for p in rep["follow_up_plan"]
            )

            st.markdown(
                f"""
                <div class="tt-card-sage">
                  <div style="font-size:1.3rem; font-weight:700; color:#344E41;">{pl['emoji']} {pl['name']} — Plant Doctor Report</div>
                  <div style="margin-top:4px; font-size:0.9rem;">{rep['uncertainty_note']}</div>
                </div>

                <div class="tt-card">
                  <b>Most likely explanations (ranked)</b>
                  <ul style="margin:6px 0 12px 0; padding-left:18px;">{causes_html}</ul>

                  <b>Checks to distinguish between causes</b>
                  <ul style="margin:6px 0 12px 0; padding-left:18px;">{checks_html}</ul>

                  <b>Immediate actions</b>
                  <ul style="margin:6px 0 12px 0; padding-left:18px;">{actions_html}</ul>

                  <b>Plant-specific natural treatment &amp; prevention</b>
                  <div style="margin-top:4px; font-size:0.92rem;">{rep['plant_specific_treatment']}</div>
                </div>

                <div class="tt-card-brown">
                  <b>Follow-up care checklist &amp; expert boundary</b>
                  <ul style="margin:6px 0 10px 0; padding-left:18px;">{plan_html}</ul>
                  <div style="font-size:0.88rem;"><b>When to seek help from a local gardening expert:</b> {rep['when_to_ask_expert']}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

            plan_start = st.date_input("Start date for care checklist reminders", value=date.today(), key="pd_plan_start")
            if st.button("Add care checklist to Calendar", type="primary", use_container_width=True):
                for item in rep["follow_up_plan"]:
                    d_step = plan_start + timedelta(days=item["day_offset"])
                    _add_reminder_db(
                        {
                            "date": d_step.isoformat(),
                            "plant_label": f"{pl['emoji']} {pl['name']}",
                            "plant_id": pl["id"],
                            "title": item["title"],
                            "detail": item["detail"],
                            "category": "Plant problem",
                            "time_slot": "Morning",
                        }
                    )
                st.success(f"Added care checklist steps for {pl['name']} to your calendar!")

            st.markdown("### Relevant video tutorial")
            st.caption(rep["video_title"])
            st.video(rep["video_url"])

            st.markdown("### Did the plant improve?")
            out_sel = st.radio(
                "Record follow-up outcome:",
                ["Improved — healthier growth", "Partially improved — still monitoring", "Not improved — needs closer check"],
                key="pd_outcome_choice",
            )
            if st.button("Save outcome"):
                _save_outcome_db(f"{pl['emoji']} {pl['name']}", out_sel)
                st.success("Outcome saved.")
            for item in st.session_state.pd_outcomes[:4]:
                st.caption(f"• {item['date']} · {item['plant']}: {item['status']}")


# ==================== 3. ADD (+ BUTTON LIKE YT) ====================
elif yt_tab == "Add":
    st.markdown("## Quick Add")
    a_chips = ["Calendar Event", "Add Plant"]
    ac_cols = st.columns(len(a_chips))
    for col, c_lbl in zip(ac_cols, a_chips):
        with col:
            if st.button(
                c_lbl,
                key=f"yt_chip_a_{c_lbl}",
                use_container_width=True,
                type="primary" if st.session_state.add_chip == c_lbl else "secondary",
            ):
                st.session_state.add_chip = c_lbl
                st.rerun()

    if st.session_state.add_chip == "Calendar Event":
        st.caption("Add a Google-style calendar event, observation log, or custom task.")
        _render_event_composer(st.session_state.selected_day, key_prefix="plus_gcal")
    else:
        st.caption("Add a plant to your garden and schedule its growth-stage reminders.")
        _render_add_plant_form(st.session_state.selected_day, key_prefix="plus_plant")


# ==================== 4. ME (ACCOUNT, BACKUP & GARDEN REPORT) ====================
elif yt_tab == "Me":
    _render_account_and_insights_panel()


# ==================== BOTTOM NAVIGATION BAR (YT STYLE) ====================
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
        if st.button(
            t_lbl,
            key=f"yt_nav_{t_key}",
            use_container_width=True,
            type="primary" if st.session_state.yt_tab == t_key else "secondary",
        ):
            st.session_state.yt_tab = t_key
            st.rerun()
