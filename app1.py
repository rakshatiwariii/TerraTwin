"""
TerraTwin — Growing a Greener Tomorrow
Four main sections:
1. Today — Daily conditional plant-care checklist (by plant & date) + My Garden Calendar
2. Compost — Typable materials, recipe pie chart, optional Day 3/Day 7 temperature check, Turned vs. Unturned 21-day timeline
3. My Plants — Add/remove plants, plant-specific growth stages & maturity estimates, custom notes/reminders
4. Plant Doctor — Adaptive quiz (7-12 questions), ranked causes with uncertainty, when to ask an expert, calendar steps & video guide
"""

import calendar
from datetime import date, timedelta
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
        --line: #D8D4C5;
        --sage-tint: #EBF0E4;
        --brown-tint: #F1EAE2;
    }

    .stApp {
        background-color: var(--cream) !important;
        color: var(--ink) !important;
        font-family: 'Plus Jakarta Sans', -apple-system, sans-serif !important;
    }

    p, span, label, div, li, caption, .stMarkdown, .stCaption, [data-testid="stMetricValue"], [data-testid="stMetricLabel"] {
        color: var(--ink) !important;
    }

    h1, h2, h3 {
        font-family: 'Fraunces', Georgia, serif !important;
        color: var(--forest) !important;
        font-weight: 700 !important;
    }

    .tt-card {
        background-color: var(--card);
        border: 1px solid var(--line);
        border-radius: 16px;
        padding: 15px 18px;
        margin-bottom: 12px;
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
        border: 1px solid #CBB6A3;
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

# Material labels matching requested everyday names
MATERIAL_DISPLAY_NAMES: Dict[str, str] = {
    "Kitchen scraps": "Kitchen scraps",
    "Dry leaves": "Dry leaves",
    "Soiled cardboard": "Cardboard",
    "Straw": "Straw",
    "Crop stubble": "Crop residue",
    "Sawdust": "Sawdust",
    "Aged manure": "Aged manure",
    "Soil": "Soil",
}


def _init_state() -> None:
    if "main_section" not in st.session_state:
        st.session_state.main_section = "Today"
    if "waste_weights" not in st.session_state:
        st.session_state.waste_weights = {
            "Kitchen scraps": 2.0,
            "Dry leaves": 3.0,
        }
    if "analysed_weights" not in st.session_state:
        st.session_state.analysed_weights = dict(st.session_state.waste_weights)
    if "day3_temp" not in st.session_state:
        st.session_state.day3_temp = 0.0
    if "day7_temp" not in st.session_state:
        st.session_state.day7_temp = 0.0
    if "garden_plants" not in st.session_state:
        st.session_state.garden_plants = [
            {"plant_id": "tomato", "planted_on": date.today().isoformat(), "note": "Terrace grow bag"},
            {"plant_id": "marigold", "planted_on": date.today().isoformat(), "note": "Near border"},
        ]
    # Keyed by f"{date_iso}|{plant_id}|{task_slug}" -> bool
    if "task_completions" not in st.session_state:
        st.session_state.task_completions = {}
    # Custom reminders/notes keyed by date_iso -> list of dicts
    if "custom_reminders" not in st.session_state:
        st.session_state.custom_reminders = []
    if "selected_day" not in st.session_state:
        st.session_state.selected_day = date.today()
    if "cal_plant_filter" not in st.session_state:
        st.session_state.cal_plant_filter = "All plants"
    # Plant Doctor adaptive state
    if "pd_step" not in st.session_state:
        st.session_state.pd_step = 0
    if "pd_plant_id" not in st.session_state:
        st.session_state.pd_plant_id = "tomato"
    if "pd_answers" not in st.session_state:
        st.session_state.pd_answers = {}
    if "pd_report" not in st.session_state:
        st.session_state.pd_report = None
    if "pd_outcomes" not in st.session_state:
        st.session_state.pd_outcomes = []


_init_state()


def _tasks_for_plant_on_date(plant: Dict, planted_on: date, target_day: date) -> List[Dict]:
    """Generates conditional, plant-specific tasks for a single plant on a given date."""
    age_days = (target_day - planted_on).days + 1
    if age_days < 1:
        return []

    stage = get_current_stage_for_plant(plant, age_days)
    pid = plant["id"]
    pname = plant["name"]
    d_str = target_day.isoformat()

    items = [
        {
            "slug": "moisture",
            "key": f"{d_str}|{pid}|moisture",
            "plant_id": pid,
            "plant_name": pname,
            "emoji": plant["emoji"],
            "day_num": age_days,
            "stage": stage["label"],
            "title": f"{pname} — Check if topsoil needs water (do not water blindly)",
            "detail": (
                f"Feel 2–3 cm into the soil. {plant['while_growing']['watering']} "
                "Dryness can come from afternoon sun, wind, pot size, or root stress."
            ),
        },
        {
            "slug": "inspect",
            "key": f"{d_str}|{pid}|inspect",
            "plant_id": pid,
            "plant_name": pname,
            "emoji": plant["emoji"],
            "day_num": age_days,
            "stage": stage["label"],
            "title": f"{pname} — Inspect leaves, stems & sun/wind exposure",
            "detail": f"Check for spots, pests, or heat stress ({plant['sunlight']}). Watch for: {plant['while_growing']['problems']}",
        },
        {
            "slug": "stage_care",
            "key": f"{d_str}|{pid}|stage_care",
            "plant_id": pid,
            "plant_name": pname,
            "emoji": plant["emoji"],
            "day_num": age_days,
            "stage": stage["label"],
            "title": f"{pname} — {stage['label']}: {stage['short_goal']}",
            "detail": f"Care focus: {stage['focus']} Feeding note: {stage['feeding']}",
        },
    ]

    if age_days % 7 == 0:
        items.append(
            {
                "slug": "weekly_check",
                "key": f"{d_str}|{pid}|weekly_check",
                "plant_id": pid,
                "plant_name": pname,
                "emoji": plant["emoji"],
                "day_num": age_days,
                "stage": stage["label"],
                "title": f"{pname} — Weekly growth & support check",
                "detail": f"Check stem support/staking and prune dead or spent growth ({plant['after_growth']['care_storage']}).",
            }
        )

    return items


def _all_tasks_on_date(target_day: date, plant_filter: str = "All plants") -> List[Dict]:
    plant_map = {p["id"]: p for p in PLANTS_DB}
    all_items: List[Dict] = []

    for entry in st.session_state.garden_plants:
        pl = plant_map.get(entry["plant_id"])
        if not pl:
            continue
        if plant_filter != "All plants" and f"{pl['emoji']} {pl['name']}" != plant_filter:
            continue
        p_date = date.fromisoformat(entry["planted_on"])
        all_items.extend(_tasks_for_plant_on_date(pl, p_date, target_day))

    for idx, rem in enumerate(st.session_state.custom_reminders):
        if rem["date"] == target_day.isoformat():
            if plant_filter != "All plants" and rem["plant_label"] != plant_filter:
                continue
            all_items.append(
                {
                    "slug": f"rem_{idx}",
                    "key": f"{target_day.isoformat()}|rem|{idx}",
                    "plant_id": rem.get("plant_id", "custom"),
                    "plant_name": rem["plant_label"],
                    "emoji": "📌",
                    "day_num": 0,
                    "stage": rem.get("tag", "Reminder"),
                    "title": f"{rem['plant_label']} — {rem['title']}",
                    "detail": rem["detail"],
                }
            )

    return all_items


def _render_month_calendar(focus_day: date) -> None:
    """Renders a clean month grid with task indicators and clickable day selection."""
    year, month = focus_day.year, focus_day.month
    st.markdown(f"### {calendar.month_name[month]} {year}")
    day_headers = ["M", "T", "W", "T", "F", "S", "S"]
    h_cols = st.columns(7)
    for col, h in zip(h_cols, day_headers):
        with col:
            st.markdown(f"<div style='text-align:center; font-weight:700; color:#76543B;'>{h}</div>", unsafe_allow_html=True)

    cal = calendar.Calendar(firstweekday=0)
    for week in cal.monthdayscalendar(year, month):
        w_cols = st.columns(7)
        for idx, day_num in enumerate(week):
            with w_cols[idx]:
                if day_num == 0:
                    st.write("")
                else:
                    d_obj = date(year, month, day_num)
                    has_tasks = len(_all_tasks_on_date(d_obj, st.session_state.cal_plant_filter)) > 0
                    dot = " ●" if has_tasks else ""
                    is_sel = d_obj == st.session_state.selected_day
                    if st.button(f"{day_num}{dot}", key=f"cal_d_{d_obj.isoformat()}", use_container_width=True, type="primary" if is_sel else "secondary"):
                        st.session_state.selected_day = d_obj
                        st.rerun()


# ==================== HEADER & FOUR MAIN SECTIONS ====================
st.markdown(
    """
    <div class="tt-card-sage" style="display:flex; justify-content:space-between; align-items:center;">
      <div>
        <div style="font-family:'Fraunces',serif; font-size:1.55rem; font-weight:700; color:#344E41;">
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

sec_cols = st.columns(4)
sections = [
    ("Today", "🌱 Today"),
    ("Compost", "♻️ Compost"),
    ("My Plants", "🪴 My Plants"),
    ("Plant Doctor", "🩺 Plant Doctor"),
]
for col, (s_key, s_label) in zip(sec_cols, sections):
    with col:
        if st.button(s_label, key=f"sec_{s_key}", use_container_width=True, type="primary" if st.session_state.main_section == s_key else "secondary"):
            st.session_state.main_section = s_key
            st.rerun()

section = st.session_state.main_section


# ==================== 1. TODAY: CHECKLIST & CALENDAR ====================
if section == "Today":
    st.markdown("## Today")
    st.caption(f"A little care, every day · {date.today().strftime('%A, %d %B %Y')}")

    sel_day = st.session_state.selected_day
    tasks = _all_tasks_on_date(sel_day)
    done_cnt = sum(1 for t in tasks if st.session_state.task_completions.get(t["key"], False))
    tot_cnt = len(tasks)
    pct = int((done_cnt / tot_cnt) * 100) if tot_cnt else 0

    st.markdown(f"### Care checklist — {sel_day.strftime('%d %b %Y')}")
    st.progress(pct / 100.0, text=f"{done_cnt} of {tot_cnt} completed ({pct}%)")

    if not tasks:
        st.markdown('<div class="tt-card">No scheduled tasks for this date yet. Add plants in <b>My Plants</b> or add a custom reminder below.</div>', unsafe_allow_html=True)
    else:
        for t in tasks:
            checked = bool(st.session_state.task_completions.get(t["key"], False))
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
            new_val = st.checkbox("Completed", value=checked, key=f"done_{t['key']}")
            st.session_state.task_completions[t["key"]] = new_val

    if tot_cnt > 0 and st.button("Reset checklist for this day"):
        for t in tasks:
            st.session_state.task_completions[t["key"]] = False
        st.rerun()

    st.markdown("---")
    st.markdown("## My Garden Calendar")
    plant_filter_opts = ["All plants"] + [
        f"{p['emoji']} {p['name']}"
        for p in PLANTS_DB
        if any(e["plant_id"] == p["id"] for e in st.session_state.garden_plants)
    ]
    if st.session_state.cal_plant_filter not in plant_filter_opts:
        st.session_state.cal_plant_filter = "All plants"
    st.session_state.cal_plant_filter = st.selectbox(
        "Filter calendar by plant",
        plant_filter_opts,
        index=plant_filter_opts.index(st.session_state.cal_plant_filter),
    )

    _render_month_calendar(sel_day)

    with st.expander("➕ Add custom reminder or note on calendar", expanded=False):
        rem_plant = st.selectbox("Plant or topic", ["General Garden"] + [f"{p['emoji']} {p['name']}" for p in PLANTS_DB])
        rem_date = st.date_input("Reminder date", value=sel_day, key="rem_dt")
        rem_title = st.text_input("Reminder / note title", placeholder="e.g., Check terrace shade cloth")
        rem_note = st.text_input("Details", placeholder="Optional note")
        if st.button("Save Reminder to Calendar", type="primary"):
            if rem_title.strip():
                st.session_state.custom_reminders.append(
                    {
                        "date": rem_date.isoformat(),
                        "plant_label": rem_plant,
                        "title": rem_title.strip(),
                        "detail": rem_note.strip() or "Custom garden reminder.",
                        "tag": "Custom Reminder",
                    }
                )
                st.success("Reminder added to calendar.")
                st.rerun()


# ==================== 2. COMPOST: WASTE ENTRY, PIE CHART, TEMP CHECK & 21-DAY SIMULATION ====================
elif section == "Compost":
    st.markdown("## Compost")
    st.markdown("### Your compost mix")
    st.caption("Enter the materials you currently have (kg). You do not need to fill every field.")

    mat_keys = list(MATERIAL_DISPLAY_NAMES.keys())
    cols = st.columns(2)
    for idx, m_key in enumerate(mat_keys):
        disp_label = MATERIAL_DISPLAY_NAMES[m_key]
        cur_v = float(st.session_state.waste_weights.get(m_key, 0.0))
        with cols[idx % 2]:
            entered = st.number_input(
                f"{disp_label} (kg)",
                min_value=0.0,
                max_value=500.0,
                value=cur_v,
                step=0.5,
                key=f"mat_in_{m_key}",
            )
            if entered > 0:
                st.session_state.waste_weights[m_key] = entered
            elif m_key in st.session_state.waste_weights:
                del st.session_state.waste_weights[m_key]

    if st.button("Analyse my materials", type="primary", use_container_width=True):
        st.session_state.analysed_weights = dict(st.session_state.waste_weights)

    mix = analyze_mix(st.session_state.analysed_weights)

    st.markdown("### Mixing recipe")
    rec_clean = {MATERIAL_DISPLAY_NAMES.get(k, k): v for k, v in mix.recommended_weights.items() if v > 0}
    if rec_clean:
        fig, ax = plt.subplots(figsize=(5.4, 3.4))
        fig.patch.set_facecolor("#FFFFFF")
        ax.set_facecolor("#FFFFFF")
        colors = ["#344E41", "#76543B", "#606C38", "#A3B18A", "#8C6D46", "#4A6B5D", "#9C7A54", "#B5C29E"]
        ax.pie(
            list(rec_clean.values()),
            labels=[f"{k} ({v:.1f} kg)" for k, v in rec_clean.items()],
            autopct="%1.0f%%",
            startangle=140,
            colors=colors[: len(rec_clean)],
            textprops={"color": "#292D27", "fontsize": 9},
        )
        ax.set_title("Recommended Recipe Balance", color="#344E41", fontsize=11, fontweight="bold")
        st.pyplot(fig)
        plt.close(fig)

    advice_li = "".join(f"<li>{a}</li>" for a in mix.plain_advice)
    st.markdown(
        f"""
        <div class="tt-card-sage">
          <b>Recipe status: {mix.status_label}</b> · Total: <b>{mix.total_kg:.1f} kg</b> ·
          Moisture: <b>{mix.moisture_pct:.0f}%</b> · Wet/Dry balance: <b>{mix.cn_ratio:.0f}:1</b>
          <ul style="margin:6px 0 0 0; padding-left:18px;">{advice_li}</ul>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Optional temperature check (Day 3 and Day 7)
    st.markdown("### Optional temperature check")
    st.caption("If you have a compost thermometer, enter your Day 3 and Day 7 centre readings. You can skip this if you don't have one.")
    tc1, tc2 = st.columns(2)
    with tc1:
        st.session_state.day3_temp = st.number_input("Day 3 centre reading (°C)", min_value=0.0, max_value=80.0, value=float(st.session_state.day3_temp), step=0.5)
    with tc2:
        st.session_state.day7_temp = st.number_input("Day 7 centre reading (°C)", min_value=0.0, max_value=80.0, value=float(st.session_state.day7_temp), step=0.5)

    obs: Optional[tuple] = None
    if st.session_state.day7_temp > 0:
        obs = (7, float(st.session_state.day7_temp))
    elif st.session_state.day3_temp > 0:
        obs = (3, float(st.session_state.day3_temp))

    # 21-Day Pile Simulation: Turned vs. Unturned (no unnecessary graphs)
    st.markdown("### 21-Day Pile Simulation: Turned vs. Unturned")
    st.markdown(
        """
        <div class="tt-card">
          <b>Quick guide:</b> <b>Turned pile</b> = regular mixing for fresh air · <b>Unturned pile</b> = left unmixed ·
          <b>Temperature</b> = estimated centre warmth · <b>Moisture</b> = wet/dry balance · <b>Turning days</b> = suggested days to mix.
        </div>
        """,
        unsafe_allow_html=True,
    )

    sim_turned = simulate_compost_21d(mix=mix, ambient_temp_c=28.0, enable_smart_turning=True, observed_reading=obs)
    sim_unturned = simulate_compost_21d(mix=mix, ambient_temp_c=28.0, enable_smart_turning=False, observed_reading=obs)

    c_turn, c_unturn = st.columns(2)
    with c_turn:
        st.markdown(
            f"""
            <div class="tt-card-sage">
              <b>Turned pile</b><br>
              • Peak temperature: <b>{sim_turned.core_temp_c.max():.0f} °C</b><br>
              • Moisture estimate: <b>{mix.moisture_pct:.0f}%</b> ({mix.status_label})<br>
              • Turning days: <b>{sim_turned.turning_days if sim_turned.turning_days else "None needed"}</b><br>
              • Low-air days: <b>{sim_turned.low_air_days_count} of 21</b>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with c_unturn:
        st.markdown(
            f"""
            <div class="tt-card-brown">
              <b>Unturned pile</b><br>
              • Peak temperature: <b>{sim_unturned.core_temp_c.max():.0f} °C</b><br>
              • Moisture estimate: <b>{mix.moisture_pct:.0f}%</b><br>
              • Turning days: <b>None (unturned)</b><br>
              • Low-air days: <b>{sim_unturned.low_air_days_count} of 21</b>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with st.expander("Day-by-day 21-day timeline (Turned pile)", expanded=False):
        for d_idx, day_val in enumerate(sim_turned.days):
            turn_flag = " · 🔄 Turn pile today" if int(day_val) in sim_turned.turning_days else ""
            st.markdown(
                f"- **Day {int(day_val)}**: ~{sim_turned.core_temp_c[d_idx]:.0f} °C centre · {sim_turned.min_oxygen_pct[d_idx]:.0f}% lowest air{turn_flag}"
            )


# ==================== 3. MY PLANTS: ADD/REMOVE, PLANT-SPECIFIC STAGES & NOTES ====================
elif section == "My Plants":
    st.markdown("## My Plants")
    st.caption("Each plant uses its own growth timeline and care needs—no single generic schedule forced onto every plant.")

    plant_map = {p["id"]: p for p in PLANTS_DB}
    choice_labels = [f"{p['emoji']} {p['name']} ({p['category']} · {p['days_to_ready']})" for p in PLANTS_DB]
    label_to_id = {f"{p['emoji']} {p['name']} ({p['category']} · {p['days_to_ready']})": p["id"] for p in PLANTS_DB}

    with st.container():
        st.markdown("<div class='tt-card-sage'><b>Add a plant to My Plants</b></div>", unsafe_allow_html=True)
        add_sel = st.selectbox("Select plant from all 50", choice_labels)
        add_dt = st.date_input("Planting / start date", value=date.today(), key="add_plant_dt")
        add_note = st.text_input("Optional note (pot size, location, or reminder)", placeholder="e.g., East balcony pot, check soil before watering")
        if st.button("Add Plant", type="primary", use_container_width=True):
            st.session_state.garden_plants.append(
                {
                    "plant_id": label_to_id[add_sel],
                    "planted_on": add_dt.isoformat(),
                    "note": add_note.strip() or "Added to My Plants",
                }
            )
            st.success(f"Added {add_sel}!")
            st.rerun()

    st.markdown("### Your tracked plants & growth stages")
    for idx, entry in enumerate(list(st.session_state.garden_plants)):
        pl = plant_map.get(entry["plant_id"])
        if not pl:
            continue
        p_date = date.fromisoformat(entry["planted_on"])
        age_d = max(1, (date.today() - p_date).days + 1)
        cur_stg = get_current_stage_for_plant(pl, age_d)
        all_stgs = get_plant_growth_stages(pl)
        stage_list_html = "".join(f"<li><b>{s['label']}:</b> {s['focus']} — <i>{s['feeding']}</i></li>" for s in all_stgs)

        st.markdown(
            f"""
            <div class="tt-card">
              <div style="font-weight:700; font-size:1.05rem; color:#344E41;">
                {pl['emoji']} {pl['name']} · Day {age_d} (Est. maturity: {pl['days_to_ready']})
              </div>
              <div style="font-size:0.86rem; color:#76543B; margin-top:2px;">
                Current stage: <b>{cur_stg['label']}</b> · Note: {entry.get('note', '')}
              </div>
              <div style="margin-top:8px; font-size:0.9rem;">
                <b>Plant-specific growth stages:</b>
                <ul style="margin:4px 0 0 0; padding-left:18px;">{stage_list_html}</ul>
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if st.button(f"Remove {pl['name']}", key=f"rem_plant_{idx}"):
            st.session_state.garden_plants.pop(idx)
            st.rerun()


# ==================== 4. PLANT DOCTOR: ADAPTIVE QUIZ + RANKED REPORT + VIDEO ====================
elif section == "Plant Doctor":
    st.markdown("## Plant Doctor")
    st.caption("Adaptive quiz tailored to your plant and symptoms—most checks take 7–10 questions.")

    if st.session_state.pd_report is None:
        plant_map = {p["id"]: p for p in PLANTS_DB}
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
            quick_ids = ["tomato", "rose", "marigold", "spinach"]
            q_cols = st.columns(4)
            for col, qid in zip(q_cols, quick_ids):
                pl = plant_map[qid]
                with col:
                    if st.button(f"{pl['emoji']} {pl['name']}", key=f"pd_q_{qid}", use_container_width=True, type="primary" if st.session_state.pd_plant_id == qid else "secondary"):
                        st.session_state.pd_plant_id = qid
                        st.rerun()
            all_opts = {f"{p['emoji']} {p['name']} ({p['category']})": p["id"] for p in PLANTS_DB}
            cur_pl = plant_map[st.session_state.pd_plant_id]
            cur_lbl = f"{cur_pl['emoji']} {cur_pl['name']} ({cur_pl['category']})"
            picked = st.selectbox("Or pick from all 50 plants", list(all_opts.keys()), index=list(all_opts.keys()).index(cur_lbl))
            st.session_state.pd_plant_id = all_opts[picked]
        else:
            labels = list(q["options"].keys())
            prev_val = st.session_state.pd_answers.get(q["id"])
            def_i = 0
            for i, lbl in enumerate(labels):
                if q["options"][lbl] == prev_val:
                    def_i = i
                    break
            chosen_lbl = st.radio("Select an answer:", labels, index=def_i, key=f"pd_ans_{q['id']}")
            st.session_state.pd_answers[q["id"]] = q["options"][chosen_lbl]

        with st.expander("📷 Optional photo clue (visual reference only)", expanded=False):
            photo = st.file_uploader("Upload a photo of the leaf or plant", type=["jpg", "jpeg", "png"])
            if photo is not None:
                st.image(photo, caption="Photo attached as a visual clue—not a confirmed diagnosis.", width=240)

        nav_b1, nav_b2 = st.columns(2)
        with nav_b1:
            if step > 0 and st.button("Back", use_container_width=True):
                st.session_state.pd_step = step - 1
                st.rerun()
        with nav_b2:
            if step < total_q - 1:
                if st.button("Next", type="primary", use_container_width=True):
                    st.session_state.pd_step = step + 1
                    st.rerun()
            else:
                if st.button("See Plant Doctor Report", type="primary", use_container_width=True):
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

        ranked_html = "".join(
            f"<li><b>{item['title']}</b> — <i>{item['likelihood']}</i>: {item['why']}</li>"
            for item in rep["ranked_causes"]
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
              <b>Possible explanations (ranked)</b>
              <ul style="margin:6px 0 12px 0; padding-left:18px;">{ranked_html}</ul>

              <b>Checks to distinguish between causes</b>
              <ul style="margin:6px 0 12px 0; padding-left:18px;">{checks_html}</ul>

              <b>Immediate actions</b>
              <ul style="margin:6px 0 12px 0; padding-left:18px;">{actions_html}</ul>

              <b>Plant-specific natural treatment &amp; prevention</b>
              <div style="margin-top:4px; font-size:0.92rem;">{rep['plant_specific_treatment']}</div>
            </div>

            <div class="tt-card-brown">
              <b>Follow-up care checklist &amp; when to ask an expert</b>
              <ul style="margin:6px 0 10px 0; padding-left:18px;">{plan_html}</ul>
              <div style="font-size:0.88rem;"><b>When to seek help from a local gardening expert:</b> {rep['when_to_ask_expert']}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        plan_start = st.date_input("Start date for care plan reminders", value=date.today(), key="pd_cal_start")
        if st.button("Add follow-up care steps to My Garden Calendar", type="primary", use_container_width=True):
            for p in rep["follow_up_plan"]:
                d_target = plan_start + timedelta(days=p["day_offset"])
                st.session_state.custom_reminders.append(
                    {
                        "date": d_target.isoformat(),
                        "plant_label": f"{pl['emoji']} {pl['name']}",
                        "plant_id": pl["id"],
                        "title": p["title"],
                        "detail": p["detail"],
                        "tag": f"Plant Doctor ({p['when']})",
                    }
                )
            st.success(f"Added {len(rep['follow_up_plan'])} care steps for {pl['name']} to your calendar!")

        st.markdown("### Relevant video tutorial")
        st.caption(rep["video_title"])
        st.video(rep["video_url"])

        st.markdown("### Did the plant improve?")
        outcome_choice = st.radio(
            "Record outcome later:",
            ["Improved — new leaves/growth look healthier", "Partially improved — still monitoring", "Not improved — needs closer look"],
            key="pd_out_radio",
        )
        if st.button("Save outcome note"):
            st.session_state.pd_outcomes.append(
                {"date": date.today().isoformat(), "plant": f"{pl['emoji']} {pl['name']}", "status": outcome_choice}
            )
            st.success("Outcome saved.")
        for o in reversed(st.session_state.pd_outcomes[-4:]):
            st.caption(f"• {o['date']} · {o['plant']}: {o['status']}")
