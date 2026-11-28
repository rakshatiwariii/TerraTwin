"""
TerraTwin — Growing a Greener Tomorrow
Streamlit application with:
- Chic sage / olive / forest / warm-brown / cream palette & high-contrast dark text
- Local SQLite persistence for saved plants, completed tasks, and custom reminders
- Today: Soil-moisture & plant-specific growth checklist + interactive garden calendar
- Compost: Typable materials (kg), recipe pie chart, optional Day 3/Day 7 temperature check, Turned vs. Unturned 21-day comparison
- My Plants: Add/remove plants, plant-specific growth stages, maturity estimates & custom notes
- Plant Doctor: Adaptive Akinator-style quiz, ranked causes with uncertainty, expert escalation note, calendar follow-up & video guide
"""

import calendar
from datetime import date, timedelta
import json
import sqlite3
from typing import Dict, List, Optional
import matplotlib.pyplot as plt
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
    }

    p, span, label, div, li, caption, .stMarkdown, .stCaption,
    [data-testid="stMetricValue"], [data-testid="stMetricLabel"] {
        color: var(--ink) !important;
    }

    h1, h2, h3 {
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

DB_FILE = "terratwin.db"


# ==================== LOCAL SQLITE STORAGE HELPERS ====================
def _init_db() -> None:
    try:
        with sqlite3.connect(DB_FILE) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS garden_plants (
                    plant_id TEXT PRIMARY KEY,
                    planted_on TEXT NOT NULL,
                    note TEXT DEFAULT ''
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
                    tag TEXT DEFAULT 'Reminder'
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
    except sqlite3.Error:
        pass


def _load_initial_state() -> None:
    _init_db()

    if "main_section" not in st.session_state:
        st.session_state.main_section = "Today"
    if "selected_day" not in st.session_state:
        st.session_state.selected_day = date.today()
    if "cal_plant_filter" not in st.session_state:
        st.session_state.cal_plant_filter = "All plants"

    if "garden_plants" not in st.session_state:
        loaded_plants = []
        try:
            with sqlite3.connect(DB_FILE) as conn:
                rows = conn.execute("SELECT plant_id, planted_on, note FROM garden_plants").fetchall()
                loaded_plants = [{"plant_id": r[0], "planted_on": r[1], "note": r[2]} for r in rows]
        except sqlite3.Error:
            loaded_plants = []

        if not loaded_plants:
            loaded_plants = [
                {"plant_id": "tomato", "planted_on": date.today().isoformat(), "note": "Terrace grow bag"},
                {"plant_id": "marigold", "planted_on": date.today().isoformat(), "note": "Sunny spot"},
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
        rems: List[Dict] = []
        try:
            with sqlite3.connect(DB_FILE) as conn:
                for _, d_str, p_lbl, p_id, title, detail, tag in conn.execute(
                    "SELECT id, rem_date, plant_label, plant_id, title, detail, tag FROM reminders ORDER BY id ASC"
                ).fetchall():
                    rems.append(
                        {
                            "date": d_str,
                            "plant_label": p_lbl,
                            "plant_id": p_id,
                            "title": title,
                            "detail": detail,
                            "tag": tag,
                        }
                    )
        except sqlite3.Error:
            pass
        st.session_state.custom_reminders = rems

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
                    "SELECT log_date, plant_label, outcome FROM doctor_outcomes ORDER BY id DESC LIMIT 10"
                ).fetchall():
                    outs.append({"date": d_str, "plant": p_lbl, "status": out_txt})
        except sqlite3.Error:
            pass
        st.session_state.pd_outcomes = outs


def _save_garden_plants(plants_list: List[Dict]) -> None:
    try:
        with sqlite3.connect(DB_FILE) as conn:
            conn.execute("DELETE FROM garden_plants")
            for item in plants_list:
                conn.execute(
                    "INSERT OR REPLACE INTO garden_plants (plant_id, planted_on, note) VALUES (?, ?, ?)",
                    (item["plant_id"], item["planted_on"], item.get("note", "")),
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
    st.session_state.custom_reminders.append(rem)
    try:
        with sqlite3.connect(DB_FILE) as conn:
            conn.execute(
                "INSERT INTO reminders (rem_date, plant_label, plant_id, title, detail, tag) VALUES (?, ?, ?, ?, ?, ?)",
                (rem["date"], rem["plant_label"], rem.get("plant_id", "custom"), rem["title"], rem.get("detail", ""), rem.get("tag", "Reminder")),
            )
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


_load_initial_state()


# ==================== TASK & CALENDAR GENERATION ====================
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
            "stage": stage["label"],
            "title": f"{pname} — Check if topsoil needs water (avoid automatic daily watering)",
            "detail": (
                f"Feel 2–3 cm into the soil first. {plant['while_growing']['watering']} "
                "Dryness can come from strong afternoon sun, wind, a small pot, soil water retention, or root stress."
            ),
        },
        {
            "key": f"{d_str}|{pid}|inspect",
            "plant_id": pid,
            "plant_name": pname,
            "emoji": plant["emoji"],
            "day_num": age_days,
            "stage": stage["label"],
            "title": f"{pname} — Inspect leaves, stems & sun/wind exposure",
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
                "stage": stage["label"],
                "title": f"{pname} — Weekly growth & support check",
                "detail": f"Check support/staking and tidy spent or damaged parts ({plant['after_growth']['care_storage']}).",
            }
        )

    return tasks


def _all_tasks_on_date(target_day: date, plant_filter: str = "All plants") -> List[Dict]:
    plant_map = {p["id"]: p for p in PLANTS_DB}
    items: List[Dict] = []

    for entry in st.session_state.garden_plants:
        pl = plant_map.get(entry["plant_id"])
        if not pl:
            continue
        label_str = f"{pl['emoji']} {pl['name']}"
        if plant_filter != "All plants" and label_str != plant_filter:
            continue
        items.extend(_tasks_for_plant_on_date(pl, date.fromisoformat(entry["planted_on"]), target_day))

    for idx, rem in enumerate(st.session_state.custom_reminders):
        if rem["date"] == target_day.isoformat():
            if plant_filter != "All plants" and rem["plant_label"] != plant_filter:
                continue
            items.append(
                {
                    "key": f"{target_day.isoformat()}|rem|{idx}",
                    "plant_id": rem.get("plant_id", "custom"),
                    "plant_name": rem["plant_label"],
                    "emoji": "📌",
                    "day_num": 0,
                    "stage": rem.get("tag", "Reminder"),
                    "title": f"{rem['plant_label']} — {rem['title']}",
                    "detail": rem.get("detail", ""),
                }
            )

    return items


def _render_calendar_grid(focus_day: date) -> None:
    year, month = focus_day.year, focus_day.month
    st.markdown(f"### {calendar.month_name[month]} {year}")
    cols_h = st.columns(7)
    for col, day_h in zip(cols_h, ["M", "T", "W", "T", "F", "S", "S"]):
        with col:
            st.markdown(f"<div style='text-align:center; font-weight:700; color:#76543B;'>{day_h}</div>", unsafe_allow_html=True)

    cal = calendar.Calendar(firstweekday=0)
    for week in cal.monthdayscalendar(year, month):
        row_cols = st.columns(7)
        for i, d_num in enumerate(week):
            with row_cols[i]:
                if d_num == 0:
                    st.write("")
                else:
                    d_obj = date(year, month, d_num)
                    has_ev = len(_all_tasks_on_date(d_obj, st.session_state.cal_plant_filter)) > 0
                    marker = " ●" if has_ev else ""
                    is_selected = d_obj == st.session_state.selected_day
                    if st.button(
                        f"{d_num}{marker}",
                        key=f"cal_btn_{d_obj.isoformat()}",
                        use_container_width=True,
                        type="primary" if is_selected else "secondary",
                    ):
                        st.session_state.selected_day = d_obj
                        st.rerun()


# ==================== HEADER & FOUR MAIN SECTIONS ====================
st.markdown(
    """
    <div class="tt-card-sage" style="display:flex; justify-content:space-between; align-items:center;">
      <div>
        <div style="font-family:'Fraunces',serif; font-size:1.6rem; font-weight:700; color:#344E41;">
          TerraTwin
        </div>
        <div style="font-size:0.9rem; color:#292D27;">
          Growing a Greener Tomorrow — A little care, every day.
        </div>
      </div>
      <div style="font-size:0.82rem; font-weight:600; color:#76543B;">
        50 Plants · Compost &amp; Care
      </div>
    </div>
    """,
    unsafe_allow_html=True,
)

nav_cols = st.columns(4)
for col, (s_key, s_label) in zip(
    nav_cols,
    [
        ("Today", "🌱 Today"),
        ("Compost", "♻️ Compost"),
        ("My Plants", "🪴 My Plants"),
        ("Plant Doctor", "🩺 Plant Doctor"),
    ],
):
    with col:
        if st.button(
            s_label,
            key=f"main_nav_{s_key}",
            use_container_width=True,
            type="primary" if st.session_state.main_section == s_key else "secondary",
        ):
            st.session_state.main_section = s_key
            st.rerun()

section = st.session_state.main_section


# ==================== 1. TODAY: CHECKLIST & CALENDAR ====================
if section == "Today":
    st.markdown("## Today")
    st.caption(f"A little care, every day · {date.today().strftime('%A, %d %B %Y')}")

    sel_day = st.session_state.selected_day
    day_tasks = _all_tasks_on_date(sel_day)
    done_count = sum(1 for t in day_tasks if st.session_state.task_completions.get(t["key"], False))
    total_count = len(day_tasks)
    progress_pct = int((done_count / total_count) * 100) if total_count else 0

    st.markdown(f"### Today's care · {sel_day.strftime('%d %b %Y')}")
    st.progress(progress_pct / 100.0, text=f"{done_count} of {total_count} completed ({progress_pct}%)")

    if not day_tasks:
        st.markdown(
            '<div class="tt-card">No tasks scheduled for this date yet. Add plants in <b>My Plants</b> or add a custom reminder below.</div>',
            unsafe_allow_html=True,
        )
    else:
        for t in day_tasks:
            was_done = bool(st.session_state.task_completions.get(t["key"], False))
            st.markdown(
                f"""
                <div class="tt-card">
                  <div style="font-weight:700; color:#344E41;">{t['emoji']} {t['title']}</div>
                  <div style="font-size:0.8rem; color:#76543B; margin-top:2px;">{t['stage']}</div>
                  <div style="margin-top:6px; font-size:0.92rem;">{t['detail']}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            new_done = st.checkbox("Mark task completed", value=was_done, key=f"chk_{t['key']}")
            if new_done != was_done:
                st.session_state.task_completions[t["key"]] = new_done
                _save_task_completion(t["key"], new_done)

    if total_count > 0 and st.button("Reset checklist for this day"):
        for t in day_tasks:
            st.session_state.task_completions[t["key"]] = False
            _save_task_completion(t["key"], False)
        st.rerun()

    st.markdown("---")
    st.markdown("## My Garden Calendar")
    plant_filter_list = ["All plants"] + [
        f"{p['emoji']} {p['name']}"
        for p in PLANTS_DB
        if any(gp["plant_id"] == p["id"] for gp in st.session_state.garden_plants)
    ]
    if st.session_state.cal_plant_filter not in plant_filter_list:
        st.session_state.cal_plant_filter = "All plants"
    st.session_state.cal_plant_filter = st.selectbox(
        "Filter calendar by plant",
        plant_filter_list,
        index=plant_filter_list.index(st.session_state.cal_plant_filter),
    )

    _render_calendar_grid(sel_day)

    filtered_day_tasks = _all_tasks_on_date(sel_day, st.session_state.cal_plant_filter)
    st.markdown(f"#### Scheduled items on {sel_day.strftime('%d %b %Y')}")
    if not filtered_day_tasks:
        st.caption("No scheduled tasks or reminders on this date.")
    else:
        for ft in filtered_day_tasks:
            st.markdown(f"- **{ft['emoji']} {ft['title']}** — {ft['detail']}")

    with st.expander("➕ Add custom reminder or note on calendar", expanded=False):
        rem_plant = st.selectbox("Plant or topic", ["General Garden"] + [f"{p['emoji']} {p['name']}" for p in PLANTS_DB])
        rem_date = st.date_input("Reminder date", value=sel_day, key="rem_date_input")
        rem_title = st.text_input("Reminder title", placeholder="e.g., Check terrace afternoon shade")
        rem_note = st.text_input("Note", placeholder="Optional details")
        if st.button("Add to Calendar", type="primary"):
            if rem_title.strip():
                _add_reminder_db(
                    {
                        "date": rem_date.isoformat(),
                        "plant_label": rem_plant,
                        "plant_id": "custom",
                        "title": rem_title.strip(),
                        "detail": rem_note.strip() or "Custom garden note.",
                        "tag": "Custom Reminder",
                    }
                )
                st.success("Saved reminder to calendar.")
                st.rerun()


# ==================== 2. COMPOST: WASTE ENTRY, PIE CHART, TEMP CHECK & 21-DAY SIMULATION ====================
elif section == "Compost":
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

    with st.expander("21-day timeline (Turned pile)", expanded=False):
        for idx_d, day_val in enumerate(sim_turned.days):
            turn_note = " · Turn pile today" if int(day_val) in sim_turned.turning_days else ""
            st.markdown(
                f"- **Day {int(day_val)}**: ~{sim_turned.core_temp_c[idx_d]:.0f} °C centre · {sim_turned.min_oxygen_pct[idx_d]:.0f}% lowest air{turn_note}"
            )


# ==================== 3. MY PLANTS: ADD/REMOVE, PLANT-SPECIFIC STAGES & NOTES ====================
elif section == "My Plants":
    st.markdown("## My Plants")
    st.caption("Each plant uses its own growth timeline, care needs, and maturity estimate.")

    plant_lookup = {p["id"]: p for p in PLANTS_DB}
    labels_all = [f"{p['emoji']} {p['name']} ({p['category']} · {p['days_to_ready']})" for p in PLANTS_DB]
    label_to_id = {f"{p['emoji']} {p['name']} ({p['category']} · {p['days_to_ready']})": p["id"] for p in PLANTS_DB}

    st.markdown("<div class='tt-card-sage'><b>Add a plant to My Plants</b></div>", unsafe_allow_html=True)
    new_plant_lbl = st.selectbox("Choose from 50 plants", labels_all)
    new_plant_dt = st.date_input("Planting / start date", value=date.today(), key="mp_start_dt")
    new_plant_note = st.text_input("Note (location, pot, or reminder)", placeholder="e.g., West-facing terrace, check soil before watering")
    if st.button("Add Plant", type="primary", use_container_width=True):
        st.session_state.garden_plants.append(
            {
                "plant_id": label_to_id[new_plant_lbl],
                "planted_on": new_plant_dt.isoformat(),
                "note": new_plant_note.strip() or "Added to My Plants",
            }
        )
        _save_garden_plants(st.session_state.garden_plants)
        st.success("Plant added to My Plants and calendar.")
        st.rerun()

    st.markdown("### Your plants & growth timelines")
    for idx, gp in enumerate(list(st.session_state.garden_plants)):
        pl = plant_lookup.get(gp["plant_id"])
        if not pl:
            continue
        age_d = max(1, (date.today() - date.fromisoformat(gp["planted_on"])).days + 1)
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
                Current stage: <b>{cur_stg['label']}</b> · Note: {gp.get('note', '')}
              </div>
              <ul style="margin:8px 0 0 0; padding-left:18px; font-size:0.9rem;">{stgs_html}</ul>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if st.button(f"Remove {pl['name']}", key=f"del_mp_{idx}"):
            st.session_state.garden_plants.pop(idx)
            _save_garden_plants(st.session_state.garden_plants)
            st.rerun()


# ==================== 4. PLANT DOCTOR: ADAPTIVE QUIZ + RANKED REPORT + VIDEO ====================
elif section == "Plant Doctor":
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
        if st.button("Add care checklist to My Garden Calendar", type="primary", use_container_width=True):
            for item in rep["follow_up_plan"]:
                d_step = plan_start + timedelta(days=item["day_offset"])
                _add_reminder_db(
                    {
                        "date": d_step.isoformat(),
                        "plant_label": f"{pl['emoji']} {pl['name']}",
                        "plant_id": pl["id"],
                        "title": item["title"],
                        "detail": item["detail"],
                        "tag": f"Plant Doctor ({item['when']})",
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
