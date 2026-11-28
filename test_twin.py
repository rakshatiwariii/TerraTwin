"""
Automated verification tests for TerraTwin's scientific engine and 50-plant database.
Run via CLI: python test_terratwin.py
"""

import time
from typing import Tuple
from compost_engine import analyze_mix, simulate_compost_21d, simulation_to_csv
from plants_db import PLANTS_DB


def run_all_checks() -> Tuple[bool, str]:
    t0 = time.perf_counter()

    # 1. Verify exact 50-plant count and category split (18 Veggies, 14 Fruits, 18 Flowers)
    assert len(PLANTS_DB) == 50, f"Expected 50 plants, found {len(PLANTS_DB)}"
    veggies = [p for p in PLANTS_DB if p["category"] == "Vegetables"]
    fruits = [p for p in PLANTS_DB if p["category"] == "Fruits"]
    flowers = [p for p in PLANTS_DB if p["category"] == "Flowers"]
    assert len(veggies) == 18, f"Expected 18 vegetables, got {len(veggies)}"
    assert len(fruits) == 14, f"Expected 14 fruits, got {len(fruits)}"
    assert len(flowers) == 18, f"Expected 18 flowers, got {len(flowers)}"

    # 2. Verify mass balance & wet/dry logic
    wet_only = analyze_mix({"Kitchen scraps": 15.0})
    assert wet_only.total_kg == 15.0
    assert wet_only.moisture_pct > 70.0
    assert wet_only.status_tone != "good"

    balanced = analyze_mix({"Kitchen scraps": 12.0, "Dry leaves": 14.0, "Soiled cardboard": 6.0})
    assert balanced.total_kg == 32.0
    assert 45.0 <= balanced.moisture_pct <= 62.0

    # 3. Verify 21-day physics simulation & turning improvement
    sim_turned = simulate_compost_21d(balanced, ambient_temp_c=28.0, enable_smart_turning=True)
    sim_unturned = simulate_compost_21d(balanced, ambient_temp_c=28.0, enable_smart_turning=False)
    assert len(sim_turned.days) == 21
    assert max(sim_turned.core_temp_c) > 28.0
    assert sim_turned.low_air_days_count <= sim_unturned.low_air_days_count

    # 4. Verify thermometer calibration shifts forecast transparently
    sim_cal = simulate_compost_21d(balanced, ambient_temp_c=28.0, observed_reading=(3, 62.0))
    assert sim_cal.calibration_factor > 1.0

    # 5. Verify CSV export contains real output
    csv_out = simulation_to_csv(balanced, sim_turned)
    assert "Center_Temp_C" in csv_out and "21," in csv_out

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    return True, f"All 5 verification checks passed in {elapsed_ms:.1f} ms (50 plants, mass balance, 21-day heat/O2 PDE, turning improvement, CSV)."


if __name__ == "__main__":
    passed, msg = run_all_checks()
    print(msg)
