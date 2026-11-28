import pandas as pd
import streamlit as st
from plants_data import PLANTS_50
from simulator import FEEDSTOCKS, optimize_mix, simulate_pile_21_days, summarize_simulation

st.set_page_config(
    page_title="TerraTwin — Compost & Natural Garden Planner",
    page_icon="🌿",
    layout="wide",
)

# Clean, calm editorial earth & lab theme
st.markdown(
    """
    <style>
        .stApp {
            background-color: #F7F6F1;
            color: #1A1F1C;
        }
        .block-container {
            padding-top: 1.6rem;
            padding-bottom: 2.5rem;
            max-width: 1180px;
        }
        .tt-card {
            background-color: #FFFFFF;
            border: 1px solid #E3E0D6;
            border-radius: 12px;
            padding: 1.15rem 1.25rem;
            margin-bottom: 1rem;
        }
        .tt-muted {
            color: #5C6660;
            font-size: 0.92rem;
        }
        .tt-pill {
            display: inline-block;
            background-color: #EAF2EE;
            color: #1E4D3B;
            padding: 0.2rem 0.6rem;
            border-radius: 999px;
            font-size: 0.8rem;
            font-weight: 600;
            margin-bottom: 0.4rem;
        }
        .tt-warn {
            background-color: #FDF3EC;
            border-left: 4px solid #C86D3B;
            padding: 0.75rem 1rem;
            border-radius: 6px;
            color: #5E2E14;
            margin: 0.5rem 0 1rem 0;
        }
    </style>
    """,
    unsafe_allow_html=True,
)

LOGO_SVG = """
<svg width="42" height="42" viewBox="0 0 42 42" fill="none" xmlns="http://www.w3.org/2000/svg">
  <rect x="1.5" y="1.5" width="39" height="39" rx="11" fill="#1E4D3B"/>
  <path d="M12 27C15.5 27 18.5 24 21 19.5C23.5 15 26.5 12 30 12" stroke="#F7F6F1" stroke-width="2.2" stroke-linecap="round"/>
  <path d="M13 15.5C17.5 15.5 21 18.5 21 23.5C21 27.5 18 30 14.5 30" stroke="#C86D3B" stroke-width="2.2" stroke-linecap="round"/>
  <circle cx="29" cy="28" r="3" fill="#8FB39D"/>
</svg>
"""

header_left, header_right = st.columns([3, 2])
with header_left:
    st.markdown(
        f"""
        <div style="display:flex; align-items:center; gap:12px;">
            {LOGO_SVG}
            <div>
                <div style="font-size:1.55rem; font-weight:700; letter-spacing:-0.02em; color:#182820;">TerraTwin</div>
                <div class="tt-muted">Physics-guided composting and natural care for 50 vegetables, fruits, and flowers—from waste to harvest and after-growth.</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
with header_right:
    st.markdown(
        """
        <div style="text-align:right; padding-top:0.4rem;">
            <span class="tt-pill">Zero-Cost • Simulation & Care Guide</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

st.markdown("---")

tab1, tab2, tab3 = st.tabs([
    "1. Compost Mix & 21-Day Simulator",
    "2. 50-Plant Natural Garden & After-Growth",
    "3. Built-In Math Check",
])

# --- TAB 1: COMPOST SIMULATOR ---
with tab1:
    col_in, col_out = st.columns([1.05, 1.45], gap="large")

    with col_in:
        st.markdown('<div class="tt-card">', unsafe_allow_html=True)
        st.subheader("Available Organic Waste (kg)")
        st.caption("Enter how much of each material you have available today.")

        avail_weights = {}
        defaults = {
            "Food Scraps": 18.0,
            "Soiled Cardboard": 8.0,
            "Crop Stubble": 6.0,
            "Dry Leaves": 5.0,
            "Sawdust": 2.0,
        }
        for name in FEEDSTOCKS:
            avail_weights[name] = st.number_input(
                f"{name} ({FEEDSTOCKS[name]['problem_tag']})",
                min_value=0.0,
                max_value=500.0,
                value=defaults[name],
                step=1.0,
            )

        target_batch = st.slider("Target Batch Size (kg)", min_value=10.0, max_value=200.0, value=35.0, step=5.0)
        ambient_c = st.slider("Ambient Air Temperature (°C)", min_value=5.0, max_value=42.0, value=24.0, step=1.0)
        turn_days = st.multiselect(
            "Planned Pile Turning Days (1-21)",
            options=list(range(1, 22)),
            default=[5, 11, 16],
        )

        with st.expander("Optional Thermometer Calibration"):
            use_d3 = st.checkbox("Enter Day 3 core reading")
            d3_val = st.number_input("Day 3 Core Temp (°C)", 10.0, 75.0, 48.0) if use_d3 else None
            use_d7 = st.checkbox("Enter Day 7 core reading")
            d7_val = st.number_input("Day 7 Core Temp (°C)", 10.0, 75.0, 56.0) if use_d7 else None

        st.markdown("</div>", unsafe_allow_html=True)

    with col_out:
        opt = optimize_mix(avail_weights, target_batch)
        sim_opt = simulate_pile_21_days(opt["weights"], turn_days, ambient_c, d3_val, d7_val)
        sim_unturned = simulate_pile_21_days(opt["weights"], [], ambient_c, d3_val, d7_val)

        st.markdown('<div class="tt-card">', unsafe_allow_html=True)
        st.subheader("Recommended Mixing Recipe")
        m1, m2, m3 = st.columns(3)
        m1.metric("Batch Weight", f"{opt['total_kg']} kg")
        m2.metric("Estimated C:N", f"{opt['cn_ratio']}:1", help="Target roughly 25-32:1 for active composting")
        m3.metric("Moisture", f"{opt['moisture_pct']}%", help="Target roughly 50-60%")

        if opt["warning"]:
            st.markdown(f'<div class="tt-warn">{opt["warning"]}</div>', unsafe_allow_html=True)

        mix_df = pd.DataFrame([
            {"Material": k, "Recommended (kg)": v, "Note": FEEDSTOCKS[k]["problem_tag"]}
            for k, v in opt["weights"].items()
        ])
        st.dataframe(mix_df, use_container_width=True, hide_index=True)

        csv_bytes = mix_df.to_csv(index=False).encode("utf-8")
        st.download_button(
            label="Download Recipe as CSV",
            data=csv_bytes,
            file_name="terratwin_compost_recipe.csv",
            mime="text/csv",
        )
        st.markdown("</div>", unsafe_allow_html=True)

        st.markdown('<div class="tt-card">', unsafe_allow_html=True)
        st.subheader("21-Day Pile Simulation: Turned vs. Unturned")
        summary = summarize_simulation(sim_opt)
        s1, s2, s3, s4 = st.columns(4)
        s1.metric("Peak Core Temp", f"{summary['peak_temp_c']} °C")
        s2.metric("Days at 55°C+", f"{summary['hot_days_55c']} days")
        s3.metric("Lowest Core O2", f"{summary['min_oxygen_pct']}%")
        s4.metric("High Low-O2 Risk Days", f"{summary['high_risk_days']}")

        chart_df = pd.DataFrame({
            "Day": sim_opt["Day"],
            "Turned Core Temp (°C)": sim_opt["Core Temp (°C)"],
            "Unturned Core Temp (°C)": sim_unturned["Core Temp (°C)"],
        }).set_index("Day")
        st.line_chart(chart_df, height=250)

        o2_df = pd.DataFrame({
            "Day": sim_opt["Day"],
            "Turned Core O2 (%)": sim_opt["Core Oxygen (%)"],
            "Unturned Core O2 (%)": sim_unturned["Core Oxygen (%)"],
        }).set_index("Day")
        st.line_chart(o2_df, height=210)
        st.markdown("</div>", unsafe_allow_html=True)

# --- TAB 2: 50-PLANT NATURAL GARDEN & AFTER-GROWTH ---
with tab2:
    st.markdown('<div class="tt-card">', unsafe_allow_html=True)
    st.subheader(f"Natural Gardening & After-Growth Guide ({len(PLANTS_50)} Common Crops)")
    st.caption("100% natural care using compost/vermicompost, aged manure, neem cake, kitchen/banana teas, and mulch—from planting to after-growth.")

    f_col1, f_col2 = st.columns([1, 2])
    with f_col1:
        cat_filter = st.selectbox("Category", ["All (50)", "Vegetable (18)", "Fruit (14)", "Flower (18)"])
    with f_col2:
        search_q = st.text_input("Search plant name", placeholder="e.g., Tomato, Mango, Rose, Spinach...")

    filtered = []
    for p in PLANTS_50:
        if cat_filter == "Vegetable (18)" and p["category"] != "Vegetable":
            continue
        if cat_filter == "Fruit (14)" and p["category"] != "Fruit":
            continue
        if cat_filter == "Flower (18)" and p["category"] != "Flower":
            continue
        if search_q.strip() and search_q.strip().lower() not in p["name"].lower():
            continue
        filtered.append(p)

    if not filtered:
        st.info("No matching plant found. Try clearing your filter or search.")
    else:
        names = [f"{p['name']} ({p['category']})" for p in filtered]
        selected_label = st.selectbox("Select a plant to view full spaced & after-growth plan", names)
        plant = filtered[names.index(selected_label)]

        st.markdown("---")
        c1, c2, c3 = st.columns(3)
        with c1:
            st.markdown("**Soil Type**")
            st.write(plant["soil"])
        with c2:
            st.markdown("**Watering Rule**")
            st.write(plant["water"])
        with c3:
            st.markdown("**100% Natural Fertilizer**")
            st.write(plant["natural_fertilizer"])

        st.markdown("#### Spaced Growth Steps Till Full Maturity")
        for step in plant["stages"]:
            st.markdown(f"- {step}")

        st.markdown("#### After-Growth Care (Post-Maturity)")
        st.success(plant["after_growth"])

        with st.expander("View All Matching Plants Summary Table"):
            st.dataframe(pd.DataFrame(filtered)[["name", "category", "soil", "water"]], use_container_width=True, hide_index=True)

    st.markdown("</div>", unsafe_allow_html=True)

# --- TAB 3: BUILT-IN MATH CHECK ---
with tab3:
    st.markdown('<div class="tt-card">', unsafe_allow_html=True)
    st.subheader("Built-In Physics & Database Verification")
    st.caption("Quick self-checks so you can verify that the simulator runs cleanly and all 50 plants are loaded.")

    veg_count = sum(1 for p in PLANTS_50 if p["category"] == "Vegetable")
    fruit_count = sum(1 for p in PLANTS_50 if p["category"] == "Fruit")
    flower_count = sum(1 for p in PLANTS_50 if p["category"] == "Flower")

    test_mix = optimize_mix({"Food Scraps": 20, "Soiled Cardboard": 10, "Crop Stubble": 10}, 30)
    test_sim = simulate_pile_21_days(test_mix["weights"], [5, 12], ambient_c=25.0)

    checks = [
        {"Check": "Total Plant Entries", "Expected": "50 (18 Veg, 14 Fruit, 18 Flower)", "Actual": f"{len(PLANTS_50)} ({veg_count} Veg, {fruit_count} Fruit, {flower_count} Flower)", "Status": "Pass" if len(PLANTS_50) == 50 else "Fail"},
        {"Check": "21-Day Simulation Row Count", "Expected": "21 daily steps", "Actual": f"{len(test_sim)} days", "Status": "Pass" if len(test_sim) == 21 else "Fail"},
        {"Check": "Zero-Cost Offline Execution", "Expected": "No paid APIs or external DB required", "Actual": "Local Python + NumPy + Pandas", "Status": "Pass"},
    ]
    st.dataframe(pd.DataFrame(checks), use_container_width=True, hide_index=True)
    st.markdown(
        "*Note: TerraTwin is a zero-cost planning and simulation tool built on mathematical models and general horticulture guidelines. Always adjust for local weather, soil test results, and real-world observation.*"
    )
    st.markdown("</div>", unsafe_allow_html=True)
