"""
TerraTwin Plant Doctor & Plant-Specific Lifecycle Module
- Plant-specific growth stages (never one hardcoded timeline across all 50 plants)
- Adaptive Akinator-style branching questions (7-11 steps)
- Ranked possible causes with honest uncertainty & local expert escalation guidance
"""

from typing import Dict, List
from plants_db import PLANTS_DB

FAST_CROPS = {"spinach", "radish", "coriander"}
PERENNIAL_WOODY_FRUITS = {
    "mango", "banana", "guava", "papaya", "lemon", "orange",
    "pomegranate", "grapes", "pineapple", "jackfruit", "amla",
}
FAST_FLOWERS = {"marigold", "zinnia", "cosmos", "calendula", "balsam", "portulaca"}
PERENNIAL_SHRUB_FLOWERS = {"rose", "hibiscus", "jasmine", "bougainvillea", "mogra"}


def get_plant_growth_stages(plant: Dict) -> List[Dict]:
    """Builds growth milestones tailored to each plant's type and maturity window."""
    pid = plant["id"]

    if pid in FAST_CROPS:
        return [
            {
                "max_day": 7,
                "label": "Days 1–7 · Sprouting & Root Anchor",
                "short_goal": "Keep topsoil gently damp",
                "focus": "Keep top 1–2 cm lightly moist so tiny seeds/roots do not dry out or wash away.",
                "feeding": plant["before_planting"]["compost"],
            },
            {
                "max_day": 21,
                "label": "Days 8–21 · Leaf / Root Swell",
                "short_goal": "Steady moisture & sun balance",
                "focus": plant["while_growing"]["watering"],
                "feeding": plant["while_growing"]["feeding"],
            },
            {
                "max_day": 999,
                "label": f"Day 22+ · Harvest ({plant['days_to_ready']})",
                "short_goal": "Harvest & prepare next sowing",
                "focus": f"{plant['harvest_or_bloom']['signs']} {plant['harvest_or_bloom']['how_to']}",
                "feeding": f"After harvest: {plant['after_growth']['soil_refresh']}",
            },
        ]

    if pid in PERENNIAL_WOODY_FRUITS:
        return [
            {
                "max_day": 30,
                "label": "Month 1 · Root Settling",
                "short_goal": "Anchor roots & prevent waterlogging",
                "focus": "Keep root zone evenly moist without letting water pool around the stem base.",
                "feeding": plant["before_planting"]["compost"],
            },
            {
                "max_day": 180,
                "label": "Months 2–6 · Canopy & Shoot Growth",
                "short_goal": "Build healthy leaves & branches",
                "focus": plant["while_growing"]["watering"],
                "feeding": plant["while_growing"]["feeding"],
            },
            {
                "max_day": 999,
                "label": f"Mature Cycle ({plant['days_to_ready']})",
                "short_goal": "Fruiting, harvest & seasonal pruning",
                "focus": f"{plant['harvest_or_bloom']['signs']} {plant['harvest_or_bloom']['how_to']}",
                "feeding": f"Post-harvest care: {plant['after_growth']['care_storage']}",
            },
        ]

    if pid in FAST_FLOWERS:
        return [
            {
                "max_day": 12,
                "label": "Days 1–12 · Sprouting & Early Stem",
                "short_goal": "Gentle moisture in bright light",
                "focus": "Keep soil slightly moist without soaking young stems.",
                "feeding": plant["before_planting"]["compost"],
            },
            {
                "max_day": 35,
                "label": "Days 13–35 · Branching & Bud Formation",
                "short_goal": "Pinch/train if needed & check moisture",
                "focus": plant["while_growing"]["watering"],
                "feeding": plant["while_growing"]["feeding"],
            },
            {
                "max_day": 999,
                "label": f"Day 36+ · Flowering ({plant['days_to_ready']})",
                "short_goal": "Enjoy blooms & deadhead spent heads",
                "focus": f"{plant['harvest_or_bloom']['signs']} {plant['harvest_or_bloom']['how_to']}",
                "feeding": f"After bloom: {plant['after_growth']['care_storage']}",
            },
        ]

    if pid in PERENNIAL_SHRUB_FLOWERS:
        return [
            {
                "max_day": 21,
                "label": "Weeks 1–3 · Settling & New Shoots",
                "short_goal": "Check soil moisture & drainage",
                "focus": "Water only when top soil dries; keep foliage dry at night.",
                "feeding": plant["before_planting"]["compost"],
            },
            {
                "max_day": 56,
                "label": "Weeks 4–8 · Bud Development",
                "short_goal": "Sun, airflow & balanced compost",
                "focus": plant["while_growing"]["watering"],
                "feeding": plant["while_growing"]["feeding"],
            },
            {
                "max_day": 999,
                "label": f"Week 9+ · Bloom Flush & Pruning ({plant['days_to_ready']})",
                "short_goal": "Deadhead, prune & refresh top soil",
                "focus": f"{plant['harvest_or_bloom']['signs']} {plant['harvest_or_bloom']['how_to']}",
                "feeding": f"After flush: {plant['after_growth']['care_storage']}",
            },
        ]

    # Vegetables (fruiting, root, bulb, legume, vine)
    return [
        {
            "max_day": 14,
            "label": "Weeks 1–2 · Establishment & Root Recovery",
            "short_goal": "Gentle moisture & light shade if stressed",
            "focus": "Keep soil evenly moist as roots establish; protect young transplants from harsh afternoon sun.",
            "feeding": plant["before_planting"]["compost"],
        },
        {
            "max_day": 35,
            "label": "Weeks 3–5 · Vegetative Growth",
            "short_goal": "Check soil moisture & leaf health",
            "focus": plant["while_growing"]["watering"],
            "feeding": plant["while_growing"]["feeding"],
        },
        {
            "max_day": 63,
            "label": "Weeks 6–9 · Bloom / Bulb / Pod Development",
            "short_goal": "Steady moisture & pest watch",
            "focus": "Avoid sudden dry-then-flood swings while flowers, bulbs, or pods form.",
            "feeding": plant["while_growing"]["feeding"],
        },
        {
            "max_day": 999,
            "label": f"Week 10+ · Harvest & Soil Refresh ({plant['days_to_ready']})",
            "short_goal": "Harvest on time & plan next crop",
            "focus": f"{plant['harvest_or_bloom']['signs']} {plant['harvest_or_bloom']['how_to']}",
            "feeding": f"After harvest: {plant['after_growth']['soil_refresh']}",
        },
    ]


def get_current_stage_for_plant(plant: Dict, day_num: int) -> Dict:
    for stg in get_plant_growth_stages(plant):
        if day_num <= stg["max_day"]:
            return stg
    return get_plant_growth_stages(plant)[-1]


SYMPTOM_OPTIONS = {
    "Dry or crispy leaves": "dry_crispy",
    "Yellow leaves": "yellow",
    "Brown or black spots": "spots",
    "Wilting or drooping": "wilting",
    "Insects, webbing, or holes": "pests",
    "Poor or slow growth": "slow_growth",
    "No flowers, buds, or fruits": "no_bloom_fruit",
}


def build_adaptive_questions(plant_id: str, answers: Dict[str, str]) -> List[Dict]:
    """Builds an Akinator-style branching list of 7–11 questions based on answers so far."""
    qs: List[Dict] = [
        {"id": "q_plant", "kind": "plant", "text": "Which plant needs help?"},
        {
            "id": "q_symptom",
            "kind": "choice",
            "text": "What are you noticing first?",
            "options": SYMPTOM_OPTIONS,
        },
    ]

    sym = answers.get("q_symptom")
    if sym in ("dry_crispy", "yellow", "wilting", "spots"):
        qs.append(
            {
                "id": "q_leaf_age",
                "kind": "choice",
                "text": "Are older lower leaves or newer top leaves mostly affected?",
                "options": {
                    "Older lower leaves first": "older",
                    "Newer top leaves first": "newer",
                    "Both / scattered across the plant": "mixed",
                },
            }
        )
    if sym == "pests":
        qs.append(
            {
                "id": "q_pest_kind",
                "kind": "choice",
                "text": "What do you see on the plant?",
                "options": {
                    "Small sap-sucking bugs or sticky/white clusters": "sap",
                    "Chewed holes, missing leaf edges, or bored tips": "chew",
                },
            }
        )
    if sym == "no_bloom_fruit":
        qs.append(
            {
                "id": "q_bloom_stage",
                "kind": "choice",
                "text": "Is the plant failing to form buds, or dropping flowers/small fruits?",
                "options": {
                    "No flower buds yet (lots of leaves)": "no_buds",
                    "Buds or tiny fruits form and then drop": "dropping",
                },
            }
        )

    qs.extend(
        [
            {
                "id": "q_where",
                "kind": "choice",
                "text": "Where is your plant growing?",
                "options": {
                    "Terrace": "terrace",
                    "Balcony": "balcony",
                    "Open garden": "garden",
                    "Indoors": "indoors",
                },
            },
            {
                "id": "q_soil",
                "kind": "choice",
                "text": "What does the soil feel like 2–3 cm below the surface?",
                "options": {
                    "Dry": "dry",
                    "Slightly moist": "moist",
                    "Very wet / soggy": "wet",
                    "Hard or compacted": "compacted",
                    "Not sure": "unsure",
                },
            },
            {
                "id": "q_container_drain",
                "kind": "choice",
                "text": "Is it in a pot or in the ground, and does water drain quickly?",
                "options": {
                    "Pot — drains quickly": "pot_fast",
                    "Pot — drains slowly or pot is small/dark": "pot_slow_or_small",
                    "Ground — drains well": "ground_good",
                    "Ground — holds water or heavy clay": "ground_heavy",
                },
            },
            {
                "id": "q_sun_hours",
                "kind": "choice",
                "text": "How many hours of direct sunlight does it get?",
                "options": {
                    "Under 3 hours (mostly shade)": "low",
                    "3–5 hours": "medium",
                    "6+ hours of direct sun": "high",
                },
            },
            {
                "id": "q_afternoon_wind",
                "kind": "choice",
                "text": "Does it get strong afternoon sun or wind (especially on a terrace)?",
                "options": {
                    "Yes — strong afternoon sun and/or wind": "yes_harsh",
                    "Mild sun and gentle breeze": "mild",
                    "No — sheltered spot": "sheltered",
                },
            },
        ]
    )

    # Extra conditional question when wilting or drying out despite watering
    if sym in ("wilting", "dry_crispy") and answers.get("q_soil") in ("dry", "moist", "unsure"):
        qs.append(
            {
                "id": "q_shade_recovery",
                "kind": "choice",
                "text": "Does the plant recover when moved into shade or cool evening air?",
                "options": {
                    "Yes, perks up in shade/evening": "yes_recovers",
                    "No, stays dry/droopy": "no_recovery",
                },
            }
        )

    qs.append(
        {
            "id": "q_recent_change",
            "kind": "choice",
            "text": "Did you recently change watering, soil, pot, or location?",
            "options": {
                "Yes, recently changed": "yes_changed",
                "No, care has been steady": "no_change",
            },
        }
    )

    return qs


def diagnose_plant_doctor(plant_id: str, answers: Dict[str, str]) -> Dict:
    """Produces ranked causes with uncertainty, checks, actions, plant-specific care, and video."""
    plant = next((p for p in PLANTS_DB if p["id"] == plant_id), PLANTS_DB[0])
    sym = answers.get("q_symptom", "dry_crispy")
    soil = answers.get("q_soil", "unsure")
    where = answers.get("q_where", "balcony")
    drain = answers.get("q_container_drain", "pot_fast")
    sun_hrs = answers.get("q_sun_hours", "medium")
    harsh = answers.get("q_afternoon_wind", "mild")
    recovers = answers.get("q_shade_recovery", "")

    candidates: List[Dict] = []

    if (sym in ("dry_crispy", "wilting") and (where == "terrace" or harsh == "yes_harsh" or recovers == "yes_recovers")) or (
        sym == "dry_crispy" and soil == "dry"
    ):
        candidates.append(
            {
                "title": "Heat, sun direction & wind drying out soil/foliage",
                "likelihood": "High possibility",
                "why": "Exposed spots—especially terraces with strong afternoon/west sun, wind, or small pots—can dry roots and scorch leaves even when watered.",
            }
        )
        candidates.append(
            {
                "title": "Underwatering or fast water runoff in porous/dry soil",
                "likelihood": "Moderate possibility",
                "why": "Dry or compacted soil can let water run past roots without evenly moistening the root zone.",
            }
        )

    if soil == "wet" or drain in ("pot_slow_or_small", "ground_heavy"):
        candidates.append(
            {
                "title": "Overwatering or slow drainage stressing roots",
                "likelihood": "High possibility" if soil == "wet" else "Moderate possibility",
                "why": "Too much water with low root oxygen can cause yellowing, drooping, or weak growth.",
            }
        )

    if sym == "pests":
        p_kind = answers.get("q_pest_kind", "sap")
        candidates.append(
            {
                "title": "Chewing insects/caterpillars" if p_kind == "chew" else "Sap-sucking pests (aphids, mites, mealybugs, whiteflies)",
                "likelihood": "High possibility",
                "why": f"Visible {p_kind} damage matches your observation; confirm exact pest species before heavy spraying.",
            }
        )

    if sym in ("spots", "yellow") and answers.get("q_leaf_age") in ("older", "newer", "mixed"):
        candidates.append(
            {
                "title": "Nutrient imbalance, leaf ageing, or mild foliar disease",
                "likelihood": "Moderate possibility",
                "why": "Leaf yellowing or spotting can stem from watering swings, nutrient needs, natural ageing of old leaves, or fungal/bacterial leaf spots.",
            }
        )

    if sym == "no_bloom_fruit" or sun_hrs == "low":
        candidates.append(
            {
                "title": "Insufficient sunlight or bloom/fruit-set stress",
                "likelihood": "High possibility" if sun_hrs == "low" else "Moderate possibility",
                "why": "Low light hours, heat spikes, or uneven moisture can delay flowering or cause buds and small fruits to drop.",
            }
        )

    if not candidates:
        candidates.append(
            {
                "title": "Environmental or moisture mismatch",
                "likelihood": "Moderate possibility",
                "why": "Symptoms overlap across light, moisture, and soil conditions—checking soil depth and leaf undersides helps narrow it down.",
            }
        )

    ranked_causes = candidates[:3]

    checks_first = [
        "Feel soil 2–3 cm deep before deciding whether to water (dry vs. damp vs. soggy).",
        "Check pot drainage holes or ground puddling after watering.",
        "Inspect leaf undersides, stems, and sun exposure during the hottest part of the day.",
    ]

    immediate_actions = [
        "Adjust watering strictly to soil moisture rather than a fixed daily habit.",
        "If exposed to harsh afternoon/west sun or wind on a terrace, add mulch or shift to morning sun + afternoon shade.",
        "Remove dead or heavily damaged leaves cleanly and avoid strong fertilizers until the cause is clearer.",
    ]

    plant_specific_treatment = (
        f"For {plant['name']} ({plant['category']}): {plant['while_growing']['watering']} "
        f"Feeding guidance: {plant['while_growing']['feeding']} "
        f"Common watch-outs: {plant['while_growing']['problems']}"
    )

    follow_up_plan = [
        {"day_offset": 0, "when": "Today", "title": f"Check {plant['name']} soil & adjust sun/water", "detail": immediate_actions[0] + " " + immediate_actions[1]},
        {"day_offset": 2, "when": "In 2 days", "title": f"Re-check {plant['name']} leaves & soil moisture", "detail": "Check if wilting, spotting, or drying is slowing down."},
        {"day_offset": 5, "when": "In 5 days", "title": f"Review {plant['name']} recovery & next step", "detail": "Log whether new growth looks healthier or if further adjustment is needed."},
    ]

    when_to_ask_expert = (
        "Consult a local agricultural extension officer, nursery specialist, or extension clinic if stem rot spreads rapidly, "
        "whole plants collapse despite proper soil moisture, or widespread crop pests/diseases appear."
    )

    if sym == "pests":
        video_url = "https://www.youtube.com/watch?v=d0x0v0v7x2M"
        video_title = "Natural Plant Care & Pest Watch Tutorial"
    elif sym in ("wilting", "dry_crispy") or soil in ("dry", "wet"):
        video_url = "https://www.youtube.com/watch?v=16Y7j8Z0l2I"
        video_title = "Checking Soil Moisture & Avoiding Over/Under-Watering"
    else:
        video_url = "https://www.youtube.com/watch?v=egyNJ7xXE-Q"
        video_title = "Healthy Soil, Compost & Natural Garden Care"

    return {
        "plant": plant,
        "uncertainty_note": (
            "Garden symptoms often share multiple causes—this report ranks likely possibilities with honest uncertainty "
            "rather than claiming a guaranteed single diagnosis."
        ),
        "ranked_causes": ranked_causes,
        "checks_first": checks_first,
        "immediate_actions": immediate_actions,
        "plant_specific_treatment": plant_specific_treatment,
        "follow_up_plan": follow_up_plan,
        "when_to_ask_expert": when_to_ask_expert,
        "video_url": video_url,
        "video_title": video_title,
    }
