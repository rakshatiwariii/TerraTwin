"""
TerraTwin Visual Identity & Mobile-First UI Components
- Sage green & warm cream palette
- Minimalist geometric botanical emblem (SVG)
- Subtle optional Sprout Companion (Seed -> Sprout -> Leaves -> Little Flower)
- Rounded cards and fixed 4-tab bottom navigation bar
"""

import streamlit as st


def inject_terratwin_css() -> None:
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Fraunces:opsz,wght@9..144,600&display=swap');

        :root {
            --bg-cream: #FAF8F3;
            --card-white: #FFFFFF;
            --sage-main: #4A7C59;
            --sage-soft: #E8F0EA;
            --forest-deep: #1B3B2B;
            --muted-ink: #5A6B61;
            --border-soft: #E5E1D6;
            --warm-amber: #C97A40;
            --amber-soft: #FDF3EB;
        }

        .stApp {
            background-color: var(--bg-cream);
            color: var(--forest-deep);
            font-family: 'DM Sans', -apple-system, BlinkMacSystemFont, sans-serif;
        }

        /* Keep mobile-first reading column comfortable and leave space for bottom nav */
        .block-container {
            max-width: 720px !important;
            padding-top: 1.1rem !important;
            padding-bottom: 6.2rem !important;
            padding-left: 1rem !important;
            padding-right: 1rem !important;
        }

        header[data-testid="stHeader"], footer {
            visibility: hidden;
            height: 0;
        }

        h1, h2, h3, .tt-serif {
            font-family: 'Fraunces', Georgia, serif !important;
            color: var(--forest-deep) !important;
            letter-spacing: -0.01em;
        }

        /* Rounded cards */
        .tt-card {
            background: var(--card-white);
            border: 1px solid var(--border-soft);
            border-radius: 18px;
            padding: 16px 18px;
            margin-bottom: 12px;
            box-shadow: 0 2px 10px rgba(27, 59, 43, 0.04);
        }

        .tt-card-sage {
            background: var(--sage-soft);
            border: 1px solid #CFE0D4;
            border-radius: 18px;
            padding: 15px 18px;
            margin-bottom: 12px;
        }

        .tt-card-amber {
            background: var(--amber-soft);
            border: 1px solid #F0D5BE;
            border-radius: 18px;
            padding: 15px 18px;
            margin-bottom: 12px;
        }

        .tt-pill {
            display: inline-block;
            background: var(--sage-soft);
            color: var(--forest-deep);
            font-size: 0.76rem;
            font-weight: 600;
            padding: 4px 10px;
            border-radius: 999px;
            margin-right: 6px;
        }

        .tt-pill-amber {
            display: inline-block;
            background: var(--amber-soft);
            color: #8A4B1C;
            font-size: 0.76rem;
            font-weight: 600;
            padding: 4px 10px;
            border-radius: 999px;
        }

        .tt-muted {
            color: var(--muted-ink);
            font-size: 0.88rem;
            line-height: 1.45;
        }

        /* Touch-friendly rounded buttons */
        .stButton > button {
            border-radius: 14px !important;
            border: 1px solid var(--border-soft) !important;
            background-color: var(--card-white) !important;
            color: var(--forest-deep) !important;
            font-weight: 600 !important;
            padding: 0.52rem 0.9rem !important;
            transition: all 0.15s ease;
        }

        .stButton > button:hover {
            border-color: var(--sage-main) !important;
            background-color: var(--sage-soft) !important;
        }

        .stButton > button[kind="primary"] {
            background-color: var(--sage-main) !important;
            color: #FFFFFF !important;
            border: none !important;
        }

        /* Fixed bottom navigation bar styling */
        div[data-testid="stHorizontalBlock"].tt-bottom-nav-anchor,
        .tt-bottom-bar {
            position: fixed;
            bottom: 0;
            left: 0;
            right: 0;
            background: rgba(255, 255, 255, 0.96);
            backdrop-filter: blur(8px);
            border-top: 1px solid var(--border-soft);
            padding: 8px 12px 10px 12px;
            z-index: 999;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def get_logo_svg(size: int = 38) -> str:
    """Minimalist geometric botanical emblem: organic cycle + seed growth + negative-space T."""
    return f"""
    <svg width="{size}" height="{size}" viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg" aria-label="TerraTwin emblem">
      <rect x="2" y="2" width="60" height="60" rx="18" fill="#1B3B2B"/>
      <circle cx="32" cy="32" r="22" stroke="#A68A64" stroke-width="2.2" stroke-dasharray="96 18"/>
      <!-- Left organic transformation form -->
      <path d="M16 22C16 17.5 20.5 15 26 15H30V23H22C18.5 23 16 25 16 22Z" fill="#7FA68A"/>
      <!-- Right sprouting seed form -->
      <path d="M48 22C48 17.5 43.5 15 38 15H34V23H42C45.5 23 48 25 48 22Z" fill="#FAF8F3"/>
      <!-- Central stem forming negative-space T crossbar with top forms -->
      <rect x="29.5" y="26" width="5" height="23" rx="2.5" fill="#FAF8F3"/>
      <circle cx="32" cy="52" r="2.2" fill="#A68A64"/>
    </svg>
    """


def render_brand_header(greeting: str, date_label: str, completed_count: int) -> None:
    """Top header with TerraTwin emblem, greeting, date, and subtle Sprout Companion."""
    if completed_count == 0:
        sprout_icon, sprout_stage = "🌰", "Tiny seed"
    elif completed_count <= 2:
        sprout_icon, sprout_stage = "🌱", "Small sprout"
    elif completed_count <= 5:
        sprout_icon, sprout_stage = "🌿", "Growing leaves"
    else:
        sprout_icon, sprout_stage = "🌼", "Little flower"

    st.markdown(
        f"""
        <div style="display:flex; align-items:center; justify-content:space-between; margin-bottom:12px;">
          <div style="display:flex; align-items:center; gap:12px;">
            {get_logo_svg(42)}
            <div>
              <div style="font-family:'Fraunces',serif; font-size:1.25rem; font-weight:600; color:#1B3B2B; line-height:1.1;">
                TerraTwin
              </div>
              <div style="font-size:0.78rem; color:#5A6B61;">Growing a Greener Tomorrow</div>
            </div>
          </div>
          <div style="background:#FFFFFF; border:1px solid #E5E1D6; border-radius:999px; padding:5px 12px; font-size:0.8rem; color:#1B3B2B;">
            {sprout_icon} {sprout_stage}
          </div>
        </div>
        <div class="tt-card-sage" style="display:flex; justify-content:space-between; align-items:center;">
          <div>
            <div style="font-weight:700; font-size:1.02rem; color:#1B3B2B;">{greeting}</div>
            <div class="tt-muted">{date_label}</div>
          </div>
          <div style="font-size:1.6rem;">🪴</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_bottom_nav(active_tab: str) -> None:
    """Fixed 4-tab bottom navigation bar: Today | Compost | Plants | More."""
    st.markdown('<div class="tt-bottom-bar">', unsafe_allow_html=True)
    cols = st.columns(4)
    tabs = [
        ("Today", "☀️ Today"),
        ("Compost", "♻️ Compost"),
        ("Plants", "🌿 Plants"),
        ("More", "✨ More"),
    ]
    for col, (key, label) in zip(cols, tabs):
        with col:
            btn_type = "primary" if active_tab == key else "secondary"
            if st.button(label, key=f"nav_{key}", use_container_width=True, type=btn_type):
                st.session_state.active_tab = key
                st.rerun()
    st.markdown("</div>", unsafe_allow_html=True)
