"""
TerraTwin Composting Engine
- Material properties & wet/dry (C:N) + moisture balance
- Smart mix analysis & plain-language guidance
- 21-day coupled vertical heat & oxygen simulation (Turned vs. Unturned)
- Thermometer calibration support
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple
import numpy as np

MATERIALS: Dict[str, Dict] = {
    "Kitchen scraps": {
        "type": "Wet",
        "cn": 15.0,
        "moisture": 0.78,
        "airiness": 0.30,
        "decay_rate": 0.14,
        "hint": "Fruit peels, vegetable trimmings, food scraps.",
    },
    "Dry leaves": {
        "type": "Dry",
        "cn": 55.0,
        "moisture": 0.15,
        "airiness": 0.70,
        "decay_rate": 0.07,
        "hint": "Fallen dry leaves; crushing helps breakdown.",
    },
    "Soiled cardboard": {
        "type": "Dry",
        "cn": 140.0,
        "moisture": 0.12,
        "airiness": 0.65,
        "decay_rate": 0.05,
        "hint": "Torn plain or grease-stained cardboard pieces.",
    },
    "Straw": {
        "type": "Dry",
        "cn": 90.0,
        "moisture": 0.12,
        "airiness": 0.80,
        "decay_rate": 0.06,
        "hint": "Dry straw that keeps air pockets open.",
    },
    "Crop stubble": {
        "type": "Dry",
        "cn": 80.0,
        "moisture": 0.14,
        "airiness": 0.75,
        "decay_rate": 0.06,
        "hint": "Chopped crop stalks or plant residue.",
    },
    "Sawdust": {
        "type": "Dry",
        "cn": 220.0,
        "moisture": 0.14,
        "airiness": 0.35,
        "decay_rate": 0.03,
        "hint": "Untreated wood sawdust in moderate amounts.",
    },
    "Aged manure": {
        "type": "Wet",
        "cn": 18.0,
        "moisture": 0.55,
        "airiness": 0.45,
        "decay_rate": 0.11,
        "hint": "Partially aged animal manure.",
    },
    "Soil": {
        "type": "Starter",
        "cn": 12.0,
        "moisture": 0.25,
        "airiness": 0.40,
        "decay_rate": 0.02,
        "hint": "Small amount of garden soil for microbes.",
    },
}


@dataclass
class MixAnalysis:
    total_kg: float
    cn_ratio: float
    moisture_pct: float
    airiness_score: float
    avg_decay_rate: float
    status_label: str
    plain_advice: List[str]
    recommended_weights: Dict[str, float]


@dataclass
class SimulationResult:
    days: np.ndarray
    core_temp_c: np.ndarray
    min_oxygen_pct: np.ndarray
    turning_days: List[int]
    low_air_days_count: int
    hot_days_count: int
    calibration_note: str = ""
    assumptions: List[str] = field(default_factory=list)


def analyze_mix(weights_kg: Dict[str, float]) -> MixAnalysis:
    clean_w = {k: max(0.0, float(v)) for k, v in weights_kg.items() if k in MATERIALS and float(v) > 0}
    total_kg = sum(clean_w.values())

    if total_kg <= 0.01:
        return MixAnalysis(
            total_kg=0.0,
            cn_ratio=0.0,
            moisture_pct=0.0,
            airiness_score=0.0,
            avg_decay_rate=0.05,
            status_label="Enter material weights to analyse",
            plain_advice=["Type weights (kg) for at least one or two materials above, then click Analyse my materials."],
            recommended_weights={},
        )

    total_water = 0.0
    total_dry = 0.0
    cn_num = 0.0
    air_sum = 0.0
    decay_sum = 0.0

    for name, kg in clean_w.items():
        m = MATERIALS[name]
        w = kg * m["moisture"]
        d = kg * (1.0 - m["moisture"])
        total_water += w
        total_dry += d
        cn_num += d * m["cn"]
        air_sum += kg * m["airiness"]
        decay_sum += kg * m["decay_rate"]

    cn_ratio = cn_num / max(total_dry, 1e-6)
    moisture_pct = (total_water / total_kg) * 100.0
    airiness = air_sum / total_kg
    decay_rate = decay_sum / total_kg

    advice: List[str] = []
    rec = dict(clean_w)

    if cn_ratio < 22.0:
        add_dry = round(max(1.0, (28.0 - cn_ratio) * total_dry / 45.0), 1)
        rec["Dry leaves"] = round(rec.get("Dry leaves", 0.0) + add_dry, 1)
        advice.append(f"Add about {add_dry} kg more dry leaves or cardboard to balance wet scraps and reduce odor risk.")
    elif cn_ratio > 38.0:
        add_wet = round(max(1.0, (cn_ratio - 30.0) * total_dry / 35.0), 1)
        rec["Kitchen scraps"] = round(rec.get("Kitchen scraps", 0.0) + add_wet, 1)
        advice.append(f"Add about {add_wet} kg more kitchen scraps or aged manure so microbes have enough nitrogen.")

    if moisture_pct < 45.0:
        advice.append(f"Mix looks dry ({moisture_pct:.0f}% moisture). Sprinkle water lightly while mixing until damp like a wrung-out sponge.")
    elif moisture_pct > 64.0:
        add_card = round(max(1.0, (total_water - 0.58 * total_kg) / 0.45), 1)
        rec["Soiled cardboard"] = round(rec.get("Soiled cardboard", 0.0) + add_card, 1)
        advice.append(f"Mix looks wet ({moisture_pct:.0f}% moisture). Fold in about {add_card} kg more dry cardboard or straw.")

    if airiness < 0.42:
        add_air = round(max(1.0, total_kg * 0.12), 1)
        rec["Straw"] = round(rec.get("Straw", 0.0) + add_air, 1)
        advice.append(f"Add about {add_air} kg of straw or crop residue to open air pockets inside the pile.")

    if not advice:
        status_label = "Balanced mix"
        advice.append("Wet/dry balance, moisture, and airflow are in a good range. Layer materials loosely and keep air open.")
    elif moisture_pct > 64.0:
        status_label = "Too wet — add dry material"
    elif airiness < 0.42:
        status_label = "Needs more air"
    elif cn_ratio < 22.0:
        status_label = "Add more dry material"
    elif cn_ratio > 38.0:
        status_label = "Add more wet material"
    else:
        status_label = "Needs minor adjustment"

    return MixAnalysis(
        total_kg=round(total_kg, 2),
        cn_ratio=round(cn_ratio, 1),
        moisture_pct=round(moisture_pct, 1),
        airiness_score=round(airiness, 2),
        avg_decay_rate=round(decay_rate, 4),
        status_label=status_label,
        plain_advice=advice,
        recommended_weights=rec,
    )


def _temp_response(temp_c: float) -> float:
    if temp_c < 10.0 or temp_c > 74.0:
        return 0.05
    if temp_c <= 55.0:
        return 0.15 + 0.85 * ((temp_c - 10.0) / 45.0) ** 1.35
    return max(0.08, 1.0 - ((temp_c - 55.0) / 19.0) ** 1.6)


def _run_sim(
    mix: MixAnalysis,
    ambient_temp_c: float,
    enable_turning: bool,
    heat_scale: float,
) -> Tuple[np.ndarray, np.ndarray, List[int]]:
    n_days = 21
    n_layers = 10
    substeps = 4
    dt = 1.0 / substeps
    height_m = float(np.clip(0.45 + (mix.total_kg / 120.0) * 0.55, 0.45, 1.15))
    dz = height_m / n_layers

    T = np.full(n_layers, float(ambient_temp_c), dtype=float)
    O2 = np.full(n_layers, 19.5, dtype=float)
    substrate = np.full(n_layers, 1.0, dtype=float)

    if mix.total_kg <= 0.01:
        return np.full(n_days, ambient_temp_c), np.full(n_days, 20.9), []

    cn_f = float(np.exp(-((mix.cn_ratio - 29.0) / 18.0) ** 2))
    moist_f = float(np.exp(-((mix.moisture_pct - 55.0) / 18.0) ** 2))
    insulation = float(np.clip(mix.total_kg / 45.0, 0.35, 1.35))
    alpha_T = 0.018 / insulation
    D_O2 = float(np.clip(0.032 * (0.45 + mix.airiness_score) * (1.15 - 0.55 * (mix.moisture_pct / 100.0)), 0.006, 0.06))

    core_temps = []
    min_o2s = []
    turn_days: List[int] = []
    last_turn = -10

    for day in range(1, n_days + 1):
        for _ in range(substeps):
            T_next = T.copy()
            O2_next = O2.copy()
            for i in range(n_layers):
                T_up = ambient_temp_c if i == 0 else T[i - 1]
                T_dn = (0.75 * T[i] + 0.25 * ambient_temp_c) if i == n_layers - 1 else T[i + 1]
                d2T = (T_up - 2.0 * T[i] + T_dn) / (dz ** 2)

                O2_up = 20.9 if i == 0 else O2[i - 1]
                O2_dn = (0.85 * O2[i] + 0.15 * 14.0) if i == n_layers - 1 else O2[i + 1]
                d2O2 = (O2_up - 2.0 * O2[i] + O2_dn) / (dz ** 2)

                rate = mix.avg_decay_rate * cn_f * moist_f * _temp_response(T[i]) * (O2[i] / (O2[i] + 4.5)) * substrate[i] * heat_scale
                T_next[i] = T[i] + dt * (alpha_T * d2T + 265.0 * rate * insulation - 0.06 * (T[i] - ambient_temp_c) / insulation)
                O2_next[i] = O2[i] + dt * (D_O2 * d2O2 - 145.0 * rate)
                substrate[i] = max(0.12, substrate[i] - dt * 0.45 * rate)

            T = np.clip(T_next, ambient_temp_c - 2.0, 72.0)
            O2 = np.clip(O2_next, 1.5, 20.9)

        if enable_turning and 3 <= day <= 17 and (day - last_turn) >= 4 and float(np.min(O2[3:7])) < 10.5:
            turn_days.append(day)
            last_turn = day
            O2 = 0.25 * O2 + 0.75 * 19.8
            T = 0.84 * T + 0.16 * ambient_temp_c

        core_temps.append(float(np.mean(T[3:7])))
        min_o2s.append(float(np.min(O2[3:7])))

    return np.round(np.array(core_temps), 1), np.round(np.array(min_o2s), 1), turn_days


def simulate_compost_21d(
    mix: MixAnalysis,
    ambient_temp_c: float = 28.0,
    enable_smart_turning: bool = True,
    observed_reading: Optional[Tuple[int, float]] = None,
) -> SimulationResult:
    cal_scale = 1.0
    cal_note = "No thermometer reading entered; using standard model estimates."
    if observed_reading is not None and mix.total_kg > 0.01:
        obs_day, obs_temp = observed_reading
        obs_day = int(np.clip(obs_day, 1, 20))
        base_temps, _, _ = _run_sim(mix, ambient_temp_c, enable_smart_turning, 1.0)
        pred_val = float(base_temps[obs_day - 1])
        cal_scale = float(np.clip(1.0 + (obs_temp - pred_val) / 35.0, 0.55, 1.55))
        cal_note = f"Compared Day {obs_day} reading ({obs_temp:.1f} °C) with estimate ({pred_val:.1f} °C) and adjusted forecast."

    core_t, min_o2, turn_days = _run_sim(mix, ambient_temp_c, enable_smart_turning, cal_scale)

    return SimulationResult(
        days=np.arange(1, 22),
        core_temp_c=core_t,
        min_oxygen_pct=min_o2,
        turning_days=turn_days,
        low_air_days_count=int(np.sum(min_o2 < 8.0)),
        hot_days_count=int(np.sum(core_t >= 55.0)),
        calibration_note=cal_note,
        assumptions=[
            "Estimates are model predictions—actual pile warmth varies with weather, container size, and turning.",
            "Simulated temperatures do not guarantee complete elimination of pathogens or weed seeds across every part of a pile.",
        ],
    )
