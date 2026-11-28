"""
TerraTwin — Growing a Greener Tomorrow
Main Streamlit Application with 4 fixed bottom tabs:
1. Today (Daily checklist, gentle encouragement, calendar history/upcoming)
2. Compost (Simple material picker, recipe calculator, 21-day calendar, optional charts, troubleshooter)
3. Plants (50 verified vegetables, fruits & flowers with full lifecycle care)
4. More (Fix my compost, Gardening guide, How TerraTwin works, Saved plants, Downloads, Settings, About)
"""

from datetime import date, datetime, timedelta
from typing import Dict, List
import matplotlib.pyplot as plt
import streamlit as st

from compost_engine import (
    MATERIALS,
    TROUBLESHOOTER_GUIDE,
    analyze_mix,
    simulate_compost_21d,
    simulation_to_csv,
)
from plants_db import PLANTS_DB, get_plants_by_category
from ui_components import (
    get_logo_svg,
    inject_terratwin_css,
    render_bottom_nav,
    render_brand_header,
)

st.set_page_config(
    page_title="TerraTwin — Growing a Greener Tomorrow",
    page_icon="🌱",
    layout="centered",
    initial_sidebar_state="collapsed",
)

inject_terratwin_css()


def _init_state() -> None:
    if "active_tab" not in st.session_state:
        st.session_state.active_tab = "Today"
    if "selected_materials" not in st.session_state:
        st.session_state.selected_materials = {
            "Kitchen scraps": 10.0,
            "Dry leaves": 8.0,
            "Soiled cardboard": 4.0,
        }
    if "ambient_temp" not in st.session_state:
        st.session_state.ambient_temp = 28.0
    if "pile_start_date" not in st.session_state:
        st.session_state.pile_start_date = date.today()
    if "observed_reading" not in st.session_state:
        st.session_state.observed_reading = None
    if "saved_plants" not in st.session_state:
        # Start with 2 friendly starter plants so Today feels alive right away
        st.session_state.saved_plants = {
            "tomato": date.today().isoformat(),
            "marigold": date.today().isoformat(),
        }
    if "selected_plant_id" not in st.session_state:
        st.session_state.selected_plant_id = None
    if "completed_tasks" not in st.session_state:
        st.session_state.completed_tasks = set()
    if "selected_calendar_date" not in st.session_state:
        st.session_state.selected_calendar_date = date.today()
    if "more_section" not in st.session_state:
        st.session_state.more_section = "Menu"


_init_state()


def _get_tasks_for_date(target_date: date, sim, mix) -> List[Dict]:
    """Generates real, date-linked gardening and composting tasks."""
    tasks: List[Dict] = []
    plant_lookup = {p["id"]: p for p in PLANTS_DB}

    # 1. Compost tasks derived from pile start date + 21-day simulation calendar
    if mix.total_kg > 0.1:
        pile_day = (target_date - st.session_state.pile_start_date).days + 1
        if 1 <= pile_day <= 21:
            for ev in sim.calendar_events:
                if ev["day"] == pile_day:
                    tasks.append(
                        {
                            "id": f"compost_{target_date.isoformat()}_{ev['day']}_{ev['title']}",
                            "icon": "♻️",
                            "title": f"Compost Day {pile_day}: {ev['title']}",
                            "detail": ev["detail"],
                            "category": "Compost",
                        }
                    )
            if pile_day not in [e["day"] for e in sim.calendar_events] and pile_day in (4, 8, 14, 18):
                tasks.append(
                    {
                        "id": f"compost_check_{target_date.isoformat()}",
                        "icon": "🌡️",
                        "title": f"Compost Day {pile_day}: Quick sponge & warmth check",
                        "detail": "Touch the middle—it should feel warm and as damp as a wrung-out sponge.",
                        "category": "Compost",
                    }
                )

    # 2. Plant care tasks derived from each saved plant's planting date
    for pid, planted_iso in st.session_state.saved_plants.items():
        plant = plant_lookup.get(pid)
        if not plant:
            continue
        planted_date = date.fromisoformat(planted_iso)
        age_days = (target_date - planted_date).days
        if age_days < 0:
            continue

        if age_days == 0:
            tasks.append(
                {
                    "id": f"plant_prep_{pid}_{target_date.isoformat()}",
                    "icon": plant["emoji"],
                    "title": f"Prepare soil & plant {plant['name']}",
                    "detail": plant["before_planting"]["planting"],
                    "category": "Garden",
                }
            )
        else:
            # Gentle watering check every 2 days
            if age_days % 2 == 1:
                tasks.append(
                    {
                        "id": f"plant_water_{pid}_{target_date.isoformat()}",
                        "icon": "💧",
                        "title": f"Check whether {plant['name']} needs water",
                        "detail": plant["while_growing"]["watering"],
                        "category": "Garden",
                    }
                )
            # Natural compost feeding every 21 days
            if age_days % 21 == 0:
                tasks.append(
                    {
                        "id": f"plant_feed_{pid}_{target_date.isoformat()}",
                        "icon": "🌱",
                        "title": f"Feed {plant['name']} naturally",
                        "detail": plant["while_growing"]["feeding"],
                        "category": "Garden",
                    }
                )
            # Tidy dry leaves every 7 days
            if age_days % 7 == 0:
                tasks.append(
                    {
                        "id": f"plant_tidy_{pid}_{target_date.isoformat()}",
                        "icon": "✂️",
                        "title": f"Remove dry leaves from {plant['name']}",
                        "detail": "Pinch off yellow lower leaves so air flows freely around stems.",
                        "category": "Garden",
                    }
                )

    return tasks


# Compute current compost analysis & 21-day simulation once per run
current_mix = analyze_mix(st.session_state.selected_materials)
current_sim = simulate_compost_21d(
    mix=current_mix,
    ambient_temp_c=st.session_state.ambient_temp,
    enable_smart_turning=True,
    observed_reading=st.session_state.observed_reading,
)


# ==================== TAB 1: TODAY ====================
def render_today_tab() -> None:
    hour = datetime.now().hour
    greeting = "Good morning, gardener" if hour < 12 else ("Good afternoon, gardener" if hour < 17 else "Good evening, gardener")
    today_dt = date.today()
    render_brand_header(
        greeting=greeting,
        date_label=today_dt.strftime("%A, %d %B %Y"),
        completed_count=len(st.session_state.completed_tasks),
    )

    st.markdown("### Your garden today")

    today_tasks = _get_tasks_for_date(today_dt, current_sim, current_mix)

    if not today_tasks:
        st.markdown(
            """
            <div class="tt-card">
              <div style="font-weight:600; margin-bottom:4px;">All quiet in the garden today 🌿</div>
              <div class="tt-muted">No urgent watering or compost turns due right now. Enjoy your plants or add new ones in the Plants tab.</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    else:
        for task in today_tasks:
            done = task["id"] in st.session_state.completed_tasks
            col_check, col_body = st.columns([1, 6])
            with col_check:
                btn_label = "✅" if done else "⭕"
                if st.button(btn_label, key=f"chk_{task['id']}", help="Tap to mark complete"):
                    if done:
                        st.session_state.completed_tasks.remove(task["id"])
                    else:
                        st.session_state.completed_tasks.add(task["id"])
                    st.rerun()
            with col_body:
                style_title = "text-decoration:line-through; color:#5A6B61;" if done else "color:#1B3B2B; font-weight:600;"
                st.markdown(
                    f"""
                    <div class="tt-card" style="margin-bottom:8px; padding:12px 15px;">
                      <div style="{style_title}">{task['icon']} {task['title']}</div>
                      <div class="tt-muted" style="margin-top:3px;">{task['detail']}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

    # Next upcoming activity
    upcoming_found = None
    for offset in range(1, 8):
        future_dt = today_dt + timedelta(days=offset)
        future_tasks = _get_tasks_for_date(future_dt, current_sim, current_mix)
        if future_tasks:
            upcoming_found = (future_dt, future_tasks[0])
            break

    if upcoming_found:
        f_dt, f_task = upcoming_found
        day_word = "Tomorrow" if (f_dt - today_dt).days == 1 else f_dt.strftime("%a, %d %b")
        st.markdown(
            f"""
            <div class="tt-card-sage">
              <span class="tt-pill">Next up · {day_word}</span>
              <div style="font-weight:600; margin-top:6px;">{f_task['icon']} {f_task['title']}</div>
              <div class="tt-muted">{f_task['detail']}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    # Small garden progress card
    done_today = sum(1 for t in today_tasks if t["id"] in st.session_state.completed_tasks)
    st.markdown(
        f"""
        <div class="tt-card" style="display:flex; justify-content:space-between; align-items:center;">
          <div>
            <div style="font-weight:600;">Garden snapshot</div>
            <div class="tt-muted">{len(st.session_state.saved_plants)} plants growing · {done_today}/{len(today_tasks)} tasks done today</div>
          </div>
          <div style="font-weight:700; color:#4A7C59; font-size:1.05rem;">
            {current_mix.total_kg:.0f} kg pile
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Calendar preview (previous and upcoming dates)
    with st.expander("📅 Garden & Compost Calendar (View other days)", expanded=False):
        picked_date = st.date_input(
            "Choose a date to check tasks",
            value=st.session_state.selected_calendar_date,
            key="cal_date_picker",
        )
        st.session_state.selected_calendar_date = picked_date
        cal_tasks = _get_tasks_for_date(picked_date, current_sim, current_mix)
        st.caption(f"Schedule for {picked_date.strftime('%A, %d %B %Y')}")
        if not cal_tasks:
            st.info("No scheduled tasks on this date.")
        else:
            for ct in cal_tasks:
                st.markdown(f"- **{ct['icon']} {ct['title']}** — {ct['detail']}")


# ==================== TAB 2: COMPOST ====================
def render_compost_tab() -> None:
    st.markdown("## ♻️ Compost")
    st.markdown('<div class="tt-muted" style="margin-bottom:12px;">Turn kitchen scraps, soiled cardboard, and dry leaves into rich garden soil.</div>', unsafe_allow_html=True)

    # A. What do you have? (Selectable material cards + clean number inputs, no sliders)
    st.markdown("### A. What do you have?")
    mat_names = list(MATERIALS.keys())
    for row_start in range(0, len(mat_names), 2):
        cols = st.columns(2)
        for idx, m_name in enumerate(mat_names[row_start : row_start + 2]):
            info = MATERIALS[m_name]
            is_selected = m_name in st.session_state.selected_materials
            with cols[idx]:
                label = f"{'✓ ' if is_selected else ''}{info['icon']} {m_name}"
                if st.button(label, key=f"mat_toggle_{m_name}", use_container_width=True, type="primary" if is_selected else "secondary"):
                    if is_selected:
                        del st.session_state.selected_materials[m_name]
                    else:
                        st.session_state.selected_materials[m_name] = 4.0
                    st.rerun()

    if st.session_state.selected_materials:
        st.markdown("**Enter weights (kg):**")
        qty_cols = st.columns(2)
        for idx, (m_name, cur_val) in enumerate(list(st.session_state.selected_materials.items())):
            with qty_cols[idx % 2]:
                new_val = st.number_input(
                    f"{MATERIALS[m_name]['icon']} {m_name} (kg)",
                    min_value=0.0,
                    max_value=500.0,
                    value=float(cur_val),
                    step=1.0,
                    key=f"qty_{m_name}",
                )
                st.session_state.selected_materials[m_name] = new_val
                st.caption(f"{MATERIALS[m_name]['type']} · {MATERIALS[m_name]['hint']}")

    # Recompute after input changes
    mix = analyze_mix(st.session_state.selected_materials)
    sim = simulate_compost_21d(
        mix=mix,
        ambient_temp_c=st.session_state.ambient_temp,
        enable_smart_turning=True,
        observed_reading=st.session_state.observed_reading,
    )

    # B. Make my mix
    st.markdown("### B. Make my mix")
    card_cls = "tt-card-sage" if mix.status_tone == "good" else ("tt-card-amber" if mix.status_tone == "alert" else "tt-card")
    advice_html = "".join(f"<li style='margin-bottom:4px;'>{line}</li>" for line in mix.plain_advice)
    st.markdown(
        f"""
        <div class="{card_cls}">
          <div style="font-weight:700; font-size:1.05rem; margin-bottom:4px;">{mix.status_label}</div>
          <div class="tt-muted" style="margin-bottom:8px;">
            Total batch: <b>{mix.total_kg:.1f} kg</b> · Moisture: <b>{mix.moisture_pct:.0f}%</b> (ideal 48–62%) · Wet & dry balance: <b>{mix.cn_ratio:.0f}:1</b>
          </div>
          <ul style="padding-left:18px; margin:0; font-size:0.9rem;">{advice_html}</ul>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if mix.status_tone != "good" and mix.total_kg > 0.1:
        if st.button("✨ Apply recommended balanced mix", use_container_width=True):
            st.session_state.selected_materials = {k: v for k, v in mix.recommended_weights.items() if v > 0}
            st.rerun()

    # C. My compost pile
    st.markdown("### C. My compost pile")
    pile_day = max(1, min(21, (date.today() - st.session_state.pile_start_date).days + 1))
    day_idx = pile_day - 1
    cur_temp = float(sim.core_temp_c[day_idx]) if mix.total_kg > 0.1 else st.session_state.ambient_temp
    stage_name = "Hot composting stage" if cur_temp >= 50.0 else ("Active warming stage" if cur_temp >= 36.0 else "Starting / curing stage")
    next_turns = [d for d in sim.turning_days if d >= pile_day]
    next_turn_label = f"Day {next_turns[0]} ({(st.session_state.pile_start_date + timedelta(days=next_turns[0] - 1)).strftime('%d %b')})" if next_turns else "No turn needed soon"
    moisture_note = "Feels just right (damp sponge)" if 48 <= mix.moisture_pct <= 62 else ("Too wet — add dry leaves" if mix.moisture_pct > 62 else "Too dry — sprinkle water")

    st.markdown(
        f"""
        <div class="tt-card">
          <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:8px;">
            <span class="tt-pill">{stage_name}</span>
            <span style="font-weight:700;">Day {pile_day} of 21</span>
          </div>
          <div style="display:grid; grid-template-columns:1fr 1fr; gap:8px; font-size:0.9rem;">
            <div><b>Next turn:</b><br><span class="tt-muted">{next_turn_label}</span></div>
            <div><b>Warmth status:</b><br><span class="tt-muted">~{cur_temp:.0f} °C estimated center</span></div>
            <div><b>Moisture check:</b><br><span class="tt-muted">{moisture_note}</span></div>
            <div><b>Airflow check:</b><br><span class="tt-muted">{"Good air" if sim.low_air_days_count <= 2 else "Turn on time for air"}</span></div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Optional thermometer calibration
    with st.expander("🌡️ Have a thermometer? Update with a real reading", expanded=False):
        c1, c2 = st.columns(2)
        with c1:
            obs_d = st.number_input("Pile day checked", min_value=1, max_value=20, value=3, step=1)
        with c2:
            obs_t = st.number_input("Center temperature (°C)", min_value=10.0, max_value=75.0, value=52.0, step=0.5)
        b1, b2 = st.columns(2)
        with b1:
            if st.button("Update forecast", use_container_width=True):
                st.session_state.observed_reading = (int(obs_d), float(obs_t))
                st.rerun()
        with b2:
            if st.button("Reset reading", use_container_width=True):
                st.session_state.observed_reading = None
                st.rerun()
        if st.session_state.observed_reading:
            st.caption(sim.calibration_note)

    # D. 21-day compost calendar
    st.markdown("### D. 21-day compost calendar")
    for ev in sim.calendar_events:
        ev_date = st.session_state.pile_start_date + timedelta(days=ev["day"] - 1)
        st.markdown(
            f"""
            <div class="tt-card" style="padding:12px 16px; margin-bottom:8px;">
              <div style="display:flex; justify-content:space-between;">
                <b>Day {ev['day']} · {ev['title']}</b>
                <span class="tt-pill">{ev_date.strftime('%d %b')}</span>
              </div>
              <div class="tt-muted" style="margin-top:4px;">{ev['detail']}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    # E. Advanced details (hidden unless user expands)
    with st.expander("📊 Advanced details (Optional charts, comparison & CSV)", expanded=False):
        st.caption("These charts come from our 21-day heat and oxygen simulation. Real outdoor piles vary with weather and turning.")

        # Chart 1: Temperature
        fig1, ax1 = plt.subplots(figsize=(6.2, 2.7))
        ax1.plot(sim.days, sim.core_temp_c, color="#1B3B2B", linewidth=2.2, label="Center temp (°C)")
        ax1.axhline(55.0, color="#C97A40", linestyle="--", linewidth=1.3, label="55 °C hot composting target")
        ax1.set_xlabel("Day")
        ax1.set_ylabel("°C")
        ax1.set_title("21-Day Pile Center Warmth")
        ax1.grid(alpha=0.25)
        ax1.legend(frameon=False, fontsize=8)
        st.pyplot(fig1)
        plt.close(fig1)

        # Chart 2: Oxygen
        fig2, ax2 = plt.subplots(figsize=(6.2, 2.5))
        ax2.plot(sim.days, sim.min_oxygen_pct, color="#4A7C59", linewidth=2.2, label="Lowest center air (% O₂)")
        ax2.axhline(10.0, color="#C97A40", linestyle="--", linewidth=1.3, label="10% fresh-air threshold")
        ax2.set_xlabel("Day")
        ax2.set_ylabel("Oxygen %")
        ax2.set_title("21-Day Pile Air Levels")
        ax2.grid(alpha=0.25)
        ax2.legend(frameon=False, fontsize=8)
        st.pyplot(fig2)
        plt.close(fig2)

        # Before-and-after comparison (Unturned vs Smart Turning)
        unturned_sim = simulate_compost_21d(mix=mix, ambient_temp_c=st.session_state.ambient_temp, enable_smart_turning=False)
        st.markdown("**Comparison: Unturned pile vs. TerraTwin turning plan**")
        comp_c1, comp_c2 = st.columns(2)
        with comp_c1:
            st.metric("Low-air days (Unturned)", f"{unturned_sim.low_air_days_count} days")
        with comp_c2:
            st.metric("Low-air days (With turns)", f"{sim.low_air_days_count} days")

        st.markdown("**Model boundaries & assumptions:**")
        for a in sim.assumptions:
            st.markdown(f"- {a}")

        csv_text = simulation_to_csv(mix, sim)
        st.download_button(
            "⬇️ Download 21-day compost plan (CSV)",
            data=csv_text,
            file_name="terratwin_compost_plan.csv",
            mime="text/csv",
            use_container_width=True,
        )

    # F. Troubleshooter
    st.markdown("### F. Fix a compost problem")
    issue = st.selectbox("What is happening with your pile?", list(TROUBLESHOOTER_GUIDE.keys()))
    guide = TROUBLESHOOTER_GUIDE[issue]
    fixes_html = "".join(f"<li>{fx}</li>" for fx in guide["fixes"])
    st.markdown(
        f"""
        <div class="tt-card-amber">
          <div style="font-weight:700;">{guide['icon']} {issue}</div>
          <div class="tt-muted" style="margin:4px 0 8px 0;"><b>Why:</b> {guide['why']}</div>
          <ul style="padding-left:18px; margin:0 0 8px 0; font-size:0.9rem;">{fixes_html}</ul>
          <div class="tt-muted" style="font-size:0.82rem;"><b>When to check further:</b> {guide['when_to_check_more']}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


# ==================== TAB 3: PLANTS ====================
def render_plants_tab() -> None:
    st.markdown("## 🌿 50 Plants Library")

    # If a plant profile is currently open, show its complete 4-stage guide
    if st.session_state.selected_plant_id:
        plant = next((p for p in PLANTS_DB if p["id"] == st.session_state.selected_plant_id), None)
        if plant:
            if st.button("← Back to all plants"):
                st.session_state.selected_plant_id = None
                st.rerun()

            is_saved = plant["id"] in st.session_state.saved_plants
            st.markdown(
                f"""
                <div class="tt-card-sage">
                  <div style="font-size:2.2rem;">{plant['emoji']}</div>
                  <h3 style="margin:4px 0;">{plant['name']}</h3>
                  <span class="tt-pill">{plant['category']}</span>
                  <span class="tt-pill">{plant['days_to_ready']}</span>
                  <div class="tt-muted" style="margin-top:8px;">{plant['tagline']}</div>
                  <div class="tt-muted" style="margin-top:6px;"><b>Season & climate:</b> {plant['season']} · {plant['climate']}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

            if is_saved:
                if st.button("✅ Growing in your garden (Tap to remove)", use_container_width=True):
                    del st.session_state.saved_plants[plant["id"]]
                    st.rerun()
            else:
                if st.button("➕ Add to my garden", type="primary", use_container_width=True):
                    st.session_state.saved_plants[plant["id"]] = date.today().isoformat()
                    st.rerun()

            st.markdown(
                f"""
                <div class="tt-card">
                  <div style="font-weight:700; margin-bottom:6px;">1. Before planting</div>
                  <div class="tt-muted"><b>Soil:</b> {plant['before_planting']['soil']}</div>
                  <div class="tt-muted" style="margin-top:4px;"><b>Compost:</b> {plant['before_planting']['compost']}</div>
                  <div class="tt-muted" style="margin-top:4px;"><b>How to plant:</b> {plant['before_planting']['planting']}</div>
                </div>

                <div class="tt-card">
                  <div style="font-weight:700; margin-bottom:6px;">2. While growing</div>
                  <div class="tt-muted"><b>Watering:</b> {plant['while_growing']['watering']}</div>
                  <div class="tt-muted" style="margin-top:4px;"><b>Natural feeding:</b> {plant['while_growing']['feeding']}</div>
                  <div class="tt-muted" style="margin-top:4px;"><b>Sunlight:</b> {plant['while_growing']['sunlight']}</div>
                  <div class="tt-muted" style="margin-top:4px;"><b>Watch out for:</b> {plant['while_growing']['problems']}</div>
                </div>

                <div class="tt-card">
                  <div style="font-weight:700; margin-bottom:6px;">3. Harvest or bloom</div>
                  <div class="tt-muted"><b>Ready signs:</b> {plant['harvest_or_bloom']['signs']}</div>
                  <div class="tt-muted" style="margin-top:4px;"><b>How to harvest/enjoy:</b> {plant['harvest_or_bloom']['how_to']}</div>
                  <div class="tt-muted" style="margin-top:4px;"><b>Typical timing:</b> {plant['harvest_or_bloom']['timing']}</div>
                </div>

                <div class="tt-card">
                  <div style="font-weight:700; margin-bottom:6px;">4. After growth</div>
                  <div class="tt-muted"><b>Storage / pruning:</b> {plant['after_growth']['care_storage']}</div>
                  <div class="tt-muted" style="margin-top:4px;"><b>Soil refresh:</b> {plant['after_growth']['soil_refresh']}</div>
                  <div class="tt-muted" style="margin-top:4px;"><b>What to grow next:</b> {plant['after_growth']['grow_next']}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            return

    # Search + Category pills
    search_q = st.text_input("🔍 Search 50 vegetables, fruits, or flowers", placeholder="Try Tomato, Mango, Marigold, Spinach...")
    cat_cols = st.columns(4)
    if "plant_cat" not in st.session_state:
        st.session_state.plant_cat = "All"

    cat_options = [
        ("All", "All (50)"),
        ("Vegetables", "Veggies (18)"),
        ("Fruits", "Fruits (14)"),
        ("Flowers", "Flowers (18)"),
    ]
    for col, (c_key, c_label) in zip(cat_cols, cat_options):
        with col:
            if st.button(c_label, key=f"cat_{c_key}", use_container_width=True, type="primary" if st.session_state.plant_cat == c_key else "secondary"):
                st.session_state.plant_cat = c_key
                st.rerun()

    filtered = get_plants_by_category(st.session_state.plant_cat, search_q)
    st.caption(f"Showing {len(filtered)} plants")

    for row_i in range(0, len(filtered), 2):
        cols = st.columns(2)
        for j, p in enumerate(filtered[row_i : row_i + 2]):
            with cols[j]:
                saved_badge = " · ✅ Growing" if p["id"] in st.session_state.saved_plants else ""
                st.markdown(
                    f"""
                    <div class="tt-card" style="min-height:142px; margin-bottom:6px;">
                      <div style="font-size:1.6rem;">{p['emoji']}</div>
                      <div style="font-weight:700; margin-top:4px;">{p['name']}</div>
                      <div style="font-size:0.75rem; color:#4A7C59; font-weight:600;">{p['category']}{saved_badge}</div>
                      <div class="tt-muted" style="font-size:0.82rem; margin-top:4px;">{p['tagline']}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
                if st.button(f"Open {p['name']}", key=f"open_{p['id']}", use_container_width=True):
                    st.session_state.selected_plant_id = p["id"]
                    st.rerun()


# ==================== TAB 4: MORE ====================
def render_more_tab() -> None:
    st.markdown("## ✨ More")

    menu_items = [
        ("Menu", "All Tools"),
        ("FixCompost", "🛠️ Fix my compost"),
        ("Guide", "📖 Natural gardening guide"),
        ("HowItWorks", "🔬 How TerraTwin works & self-test"),
        ("SavedPlants", "🪴 Saved plants"),
        ("Downloads", "⬇️ Download my plans"),
        ("Settings", "⚙️ Settings"),
        ("About", "🌱 About TerraTwin"),
    ]

    selected_label = st.selectbox(
        "Choose a section",
        [m[1] for m in menu_items],
        index=[m[0] for m in menu_items].index(st.session_state.more_section),
    )
    st.session_state.more_section = next(m[0] for m in menu_items if m[1] == selected_label)
    sec = st.session_state.more_section

    if sec in ("Menu", "FixCompost"):
        st.markdown("### 🛠️ Fix my compost")
        for title, info in TROUBLESHOOTER_GUIDE.items():
            st.markdown(
                f"""
                <div class="tt-card">
                  <b>{info['icon']} {title}</b>
                  <div class="tt-muted" style="margin-top:4px;">{info['fixes'][0]} {info['fixes'][1]}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    if sec in ("Menu", "Guide"):
        st.markdown("### 📖 Simple Natural Gardening Rules")
        st.markdown(
            """
            <div class="tt-card">
              <ul style="padding-left:18px; margin:0; line-height:1.6;">
                <li><b>Finger-knuckle water test:</b> Push your finger 2–3 cm into soil. Water only if it feels dry inside.</li>
                <li><b>Finished compost first:</b> Mature, dark, earthy compost is your safest all-purpose plant food.</li>
                <li><b>Honest note on home remedies:</b> Crushed eggshells break down very slowly over months, and banana peel water gives only mild potassium—always pair them with real compost.</li>
                <li><b>Rotate crops after harvest:</b> Follow heavy fruiting plants (like Tomato) with soil builders (like Beans or Peas).</li>
              </ul>
            </div>
            """,
            unsafe_allow_html=True,
        )

    if sec in ("Menu", "HowItWorks"):
        st.markdown("### 🔬 How TerraTwin Works")
        st.markdown(
            """
            <div class="tt-card">
              <div class="tt-muted">
                Behind the simple cards, TerraTwin calculates the wet-and-dry carbon-to-nitrogen ratio and moisture percentage of your materials, then simulates 21 days of vertical heat and oxygen flow across 10 pile layers.
              </div>
              <div class="tt-muted" style="margin-top:8px;">
                <b>Important boundary:</b> Simulated center temperatures are helpful estimates, not proof that every part of an outdoor pile killed all germs or weed seeds. Always check that finished compost looks dark and smells earthy before using on seedlings.
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if st.button("🧪 Run built-in physics & database verification check"):
            from test_terratwin import run_all_checks
            ok, report = run_all_checks()
            if ok:
                st.success(report)
            else:
                st.error(report)

    if sec in ("Menu", "SavedPlants"):
        st.markdown("### 🪴 Saved Plants in Your Garden")
        plant_lookup = {p["id"]: p for p in PLANTS_DB}
        if not st.session_state.saved_plants:
            st.info("No plants added yet. Open the Plants tab to add your first crop!")
        else:
            for pid, p_date in list(st.session_state.saved_plants.items()):
                pl = plant_lookup.get(pid)
                if pl:
                    c1, c2 = st.columns([4, 1])
                    with c1:
                        st.markdown(f"**{pl['emoji']} {pl['name']}** — started `{p_date}`")
                    with c2:
                        if st.button("Remove", key=f"rm_more_{pid}"):
                            del st.session_state.saved_plants[pid]
                            st.rerun()

    if sec in ("Menu", "Downloads"):
        st.markdown("### ⬇️ Download My Plans")
        csv_data = simulation_to_csv(current_mix, current_sim)
        st.download_button(
            "Download 21-Day Compost Plan (CSV)",
            data=csv_data,
            file_name="terratwin_compost_plan.csv",
            mime="text/csv",
            use_container_width=True,
        )

    if sec in ("Menu", "Settings"):
        st.markdown("### ⚙️ Garden & Pile Settings")
        st.session_state.ambient_temp = st.number_input(
            "Local outdoor average temperature (°C)",
            min_value=5.0,
            max_value=45.0,
            value=float(st.session_state.ambient_temp),
            step=1.0,
        )
        st.session_state.pile_start_date = st.date_input(
            "Compost pile start date",
            value=st.session_state.pile_start_date,
        )
        st.caption("Browser note: Session data stays active while your browser tab is open; download your CSV anytime to keep a permanent copy.")

    if sec in ("Menu", "About"):
        st.markdown(
            f"""
            <div class="tt-card" style="text-align:center;">
              {get_logo_svg(52)}
              <h3 style="margin:8px 0 2px 0;">TerraTwin</h3>
              <div style="color:#4A7C59; font-weight:600; margin-bottom:8px;">Growing a Greener Tomorrow</div>
              <div class="tt-muted">
                A zero-cost, science-guided composting and 50-plant natural gardening companion built with open-source Python and Streamlit.
              </div>
            </div>
            """,
            unsafe_allow_html=True,
        )


# Render active tab + persistent bottom navigation bar
if st.session_state.active_tab == "Today":
    render_today_tab()
elif st.session_state.active_tab == "Compost":
    render_compost_tab()
elif st.session_state.active_tab == "Plants":
    render_plants_tab()
else:
    render_more_tab()

render_bottom_nav(st.session_state.active_tab)
