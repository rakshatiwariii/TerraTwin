"""
TerraTwin — Growing a Greener Tomorrow
Complete Application:
1. Checklist: Plant-specific spaced growth steps, daily watering check, what to worry about, problem & solution, add plant
2. Compost: Typable Available Organic Waste (kg), Recipe Pie Chart, Optional Day 3 & Day 7 thermometer check, Turned vs. Unturned 21-day simulation (no graphs)
3. Calendar: Per-day, per-plant calendar + Plant Doctor multi-day follow-up plans + "Did it improve?" check-in
4. Plant Doctor: Akinator-style adaptive quiz (7-10 questions) + optional photo clue + plant-specific report + YouTube tutorial + illustrated guide
5. Videos: Curated in-app YouTube tutorials
"""

from datetime import date, timedelta
from typing import Dict, List
import matplotlib.pyplot as plt
import streamlit as st

from compost_engine import MATERIALS, analyze_mix, simulate_compost_21d
from plant_doctor_db import (
    build_question_flow,
    diagnose_plant,
    get_current_stage_for_plant,
    get_plant_growth_stages,
)
from plants_db import PLANTS_DB

st.set_page_config(
    page_title="TerraTwin — Compost & Natural Garden",
    page_icon="🌿",
    layout="centered",
    initial_sidebar_state="collapsed",
)

# ==================== GREEN & BROWN CHIC THEME (DARK HIGH-CONTRAST TEXT) ====================
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Cormorant+Garamond:wght@600;700&family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap');

    :root {
        --bg-sand: #F3EFE6;
        --card-linen: #FBF9F5;
        --brown-bark: #3E2A1E;
        --brown-earth: #6B4C35;
        --green-forest: #1F4E37;
        --green-moss: #3B6E52;
        --green-tint: #E3ECE5;
        --brown-tint: #EAE0D5;
        --border-stone: #C8B9A6;
    }

    .stApp {
        background-color: var(--bg-sand) !important;
        color: var(--brown-bark) !important;
        font-family: 'Plus Jakarta Sans', sans-serif !important;
    }

    p, span, label, div, li, caption, .stMarkdown, .stCaption {
        color: var(--brown-bark) !important;
    }

    h1, h2, h3 {
        font-family: 'Cormorant Garamond', Georgia, serif !important;
        color: var(--green-forest) !important;
        font-weight: 700 !important;
    }

    .tt-box {
        background-color: var(--card-linen);
        border: 1px solid var(--border-stone);
        border-radius: 16px;
        padding: 15px 18px;
        margin-bottom: 12px;
        color: var(--brown-bark);
    }

    .tt-box-green {
        background-color: var(--green-tint);
        border: 1px solid #9BB8A6;
        border-radius: 16px;
        padding: 15px 18px;
        margin-bottom: 12px;
        color: var(--green-forest);
    }

    .tt-box-brown {
        background-color: var(--brown-tint);
        border: 1px solid #BFA992;
        border-radius: 16px;
        padding: 15px 18px;
        margin-bottom: 12px;
        color: var(--brown-bark);
    }

    .stButton > button {
        border-radius: 12px !important;
        border: 1px solid var(--brown-earth) !important;
        background-color: var(--card-linen) !important;
        color: var(--brown-bark) !important;
        font-weight: 600 !important;
    }

    .stButton > button[kind="primary"] {
        background-color: var(--green-forest) !important;
        color: #FBF9F5 !important;
        border: 1px solid var(--green-forest) !important;
    }

    input, textarea, select, [data-baseweb="input"] > div, [data-baseweb="select"] > div {
        background-color: #FFFFFF !important;
        color: var(--brown-bark) !important;
        border-color: var(--border-stone) !important;
        border-radius: 10px !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

TUTORIAL_VIDEOS = [
    {
        "title": "How to Start a Simple Home Compost Pile",
        "topic": "Composting",
        "url": "https://www.youtube.com/watch?v=egyNJ7xXE-Q",
        "note": "Layering wet kitchen scraps with dry browns and keeping steady airflow.",
    },
    {
        "title": "How to Water Plants Properly Without Overwatering",
        "topic": "Watering & Soil",
        "url": "https://www.youtube.com/watch?v=16Y7j8Z0l2I",
        "note": "Checking soil moisture properly for sunny terraces and container plants.",
    },
    {
        "title": "Natural Compost Feeding & Container Gardening Basics",
        "topic": "Natural Feeding",
        "url": "https://www.youtube.com/watch?v=d0x0v0v7x2M",
        "note": "Gentle organic feeding habits for vegetables, fruits, and flowers.",
    },
]


def _init_state() -> None:
    if "active_tab" not in st.session_state:
        st.session_state.active_tab = "Today"
    if "waste_kg" not in st.session_state:
        st.session_state.waste_kg = {
            "Kitchen scraps": 8.0,
            "Dry leaves": 6.0,
            "Soiled cardboard": 4.0,
        }
    if "my_plants" not in st.session_state:
        st.session_state.my_plants = [
            {"plant_id": "tomato", "start_date": date.today().isoformat()},
            {"plant_id": "marigold", "start_date": date.today().isoformat()},
        ]
    if "done_tasks" not in st.session_state:
        st.session_state.done_tasks = {}
    if "calendar_custom_tasks" not in st.session_state:
        st.session_state.calendar_custom_tasks = []
    if "doc_step" not in st.session_state:
        st.session_state.doc_step = 0
    if "doc_plant_id" not in st.session_state:
        st.session_state.doc_plant_id = "tomato"
    if "doc_answers" not in st.session_state:
        st.session_state.doc_answers = {}
    if "doc_report" not in st.session_state:
        st.session_state.doc_report = None
    if "recovery_logs" not in st.session_state:
        st.session_state.recovery_logs = []


_init_state()


def _daily_watering_check(plant: Dict, day_num: int) -> Dict[str, str]:
    return {
        "check": f"Touch soil 2–3 cm deep for {plant['name']} (Day {day_num}). {plant['while_growing']['watering']}",
        "worry_about": (
            "Even when watered daily, watch out for: (1) hot terrace/west sun drying small pots fast, "
            "(2) blocked drainage holes causing soggy roots, or (3) wet leaves overnight triggering leaf spots."
        ),
        "problem_solution": f"Common issue: {plant['while_growing']['problems']} Solution: {plant['while_growing']['feeding']}",
    }


def _get_tasks_for_day(target_date: date) -> List[Dict]:
    tasks: List[Dict] = []
    plant_map = {p["id"]: p for p in PLANTS_DB}

    for entry in st.session_state.my_plants:
        plant = plant_map.get(entry["plant_id"])
        if not plant:
            continue
        start_dt = date.fromisoformat(entry["start_date"])
        day_num = (target_date - start_dt).days + 1
        if day_num < 1:
            continue

        stage = get_current_stage_for_plant(plant, day_num)
        wcheck = _daily_watering_check(plant, day_num)
        tid = f"task_{plant['id']}_{target_date.isoformat()}_d{day_num}"
        tasks.append(
            {
                "id": tid,
                "date": target_date.isoformat(),
                "plant_name": plant["name"],
                "emoji": plant["emoji"],
                "day_num": day_num,
                "stage_label": stage["label"],
                "stage_focus": stage["focus"],
                "water_check": wcheck["check"],
                "worry_about": wcheck["worry_about"],
                "problem_solution": wcheck["problem_solution"],
                "feed_step": stage["feed"],
            }
        )

    for idx, ct in enumerate(st.session_state.calendar_custom_tasks):
        if ct["date"] == target_date.isoformat():
            tasks.append(
                {
                    "id": f"doc_plan_{idx}_{ct['date']}",
                    "date": ct["date"],
                    "plant_name": ct["plant_name"],
                    "emoji": "🩺",
                    "day_num": 0,
                    "stage_label": f"Plant Doctor Care Plan · {ct['step_label']}",
                    "stage_focus": ct["title"],
                    "water_check": ct["detail"],
                    "worry_about": "Record whether the plant improved on your Day +5 check-in.",
                    "problem_solution": ct["detail"],
                    "feed_step": "Follow gentle soil check before feeding.",
                }
            )

    return tasks


# ==================== TOP HEADER & NAVIGATION ====================
st.markdown(
    """
    <div class="tt-box-green" style="display:flex; justify-content:space-between; align-items:center;">
      <div>
        <div style="font-family:'Cormorant Garamond',serif; font-size:1.55rem; font-weight:700; color:#1F4E37;">
          🌿 TerraTwin
        </div>
        <div style="font-size:0.88rem; color:#1F4E37;">
          Adaptive Plant Doctor, plant-specific growth checklist, calendar &amp; compost planner
        </div>
      </div>
      <div style="font-size:0.82rem; font-weight:600; color:#3E2A1E;">
        50 Plants · Zero Cost
      </div>
    </div>
    """,
    unsafe_allow_html=True,
)

nav_cols = st.columns(5)
tab_defs = [
    ("Today", "🌱 Checklist"),
    ("Doctor", "🩺 Plant Doctor"),
    ("Compost", "♻️ Compost"),
    ("Calendar", "📅 Calendar"),
    ("Videos", "▶️ Videos"),
]
for col, (key, label) in zip(nav_cols, tab_defs):
    with col:
        if st.button(label, key=f"tab_{key}", use_container_width=True, type="primary" if st.session_state.active_tab == key else "secondary"):
            st.session_state.active_tab = key
            st.rerun()

active = st.session_state.active_tab


# ==================== 1. DAY-BY-DAY PLANT CHECKLIST (PLANT-SPECIFIC TIMELINES) ====================
if active == "Today":
    st.markdown("## Day-by-Day Plant Growth Checklist")
    st.caption("Each plant uses its own realistic growth timeline—fast leafy greens, fruiting vegetables, flowers, and fruit trees each follow their own schedule.")

    with st.expander("➕ Add a plant to your garden checklist & calendar", expanded=False):
        plant_choices = {f"{p['emoji']} {p['name']} ({p['category']} · {p['days_to_ready']})": p["id"] for p in PLANTS_DB}
        chosen_label = st.selectbox("Pick from 50 plants", list(plant_choices.keys()))
        chosen_start = st.date_input("Start / planting date", value=date.today())
        if st.button("Add Plant to Garden", type="primary", use_container_width=True):
            st.session_state.my_plants.append(
                {"plant_id": plant_choices[chosen_label], "start_date": chosen_start.isoformat()}
            )
            st.success(f"Added {chosen_label} starting {chosen_start.strftime('%d %b %Y')}!")
            st.rerun()

    # Show plant-specific full lifecycle roadmap for active plants
    with st.expander("🗺️ View full spaced growth roadmap for each of your plants", expanded=False):
        plant_map = {p["id"]: p for p in PLANTS_DB}
        for entry in st.session_state.my_plants:
            pl = plant_map.get(entry["plant_id"])
            if pl:
                stages_html = "".join(
                    f"<li><b>{s['label']}:</b> {s['focus']} <i>({s['feed']})</i></li>"
                    for s in get_plant_growth_stages(pl)
                )
                st.markdown(
                    f"""
                    <div class="tt-box-brown">
                      <b>{pl['emoji']} {pl['name']}</b> ({pl['days_to_ready']})
                      <ul style="margin:6px 0 0 0; padding-left:18px;">{stages_html}</ul>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

    picked_day = st.date_input("Select day to view checklist", value=date.today(), key="checklist_day")
    day_tasks = _get_tasks_for_day(picked_day)

    if not day_tasks:
        st.markdown('<div class="tt-box">No plant tasks on this date yet. Add a plant above or pick another date.</div>', unsafe_allow_html=True)
    else:
        for t in day_tasks:
            is_done = bool(st.session_state.done_tasks.get(t["id"], False))
            st.markdown(
                f"""
                <div class="tt-box">
                  <div style="font-weight:700; font-size:1.02rem; color:#1F4E37;">
                    {t['emoji']} {t['plant_name']} — {t['stage_label']}
                  </div>
                  <div style="margin-top:6px;"><b>Growth focus:</b> {t['stage_focus']}</div>
                  <div style="margin-top:4px;"><b>Daily watering check:</b> {t['water_check']}</div>
                  <div style="margin-top:4px;"><b>Anything to worry about?</b> {t['worry_about']}</div>
                  <div style="margin-top:4px;"><b>Natural feeding:</b> {t['feed_step']}</div>
                  <div style="margin-top:4px;"><b>Problem &amp; solution:</b> {t['problem_solution']}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            checked = st.checkbox(
                f"Completed task for {t['plant_name']} ({t['stage_label']})",
                value=is_done,
                key=f"chk_{t['id']}",
            )
            st.session_state.done_tasks[t["id"]] = checked


# ==================== 2. ADAPTIVE PLANT DOCTOR (AKINATOR FLOW + REPORT) ====================
elif active == "Doctor":
    st.markdown("## 🩺 TerraTwin Plant Doctor")
    st.caption("Answer a few adaptive questions—each answer narrows down what the next question asks, then generates a plant-specific care report.")

    symptom_selected = st.session_state.doc_answers.get("q_symptom")
    flow = build_question_flow(symptom_selected)
    total_q = len(flow)
    step = min(st.session_state.doc_step, total_q - 1)

    if st.session_state.doc_report is None:
        pct = int(((step + 1) / total_q) * 100)
        st.progress(pct / 100.0, text=f"Question {step + 1} of {total_q} ({pct}%)")

        cur_q = flow[step]
        st.markdown(f"<div class='tt-box-green'><b>{cur_q['text']}</b></div>", unsafe_allow_html=True)

        if cur_q["type"] == "plant_select":
            quick_picks = ["tomato", "rose", "marigold", "spinach"]
            plant_map = {p["id"]: p for p in PLANTS_DB}
            q_cols = st.columns(4)
            for col, pid in zip(q_cols, quick_picks):
                pl = plant_map[pid]
                with col:
                    if st.button(f"{pl['emoji']} {pl['name']}", key=f"qp_{pid}", use_container_width=True, type="primary" if st.session_state.doc_plant_id == pid else "secondary"):
                        st.session_state.doc_plant_id = pid
                        st.rerun()

            all_map = {f"{p['emoji']} {p['name']} ({p['category']})": p["id"] for p in PLANTS_DB}
            cur_pl = plant_map[st.session_state.doc_plant_id]
            cur_label = f"{cur_pl['emoji']} {cur_pl['name']} ({cur_pl['category']})"
            chosen_full = st.selectbox("Or choose from all 50 plants:", list(all_map.keys()), index=list(all_map.keys()).index(cur_label))
            st.session_state.doc_plant_id = all_map[chosen_full]
        else:
            opt_labels = list(cur_q["options"].keys())
            existing_val = st.session_state.doc_answers.get(cur_q["id"])
            default_idx = 0
            for i, lbl in enumerate(opt_labels):
                if cur_q["options"][lbl] == existing_val:
                    default_idx = i
                    break
            picked_lbl = st.radio("Choose the closest match:", opt_labels, index=default_idx, key=f"ans_{cur_q['id']}")
            st.session_state.doc_answers[cur_q["id"]] = cur_q["options"][picked_lbl]

        # Optional leaf/plant photo upload as an extra clue (not a confirmed diagnosis)
        with st.expander("📷 Optional: Attach a plant photo as a visual clue", expanded=False):
            uploaded_photo = st.file_uploader("Upload a leaf or plant photo (JPG/PNG)", type=["jpg", "jpeg", "png"])
            if uploaded_photo is not None:
                st.image(uploaded_photo, caption="Visual reference clue attached (used alongside your answers, not an automated diagnosis).", width=260)

        b_prev, b_next = st.columns(2)
        with b_prev:
            if step > 0:
                if st.button("← Back", use_container_width=True):
                    st.session_state.doc_step = step - 1
                    st.rerun()
        with b_next:
            if step < total_q - 1:
                if st.button("Next →", type="primary", use_container_width=True):
                    st.session_state.doc_step = step + 1
                    st.rerun()
            else:
                if st.button("Generate Plant Doctor Report", type="primary", use_container_width=True):
                    st.session_state.doc_report = diagnose_plant(st.session_state.doc_plant_id, st.session_state.doc_answers)
                    st.rerun()

    else:
        rep = st.session_state.doc_report
        pl = rep["plant"]

        if st.button("← Start a New Plant Doctor Check"):
            st.session_state.doc_report = None
            st.session_state.doc_step = 0
            st.session_state.doc_answers = {}
            st.rerun()

        st.markdown(
            f"""
            <div class="tt-box-green">
              <div style="font-size:1.3rem; font-weight:700; color:#1F4E37;">
                {pl['emoji']} {pl['name']} — Plant Doctor Report
              </div>
              <div style="font-weight:700; margin-top:4px;">Most likely match: {rep['headline']}</div>
              <div style="margin-top:6px;">{rep['summary']}</div>
              <div style="margin-top:6px;"><b>For {pl['name']} specifically:</b> {rep['plant_specific_note']}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        causes_html = "".join(f"<li>{c}</li>" for c in rep["possible_causes"])
        check_html = "".join(f"<li>{c}</li>" for c in rep["check_first"])
        today_html = "".join(f"<li>{c}</li>" for c in rep["do_today"])
        plan_html = "".join(
            f"<li><b>{'Today' if item['offset'] == 0 else f'After {item[\"offset\"]} days'}:</b> {item['title']} — {item['detail']}</li>"
            for item in rep["care_plan"]
        )
        guide_html = "".join(f"<li>{g}</li>" for g in rep["guide_steps"])

        st.markdown(
            f"""
            <div class="tt-box">
              <b>1. What might be happening?</b>
              <ul style="margin:4px 0 10px 0; padding-left:18px;">{causes_html}</ul>

              <b>2. What to check first</b>
              <ul style="margin:4px 0 10px 0; padding-left:18px;">{check_html}</ul>

              <b>3. What to do today</b>
              <ul style="margin:4px 0 10px 0; padding-left:18px;">{today_html}</ul>

              <b>4. Your follow-up care plan</b>
              <ul style="margin:4px 0 0 0; padding-left:18px;">{plan_html}</ul>
            </div>
            """,
            unsafe_allow_html=True,
        )

        start_plan_dt = st.date_input("Start date for this 5-day care plan:", value=date.today(), key="doc_plan_start")
        if st.button("📅 Add All Care Plan Steps (Today, +2d, +5d) to Calendar", type="primary", use_container_width=True):
            for item in rep["care_plan"]:
                task_dt = start_plan_dt + timedelta(days=item["offset"])
                st.session_state.calendar_custom_tasks.append(
                    {
                        "date": task_dt.isoformat(),
                        "plant_name": f"{pl['emoji']} {pl['name']}",
                        "step_label": "Today" if item["offset"] == 0 else f"Day +{item['offset']}",
                        "title": item["title"],
                        "detail": item["detail"],
                    }
                )
            st.success(f"Added 3 follow-up care steps for {pl['name']} to your calendar!")

        st.markdown(
            f"""
            <div class="tt-box-brown">
              <b>5. Learn how to fix it — Illustrated Step Guide</b>
              <ul style="margin:6px 0 0 0; padding-left:18px;">{guide_html}</ul>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.markdown(f"**Matched Video Tutorial:** {rep['video_title']}")
        st.video(rep["video_url"])

        # Return later to record whether the plant improved
        st.markdown("### 🔄 Follow-Up Check-In: Did your plant improve?")
        status_pick = st.radio(
            "Record progress for your garden log:",
            ["Much better — new growth looks healthy", "Slightly better — continuing care plan", "No change yet — need to re-check soil/light"],
            key="improve_radio",
        )
        if st.button("Save Progress Check-In", use_container_width=True):
            st.session_state.recovery_logs.append(
                {
                    "date": date.today().isoformat(),
                    "plant": f"{pl['emoji']} {pl['name']}",
                    "issue": rep["headline"],
                    "outcome": status_pick,
                }
            )
            st.success("Saved plant recovery update!")

        if st.session_state.recovery_logs:
            for log in reversed(st.session_state.recovery_logs[-5:]):
                st.caption(f"• {log['date']} — {log['plant']} ({log['issue']}): {log['outcome']}")


# ==================== 3. COMPOST, TYPABLE WASTE, PIE CHART & TURNED VS UNTURNED ====================
elif active == "Compost":
    st.markdown("## Compost Mix & 21-Day Pile")

    st.markdown("### Available Organic Waste (kg)")
    st.caption("Type numbers directly into any box below.")

    mat_list = list(MATERIALS.keys())
    cols = st.columns(2)
    for idx, m_name in enumerate(mat_list):
        cur_val = float(st.session_state.waste_kg.get(m_name, 0.0))
        with cols[idx % 2]:
            val = st.number_input(
                f"{MATERIALS[m_name]['icon']} {m_name} (kg)",
                min_value=0.0,
                max_value=500.0,
                value=cur_val,
                step=0.5,
                key=f"type_kg_{m_name}",
            )
            if val > 0:
                st.session_state.waste_kg[m_name] = val
            elif m_name in st.session_state.waste_kg:
                del st.session_state.waste_kg[m_name]

    mix = analyze_mix(st.session_state.waste_kg)
    advice_bullets = "".join(f"<li>{a}</li>" for a in mix.plain_advice)
    st.markdown(
        f"""
        <div class="tt-box-green">
          <b>Mix status: {mix.status_label}</b><br>
          Total weight: <b>{mix.total_kg:.1f} kg</b> · Moisture: <b>{mix.moisture_pct:.0f}%</b> · Wet/Dry ratio: <b>{mix.cn_ratio:.0f}:1</b>
          <ul style="margin:6px 0 0 0; padding-left:18px;">{advice_bullets}</ul>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown("### Mixing Recipe Pie Chart")
    pie_items = {k: v for k, v in mix.recommended_weights.items() if v > 0}
    if pie_items:
        fig, ax = plt.subplots(figsize=(5.5, 3.6))
        fig.patch.set_facecolor("#FBF9F5")
        ax.set_facecolor("#FBF9F5")
        palette = ["#1F4E37", "#3E2A1E", "#6B4C35", "#5C836B", "#9A7B5B", "#2D6A4F", "#8C6D46", "#A3B8A8"]
        ax.pie(
            list(pie_items.values()),
            labels=[f"{k} ({v:.1f} kg)" for k, v in pie_items.items()],
            autopct="%1.0f%%",
            startangle=140,
            colors=palette[: len(pie_items)],
            textprops={"color": "#3E2A1E", "fontsize": 9},
        )
        ax.set_title("Recommended Mix by Weight", color="#1F4E37", fontsize=11, fontweight="bold")
        st.pyplot(fig)
        plt.close(fig)

    st.markdown("### Optional Thermometer Calibration (Easy Check)")
    st.caption("Optional: If you have a compost thermometer, type Day 3 and Day 7 center readings in °C.")
    c3, c7 = st.columns(2)
    with c3:
        d3_input = st.number_input("Enter Day 3 core reading (°C)", min_value=0.0, max_value=80.0, value=0.0, step=1.0, key="d3_in")
    with c7:
        d7_input = st.number_input("Enter Day 7 core reading (°C)", min_value=0.0, max_value=80.0, value=0.0, step=1.0, key="d7_in")

    obs_reading = (7, float(d7_input)) if d7_input > 0 else ((3, float(d3_input)) if d3_input > 0 else None)

    st.markdown("### 21-Day Pile Simulation: Turned vs. Unturned")
    sim_turned = simulate_compost_21d(mix=mix, ambient_temp_c=28.0, enable_smart_turning=True, observed_reading=obs_reading)
    sim_unturned = simulate_compost_21d(mix=mix, ambient_temp_c=28.0, enable_smart_turning=False, observed_reading=obs_reading)

    col_t, col_u = st.columns(2)
    with col_t:
        st.markdown(
            f"""
            <div class="tt-box-green">
              <b>Turned Pile (With Air Breaks)</b><br>
              • Peak center warmth: <b>{sim_turned.core_temp_c.max():.0f} °C</b><br>
              • Warm days (55 °C+): <b>{sim_turned.hot_days_count} days</b><br>
              • Low-air days: <b>{sim_turned.low_air_days_count} days</b><br>
              • Suggested turn days: <b>{sim_turned.turning_days if sim_turned.turning_days else "None needed"}</b>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with col_u:
        st.markdown(
            f"""
            <div class="tt-box-brown">
              <b>Unturned Pile (No Mixing)</b><br>
              • Peak center warmth: <b>{sim_unturned.core_temp_c.max():.0f} °C</b><br>
              • Warm days (55 °C+): <b>{sim_unturned.hot_days_count} days</b><br>
              • Low-air days: <b>{sim_unturned.low_air_days_count} days</b><br>
              • Risk: <b>Higher chance of trapped air &amp; smell</b>
            </div>
            """,
            unsafe_allow_html=True,
        )


# ==================== 4. CALENDAR FOR EACH DAY & EACH PLANT ====================
elif active == "Calendar":
    st.markdown("## Plant & Care Calendar")

    filter_plant = st.selectbox(
        "Filter by plant (or All Plants)",
        ["All Plants"] + [f"{p['emoji']} {p['name']}" for p in PLANTS_DB],
    )
    cal_start = st.date_input("Start date of 14-day calendar view", value=date.today())

    for offset in range(14):
        d = cal_start + timedelta(days=offset)
        tasks_on_d = _get_tasks_for_day(d)
        if filter_plant != "All Plants":
            tasks_on_d = [t for t in tasks_on_d if f"{t['emoji']} {t['plant_name']}" == filter_plant or t["plant_name"] == filter_plant]

        lines_html = "".join(
            f"<li><b>{t['emoji']} {t['plant_name']}</b> ({t['stage_label']}): {t['stage_focus']}</li>"
            for t in tasks_on_d
        ) if tasks_on_d else "<li>Rest / no scheduled care item</li>"

        st.markdown(
            f"""
            <div class="tt-box">
              <div style="font-weight:700; color:#1F4E37;">{d.strftime('%a, %d %b %Y')}</div>
              <ul style="margin:6px 0 0 0; padding-left:18px;">{lines_html}</ul>
            </div>
            """,
            unsafe_allow_html=True,
        )


# ==================== 5. IN-APP YOUTUBE VIDEO TUTORIALS ====================
elif active == "Videos":
    st.markdown("## Video Tutorials in TerraTwin")
    st.caption("Watch helpful gardening and composting tutorials right inside the app.")

    for vid in TUTORIAL_VIDEOS:
        st.markdown(
            f"""
            <div class="tt-box">
              <div style="font-weight:700; color:#1F4E37;">{vid['title']}</div>
              <div style="font-size:0.85rem; margin-bottom:8px;">Topic: {vid['topic']} — {vid['note']}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.video(vid["url"])
