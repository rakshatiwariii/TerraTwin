# TerraTwin
Turn food scraps, soiled cardboard, and crop waste into compost using physics, and grow 50 crops naturally from sprout to after-growth care.

# TerraTwin

Physics-guided composting and natural care for 50 vegetables, fruits, and flowers—from waste to harvest and after-growth.

## What It Includes
- **Compost Mix & 21-Day Simulator:** Balances organic feedstocks (food scraps, soiled cardboard, crop stubble, dry leaves, sawdust), estimates C:N and moisture, simulates 21-day core temperature and oxygen with optional turning days and thermometer calibration, compares turned vs. unturned piles, and exports recipes as CSV.
- **50-Plant Natural Garden & After-Growth Guide:** Covers 18 vegetables, 14 fruits, and 18 flowers with soil preferences, watering guidance, 100% natural feeding (compost/vermicompost, aged manure, neem cake, kitchen/banana teas, mulch), spaced growth steps to maturity, and post-maturity/after-growth care.
- **Built-In Verification:** Checks plant counts and simulation output integrity locally with zero paid APIs or cloud fees.

## Run Locally
```bash
pip install -r requirements.txt
streamlit run app.py


---

### How to Push to GitHub
1. Create a new public repository named `terratwin` on GitHub.
2. Place `app.py`, `simulator.py`, `plants_data.py`, `requirements.txt`, and `README.md` inside a `terratwin/` folder.
3. Run:
   ```bash
   git init
   git add .
   git commit -m "Initial TerraTwin release: compost simulator and 50-plant natural garden guide"
   git branch -M main
   git remote add origin https://github.com/<your-username>/terratwin.git
   git push -u origin main
