import numpy as np
import pandas as pd

# Typical reference values for common feedstocks:
# cn_ratio: approximate Carbon-to-Nitrogen ratio
# moisture: typical moisture fraction (0.0 to 1.0)
# bulk_density: relative density factor for pile volume/airflow behavior
FEEDSTOCKS = {
    "Food Scraps": {"cn_ratio": 15.0, "moisture": 0.72, "density": 1.15, "problem_tag": "Landfill methane risk"},
    "Soiled Cardboard": {"cn_ratio": 350.0, "moisture": 0.10, "density": 0.65, "problem_tag": "Paper recycling contaminant"},
    "Crop Stubble": {"cn_ratio": 75.0, "moisture": 0.14, "density": 0.55, "problem_tag": "Open-burning smoke risk"},
    "Dry Leaves": {"cn_ratio": 55.0, "moisture": 0.12, "density": 0.50, "problem_tag": "Seasonal yard waste"},
    "Sawdust": {"cn_ratio": 400.0, "moisture": 0.08, "density": 0.70, "problem_tag": "High-carbon dry waste"},
}


def optimize_mix(weights_kg: dict, target_batch_kg: float) -> dict:
    """
    Finds a practical blend scaling available feedstock weights toward a target batch
    while aiming for a healthy C:N range (around 25-32:1) and moisture (~50-60%).
    """
    available = {k: max(0.0, float(v)) for k, v in weights_kg.items()}
    total_avail = sum(available.values())

    if total_avail <= 0:
        return {
            "weights": {k: 0.0 for k in available},
            "total_kg": 0.0,
            "cn_ratio": 0.0,
            "moisture_pct": 0.0,
            "warning": "Enter at least some feedstock weight above 0 kg.",
        }

    # Start with proportional weights scaled to target_batch_kg (capped by availability)
    scale = min(1.0, target_batch_kg / total_avail) if total_avail > 0 else 1.0
    mix = {k: round(v * scale, 2) for k, v in available.items()}

    # Gentle iterative nudging toward target C:N ~ 28 and moisture ~ 55%
    for _ in range(120):
        tot = sum(mix.values())
        if tot <= 0:
            break
        cn = sum(mix[k] * FEEDSTOCKS[k]["cn_ratio"] for k in mix) / tot
        moist = sum(mix[k] * FEEDSTOCKS[k]["moisture"] for k in mix) / tot

        # If C:N is too high (>28), nudge slightly toward Food Scraps (low C:N)
        if cn > 28.5 and available["Food Scraps"] > mix["Food Scraps"]:
            step = min(0.5, available["Food Scraps"] - mix["Food Scraps"])
            mix["Food Scraps"] = round(mix["Food Scraps"] + step, 2)
        # If C:N is too low (<26), nudge slightly toward Cardboard / Crop Stubble / Dry Leaves
        elif cn < 26.0:
            for dry_k in ["Soiled Cardboard", "Crop Stubble", "Dry Leaves"]:
                if available[dry_k] > mix[dry_k]:
                    step = min(0.5, available[dry_k] - mix[dry_k])
                    mix[dry_k] = round(mix[dry_k] + step, 2)
                    break

        # If moisture is too low (<0.52), add available Food Scraps if room exists
        tot = sum(mix.values())
        moist = sum(mix[k] * FEEDSTOCKS[k]["moisture"] for k in mix) / tot
        if moist < 0.52 and available["Food Scraps"] > mix["Food Scraps"]:
            step = min(0.5, available["Food Scraps"] - mix["Food Scraps"])
            mix["Food Scraps"] = round(mix["Food Scraps"] + step, 2)

    tot = sum(mix.values())
    cn_final = sum(mix[k] * FEEDSTOCKS[k]["cn_ratio"] for k in mix) / tot if tot > 0 else 0.0
    moist_final = (sum(mix[k] * FEEDSTOCKS[k]["moisture"] for k in mix) / tot * 100.0) if tot > 0 else 0.0

    warnings = []
    if cn_final > 45:
        warnings.append("Mix is very carbon-heavy (high C:N); decomposition may slow down.")
    elif 0 < cn_final < 18:
        warnings.append("Mix is nitrogen-heavy; add dry carbon (cardboard, stubble, or leaves) to cut odor.")
    if moist_final < 40:
        warnings.append("Mix looks dry; lightly mist with water during mixing.")
    elif moist_final > 65:
        warnings.append("Mix looks quite wet; add dry bulking material to keep airflow open.")

    return {
        "weights": mix,
        "total_kg": round(tot, 2),
        "cn_ratio": round(cn_final, 1),
        "moisture_pct": round(moist_final, 1),
        "warning": " ".join(warnings),
    }


def simulate_pile_21_days(
    mix_weights: dict,
    turn_days: list[int],
    ambient_c: float = 24.0,
    thermo_day3_c: float | None = None,
    thermo_day7_c: float | None = None,
) -> pd.DataFrame:
    """
    Simulates a 21-day compost pile across 5 vertical zones (0 = top crust, 4 = deep core).
    Tracks core temperature (C), minimum oxygen (%), and low-oxygen (<5% O2) risk flag.
    """
    tot = max(1.0, sum(mix_weights.values()))
    cn = sum(mix_weights[k] * FEEDSTOCKS[k]["cn_ratio"] for k in mix_weights) / tot
    moist = sum(mix_weights[k] * FEEDSTOCKS[k]["moisture"] for k in mix_weights) / tot
    avg_density = sum(mix_weights[k] * FEEDSTOCKS[k]["density"] for k in mix_weights) / tot

    # Suitability factors (0 to 1)
    cn_score = np.clip(1.0 - abs(cn - 28.0) / 45.0, 0.25, 1.0)
    moist_score = np.clip(1.0 - abs(moist - 0.55) / 0.35, 0.25, 1.0)
    activity = float(cn_score * moist_score)

    # Optional gentle bias from early thermometer readings
    bias_c = 0.0
    if thermo_day3_c is not None:
        expected_d3 = ambient_c + 34.0 * activity
        bias_c += 0.35 * (float(thermo_day3_c) - expected_d3)
    if thermo_day7_c is not None:
        expected_d7 = ambient_c + 38.0 * activity
        bias_c += 0.35 * (float(thermo_day7_c) - expected_d7)

    turn_set = set(turn_days)
    rows = []
    oxygen_core = 18.0

    for day in range(1, 22):
        turned_today = day in turn_set
        if turned_today:
            oxygen_core = min(20.5, oxygen_core + 9.5 * (1.15 - 0.25 * avg_density))
        else:
            # Oxygen drops faster if pile is dense or very wet
            o2_drop = (1.6 + 1.2 * max(0.0, avg_density - 0.75) + 1.5 * max(0.0, moist - 0.60)) * (0.65 if day > 12 else 1.0)
            oxygen_core = max(1.5, oxygen_core - o2_drop)

        # Bell-shaped microbial heating curve peaking around days 4-10, tapering toward day 21
        heat_curve = np.exp(-((day - 7.0) ** 2) / (2.0 * 6.5 ** 2))
        o2_factor = np.clip(oxygen_core / 12.0, 0.35, 1.15)
        turn_cool = -3.5 if turned_today else 0.0

        core_temp = ambient_c + (41.0 * activity * heat_curve * o2_factor) + turn_cool + bias_c
        core_temp = float(np.clip(core_temp, ambient_c, 72.0))
        top_temp = float(round(ambient_c + 0.45 * (core_temp - ambient_c), 1))
        bottom_temp = float(round(ambient_c + 0.72 * (core_temp - ambient_c), 1))

        low_o2_risk = oxygen_core < 5.0
        sanitation_temp = core_temp >= 55.0

        rows.append({
            "Day": day,
            "Core Temp (°C)": round(core_temp, 1),
            "Mid-Bottom Temp (°C)": bottom_temp,
            "Top Temp (°C)": top_temp,
            "Core Oxygen (%)": round(oxygen_core, 1),
            "Turned Today": "Yes" if turned_today else "No",
            "55°C+ Germ Zone": "Yes" if sanitation_temp else "No",
            "Low-O2 Methane Risk": "High" if low_o2_risk else "Low",
        })

    return pd.DataFrame(rows)


def summarize_simulation(df: pd.DataFrame) -> dict:
    hot_days = int((df["Core Temp (°C)"] >= 55.0).sum())
    peak_temp = float(df["Core Temp (°C)"].max())
    min_o2 = float(df["Core Oxygen (%)"].min())
    high_risk_days = int((df["Low-O2 Methane Risk"] == "High").sum())
    return {
        "hot_days_55c": hot_days,
        "peak_temp_c": round(peak_temp, 1),
        "min_oxygen_pct": round(min_o2, 1),
        "high_risk_days": high_risk_days,
    }
