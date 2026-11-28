"""
TerraTwin Plant Doctor & Plant-Specific Lifecycle Engine
Separates:
1. Plant-specific growth timelines (fast greens vs. fruiting crops vs. trees vs. flowers)
2. Reusable problem records linked to affected plant categories & specific plant overrides
3. Akinator-style adaptive branching question engine (7-10 steps depending on symptoms)
4. Ranked, honest diagnosis report + multi-day calendar follow-up generator
"""

from typing import Dict, List, Optional, Tuple
from plants_db import PLANTS_DB

# ==================== 1. PLANT-SPECIFIC GROWTH TIMELINES ====================
FAST_LEAF_ROOT_IDS = {"spinach", "radish", "coriander"}
MEDIUM_VEG_IDS = {"carrot", "beans", "peas", "cucumber", "okra", "bottle_gourd"}
LONG_BULB_VINE_IDS = {"onion", "garlic", "pumpkin", "watermelon", "muskmelon"}
FRUIT_TREE_BUSH_IDS = {
    "mango", "banana", "guava", "papaya", "lemon", "orange",
    "pomegranate", "grapes", "pineapple", "jackfruit", "amla",
}
FAST_FLOWER_IDS = {"marigold", "zinnia", "cosmos", "calendula", "balsam", "portulaca"}


def get_plant_growth_stages(plant: Dict) -> List[Dict]:
    """Returns realistic, plant-specific growth milestones instead of one generic timeline."""
    pid = plant["id"]
    cat = plant["category"]

    if pid in FAST_LEAF_ROOT_IDS:
        return [
            {
                "max_day": 7,
                "label": "Days 1–7 · Sprouting & Root Set",
                "focus": "Keep topsoil lightly damp; avoid heavy watering that washes seeds away.",
                "feed": plant["before_planting"]["compost"],
            },
            {
                "max_day": 21,
                "label": "Days 8–21 · Tender Leaf / Root Swell",
                "focus": plant["while_growing"]["watering"],
                "feed": plant["while_growing"]["feeding"],
            },
            {
                "max_day": 999,
                "label": "Days 22+ · Harvest & Re-Sow",
                "focus": f"{plant['harvest_or_bloom']['signs']} {plant['harvest_or_bloom']['how_to']}",
                "feed": f"After harvest: {plant['after_growth']['soil_refresh']}",
            },
        ]

    if pid in FRUIT_TREE_BUSH_IDS:
        return [
            {
                "max_day": 30,
                "label": "Month 1 · Root Establishment",
                "focus": "Keep root ball evenly moist; stake young saplings against wind.",
                "feed": plant["before_planting"]["compost"],
            },
            {
                "max_day": 180,
                "label": "Months 2–6 · Canopy & Branch Building",
                "focus": plant["while_growing"]["watering"],
                "feed": plant["while_growing"]["feeding"],
            },
            {
                "max_day": 999,
                "label": "Seasonal Cycle · Flowering, Fruit Fill & Pruning",
                "focus": f"{plant['harvest_or_bloom']['signs']} {plant['harvest_or_bloom']['how_to']}",
                "feed": f"Post-harvest care: {plant['after_growth']['care_storage']}",
            },
        ]

    if pid in FAST_FLOWER_IDS or (cat == "Flowers" and pid not in {"rose", "hibiscus", "jasmine", "bougainvillea", "mogra"}):
        return [
            {
                "max_day": 12,
                "label": "Days 1–12 · Seedling & Root Anchor",
                "focus": "Keep soil gently moist in bright light.",
                "feed": plant["before_planting"]["compost"],
            },
            {
                "max_day": 35,
                "label": "Days 13–35 · Bushy Branching & Bud Set",
                "focus": plant["while_growing"]["watering"],
                "feed": plant["while_growing"]["feeding"],
            },
            {
                "max_day": 999,
                "label": "Days 36+ · Full Bloom & Deadheading",
                "focus": f"{plant['harvest_or_bloom']['signs']} {plant['harvest_or_bloom']['how_to']}",
                "feed": f"After bloom: {plant['after_growth']['care_storage']}",
            },
        ]

    if cat == "Flowers":  # Perennial flowering shrubs (Rose, Hibiscus, Jasmine, Bougainvillea, Mogra)
        return [
            {
                "max_day": 21,
                "label": "Weeks 1–3 · Settling & New Shoot Flush",
                "focus": "Water at base when top 2–3 cm dries; avoid wetting foliage late.",
                "feed": plant["before_planting"]["compost"],
            },
            {
                "max_day": 50,
                "label": "Weeks 4–7 · Bud Swell & Flower Flush",
                "focus": plant["while_growing"]["watering"],
                "feed": plant["while_growing"]["feeding"],
            },
            {
                "max_day": 999,
                "label": "Week 8+ · Peak Bloom, Pruning & Soil Top-Up",
                "focus": f"{plant['harvest_or_bloom']['signs']} {plant['harvest_or_bloom']['how_to']}",
                "feed": f"After flush: {plant['after_growth']['care_storage']}",
            },
        ]

    if pid in LONG_BULB_VINE_IDS:
        return [
            {
                "max_day": 20,
                "label": "Weeks 1–3 · Early Establishment",
                "focus": "Steady moderate moisture while roots anchor.",
                "feed": plant["before_planting"]["compost"],
            },
            {
                "max_day": 60,
                "label": "Weeks 4–8 · Vine Run / Leaf Build",
                "focus": plant["while_growing"]["watering"],
                "feed": plant["while_growing"]["feeding"],
            },
            {
                "max_day": 999,
                "label": "Weeks 9+ · Bulb/Fruit Ripening & Curing",
                "focus": f"{plant['harvest_or_bloom']['signs']} {plant['after_growth']['care_storage']}",
                "feed": f"Next round: {plant['after_growth']['grow_next']}",
            },
        ]

    # Fruiting vegetables (Tomato, Brinjal, Chilli, Cabbage, Cauliflower, Okra, Cucumber, etc.)
    return [
        {
            "max_day": 14,
            "label": "Weeks 1–2 · Transplant & Root Recovery",
            "focus": "Keep lightly moist; shield fresh transplants from harsh afternoon sun.",
            "feed": plant["before_planting"]["compost"],
        },
        {
            "max_day": 35,
            "label": "Weeks 3–5 · Strong Leaf & Stem Growth",
            "focus": plant["while_growing"]["watering"],
            "feed": "Light diluted compost tea or handful of vermicompost.",
        },
        {
            "max_day": 63,
            "label": "Weeks 6–9 · Flowering & Fruit Set",
            "focus": "Keep soil moisture even so flowers do not drop.",
            "feed": plant["while_growing"]["feeding"],
        },
        {
            "max_day": 999,
            "label": "Weeks 10+ · Ripening, Harvest & Soil Refresh",
            "focus": f"{plant['harvest_or_bloom']['signs']} {plant['harvest_or_bloom']['how_to']}",
            "feed": f"After harvest: {plant['after_growth']['soil_refresh']}",
        },
    ]


def get_current_stage_for_plant(plant: Dict, day_num: int) -> Dict:
    stages = get_plant_growth_stages(plant)
    for stg in stages:
        if day_num <= stg["max_day"]:
            return stg
    return stages[-1]


# ==================== 2. SHARED PROBLEM RECORDS + VIDEOS ====================
PROBLEM_RECORDS: Dict[str, Dict] = {
    "overwatering_root_stress": {
        "title": "Overwatering or Poor Pot Drainage",
        "summary": "Roots sit in wet, low-air soil, causing lower leaves to turn soft yellow and droop even though the pot is wet.",
        "check_first": [
            "Push your finger 3–4 cm deep into the soil—check if it feels soggy or smells sour.",
            "Lift or tilt the pot to verify water drains freely out of the bottom holes.",
            "Inspect lower stems near the soil line for soft dark discoloration.",
        ],
        "do_today": [
            "Pause watering until the top 3 cm of soil feels dry to the touch.",
            "Clear blocked drainage holes and empty any water sitting in the saucer underneath.",
            "Hold off on adding fertilizers until roots recover and drain properly.",
        ],
        "care_plan": [
            {"offset": 0, "title": "Check soil drainage & pause watering", "detail": "Verify bottom holes drain freely and let soggy topsoil breathe."},
            {"offset": 2, "title": "Re-check soil moisture & lower leaves", "detail": "Confirm soil is drying evenly and yellowing has not climbed higher."},
            {"offset": 5, "title": "Resume gentle watering & review recovery", "detail": "Water only when top 2–3 cm feels dry; top-dress lightly with compost if healthy."},
        ],
        "video_url": "https://www.youtube.com/watch?v=16Y7j8Z0l2I",
        "video_title": "How to Water Plants Properly Without Overwatering",
        "guide_steps": [
            "Step 1: Always test 2–3 cm below the surface instead of judging dry surface crust.",
            "Step 2: Ensure at least 20–25% of potting mix is coarse material (compost + sand/cocopeat) so air reaches roots.",
            "Step 3: Water thoroughly until a little drips out the bottom, then wait until topsoil dries before watering again.",
        ],
        "plant_notes": {
            "periwinkle": "Periwinkle (Sadabahar) is especially sensitive to wet feet—let soil dry well between waterings.",
            "portulaca": "Portulaca stores water in fleshy stems; wet soil quickly rots its roots.",
            "papaya": "Never let water pool around a papaya trunk collar—keep soil slightly mounded.",
        },
    },
    "terrace_heat_scorch": {
        "title": "Terrace Heat, West-Sun Glare & Rapid Evaporation",
        "summary": "Strong afternoon/west sun and warm breeze pull moisture out of leaves faster than roots can drink, even with daily watering.",
        "check_first": [
            "Check whether the plant perks back up after sunset or when moved into shade.",
            "Feel the side of the pot in late afternoon—dark plastic or small pots heat up roots rapidly.",
            "Look for crispy, pale, or bleached edges on leaves facing the sun.",
        ],
        "do_today": [
            "Shift the pot so it gets gentle morning sun and afternoon shade (or hang a light shade net/cloth).",
            "Spread a 2–3 cm mulch layer of dry leaves or straw on top of the soil to lock in moisture.",
            "Water deeply early in the morning rather than in scorching midday heat.",
        ],
        "care_plan": [
            {"offset": 0, "title": "Move out of harsh west sun & add dry mulch", "detail": "Shade from afternoon glare and cover bare soil with dry leaves/straw."},
            {"offset": 2, "title": "Check afternoon leaf perkiness", "detail": "Observe at 3 PM whether wilting has eased in the new spot."},
            {"offset": 5, "title": "Review pot size & watering rhythm", "detail": "If soil still dries within hours, consider shifting to a larger clay/light-colored pot."},
        ],
        "video_url": "https://www.youtube.com/watch?v=16Y7j8Z0l2I",
        "video_title": "Protecting Container Plants from Heat & Sun Stress",
        "guide_steps": [
            "Step 1: Morning east sun (8 AM–12 PM) powers growth without baking roots.",
            "Step 2: Bare soil loses water twice as fast—always keep a blanket of dry leaves or straw on top.",
            "Step 3: Group pots together slightly on open terraces so they shade each other's walls.",
        ],
        "plant_notes": {
            "spinach": "Spinach bolts and wilts quickly in hot sun—give it afternoon shade.",
            "coriander": "Coriander prefers morning sun and afternoon shade during warm months.",
            "strawberry": "Keep strawberries cool with clean straw mulch under leaves and fruit.",
        },
    },
    "nitrogen_or_nutrient_shortage": {
        "title": "Nitrogen or General Nutrient Shortage",
        "summary": "Uniform pale green or yellowing on older lower leaves while veins stay similar in color often points to low soil nutrition.",
        "check_first": [
            "Confirm whether yellowing starts on the oldest bottom leaves first while new top leaves stay greener.",
            "Verify soil moisture is normal (neither bone dry nor waterlogged).",
            "Check how long it has been since compost was last added to the pot or bed.",
        ],
        "do_today": [
            "Loosen the top 2 cm of soil gently without hurting surface roots.",
            "Top-dress with 1–2 handfuls of finished compost or vermicompost and water lightly.",
            "Pinch off completely yellow lower leaves so the plant focuses energy on healthy growth.",
        ],
        "care_plan": [
            {"offset": 0, "title": "Top-dress with finished compost / vermicompost", "detail": "Mix 1–2 handfuls into topsoil and water gently."},
            {"offset": 2, "title": "Check whether yellowing has stopped spreading", "detail": "Inspect middle leaves to confirm color stays steady."},
            {"offset": 5, "title": "Review new top leaf color", "detail": "New leaves should emerge deeper green within 5–7 days."},
        ],
        "video_url": "https://www.youtube.com/watch?v=d0x0v0v7x2M",
        "video_title": "Natural Compost Feeding for Container & Garden Plants",
        "guide_steps": [
            "Step 1: Mature compost releases nutrients steadily without burning roots.",
            "Step 2: Heavy feeders (Tomato, Brinjal, Okra, Rose, Hibiscus) need compost top-ups every 3–4 weeks.",
            "Step 3: Avoid overfeeding Cosmos, Marigold, or Bougainvillea, which make leaves instead of flowers.",
        ],
        "plant_notes": {
            "tomato": "Tomatoes are heavy feeders—top-dress with vermicompost every 20 days once flowering starts.",
            "rose": "Roses respond well to monthly vermicompost or aged manure during active bloom.",
        },
    },
    "iron_or_new_leaf_chlorosis": {
        "title": "New-Leaf Yellowing (Micronutrient / Soil pH Lockup)",
        "summary": "Young top leaves turn yellow with green veins, often when soil is overly alkaline, compacted, or watered with very hard water.",
        "check_first": [
            "Look closely at the newest top leaves: are the leaf blades yellow while the veins remain green?",
            "Check if soil feels compacted or crusty on top.",
            "Note whether the plant prefers slightly acidic soil (like Hibiscus, Rose, Citrus, or Strawberry).",
        ],
        "do_today": [
            "Gently aerate the top soil layer and add rich leaf-mold or finished compost.",
            "Ensure excess water drains out completely so salts do not build up in the pot.",
            "Avoid adding wood ash or lime, which raise soil alkalinity further.",
        ],
        "care_plan": [
            {"offset": 0, "title": "Add finished compost / leaf mold & aerate topsoil", "detail": "Improve root oxygen and gentle organic acidity."},
            {"offset": 2, "title": "Flush pot lightly with clean water", "detail": "Let water drain through bottom holes to clear excess mineral salts."},
            {"offset": 5, "title": "Inspect newest emerging leaves", "detail": "Check if fresh growth shows richer green color."},
        ],
        "video_url": "https://www.youtube.com/watch?v=d0x0v0v7x2M",
        "video_title": "Improving Potting Soil Health Naturally",
        "guide_steps": [
            "Step 1: Healthy organic matter helps roots absorb iron and micronutrients naturally.",
            "Step 2: Never add wood ash to acid-loving plants like Hibiscus, Rose, or Strawberry.",
        ],
        "plant_notes": {
            "hibiscus": "Hibiscus frequently shows yellow new leaves in alkaline potting soil—leaf compost helps restore rich green color.",
            "lemon": "Citrus pots benefit from well-drained compost-rich soil without salt buildup.",
        },
    },
    "fungal_leaf_spot_or_mildew": {
        "title": "Fungal Leaf Spot or Powdery Mildew",
        "summary": "Round dark spots (often with yellow halos) or a white powdery coating appear when leaves stay damp in still, humid air.",
        "check_first": [
            "Check whether spots have concentric rings/yellow halos or a dusty white surface coating.",
            "Inspect crowded inner branches where air movement is poor.",
            "Notice if leaves are getting wet during evening watering.",
        ],
        "do_today": [
            "Snip off the most spotted or powdery leaves and throw them in household trash (not your compost pile).",
            "Switch strictly to morning watering at the soil base—keep leaves dry.",
            "Space pots slightly apart so breeze and morning sun dry foliage quickly.",
        ],
        "care_plan": [
            {"offset": 0, "title": "Prune affected leaves & water only at soil base", "detail": "Dispose of diseased leaves away from compost; open up airflow."},
            {"offset": 2, "title": "Inspect surrounding leaves for new spots/powder", "detail": "Verify spread has slowed in drier foliage."},
            {"offset": 5, "title": "Apply mild diluted neem oil if spots persist", "detail": "Spray leaf undersides lightly in early morning or late evening."},
        ],
        "video_url": "https://www.youtube.com/watch?v=egyNJ7xXE-Q",
        "video_title": "Healthy Garden Sanitation & Composting Safe Materials",
        "guide_steps": [
            "Step 1: Wet leaves overnight are the #1 trigger for leaf spots and mildew.",
            "Step 2: Never put diseased leaves into a home compost pile that may not stay hot enough to kill spores.",
        ],
        "plant_notes": {
            "rose": "Black spot on Rose spreads fast from splashed water—mulch soil and remove fallen spotted leaves.",
            "cucumber": "Powdery mildew on Cucumber and Zinnia slows down once crowded lower leaves are thinned.",
        },
    },
    "sap_sucking_pests": {
        "title": "Sap-Sucking Insects (Aphids, Whiteflies, Mealybugs or Mites)",
        "summary": "Tiny soft bugs under leaves or white cottony clusters on stems suck plant sap, causing curled, sticky, or speckled leaves.",
        "check_first": [
            "Flip over 4–5 curled or speckled leaves and inspect along the main vein.",
            "Check tender growing tips and stem joints for white fuzzy clusters (mealybugs) or fine webbing (mites).",
            "Look for ants walking up stems—ants often farm aphids and mealybugs.",
        ],
        "do_today": [
            "Blast pests off sturdy leaves with a firm stream of plain water in the morning.",
            "Wipe visible mealybug clusters off stems using a damp cloth or cotton swab.",
            "Spray leaf undersides with diluted cold-pressed neem oil + a drop of mild liquid soap in evening shade.",
        ],
        "care_plan": [
            {"offset": 0, "title": "Wash/wipe pests & apply diluted neem spray", "detail": "Focus thoroughly on leaf undersides and tender stem joints."},
            {"offset": 2, "title": "Re-inspect leaf undersides for hatching nymphs", "detail": "Wipe or rinse any remaining clusters."},
            {"offset": 5, "title": "Repeat gentle neem spray if pests return", "detail": "Two spaced treatments break the insect life cycle safely."},
        ],
        "video_url": "https://www.youtube.com/watch?v=d0x0v0v7x2M",
        "video_title": "Natural Organic Care & Pest Prevention",
        "guide_steps": [
            "Step 1: Always spray neem oil in the evening—spraying in hot sun can scorch leaves.",
            "Step 2: Marigold planted nearby attracts helpful ladybugs and hoverflies that eat aphids.",
        ],
        "plant_notes": {
            "hibiscus": "Hibiscus tips attract mealybugs—wiping stems early prevents heavy spread.",
            "chilli": "Chilli leaf curl is often driven by tiny mites/thrips on young shoots.",
        },
    },
    "chewing_caterpillars_or_borers": {
        "title": "Chewing Caterpillars, Beetles or Shoot Borers",
        "summary": "Ragged holes in leaves, missing leaf edges, or sudden wilting of a single shoot tip indicate chewing pests.",
        "check_first": [
            "Search leaf undersides and rolled leaves early in the morning for green caterpillars.",
            "Look for dark pellet droppings on lower leaves directly below chewed areas.",
            "Check drooping shoot tips for tiny entry holes.",
        ],
        "do_today": [
            "Hand-pick visible caterpillars and relocate them far from your garden.",
            "Prune off any bored, drooping shoot tip cleanly below the damaged section.",
            "Spray foliage lightly with diluted neem oil to discourage further egg-laying.",
        ],
        "care_plan": [
            {"offset": 0, "title": "Hand-check leaves & prune damaged tips", "detail": "Remove caterpillars and seal/dispose bored tips."},
            {"offset": 2, "title": "Morning leaf inspection for fresh chewing", "detail": "Check for new holes or droppings."},
            {"offset": 5, "title": "Check new shoot growth", "detail": "Confirm new leaves unfurl cleanly without holes."},
        ],
        "video_url": "https://www.youtube.com/watch?v=d0x0v0v7x2M",
        "video_title": "Natural Vegetable & Flower Protection",
        "guide_steps": [
            "Step 1: Early morning inspection catches caterpillars before they hide from midday sun.",
            "Step 2: Fine insect mesh over young cabbage/cauliflower seedlings prevents butterfly eggs.",
        ],
        "plant_notes": {
            "cabbage": "Check inside wrapper leaves of Cabbage and Cauliflower regularly for green caterpillars.",
            "brinjal": "If a single Brinjal tip wilts suddenly, snip it 3 cm below the droop to stop shoot borer.",
        },
    },
    "no_flowers_or_bud_drop": {
        "title": "No Flowers or Buds Dropping Before Opening",
        "summary": "Usually caused by too little direct sunlight, excess nitrogen (all leaves, no blooms), or sudden dry-wet watering swings.",
        "check_first": [
            "Count how many hours of direct sun actually hit the plant (most bloomers/fruiting crops need 5–6+ hours).",
            "Check if the plant has lush dark green leaves but zero flower buds (sign of too much nitrogen).",
            "Check if buds drop right after soil dries out completely or during sudden heat spikes.",
        ],
        "do_today": [
            "Move potted plants to a sunnier spot with at least 5–6 hours of direct light.",
            "Stop high-nitrogen feeds; add potassium-rich organic support (banana peel tea + balanced compost).",
            "Keep watering steady and consistent so buds do not abort from thirst.",
        ],
        "care_plan": [
            {"offset": 0, "title": "Move to 5–6+ hr sun & stabilize watering", "detail": "Adjust light exposure and avoid letting buds dry out."},
            {"offset": 2, "title": "Check soil moisture & existing buds", "detail": "Verify remaining buds look firm rather than yellowing at the stem."},
            {"offset": 5, "title": "Feed light potassium-rich organic boost", "detail": "Apply diluted banana peel soak or balanced vermicompost."},
        ],
        "video_url": "https://www.youtube.com/watch?v=d0x0v0v7x2M",
        "video_title": "Encouraging Flowers & Fruit Set Naturally",
        "guide_steps": [
            "Step 1: Sunlight is the fuel for flowering—shade-grown fruiting plants stay leafy.",
            "Step 2: Bougainvillea and Tomato need steady sun and balanced feeding rather than heavy nitrogen.",
        ],
        "plant_notes": {
            "bougainvillea": "Bougainvillea needs full blazing sun and slightly drier soil between waterings to bloom heavily.",
            "hibiscus": "Hibiscus drops buds quickly if soil dries out or if mealybugs cluster on bud stems.",
        },
    },
    "fruit_drop_or_blossom_end_rot": {
        "title": "Young Fruit Dropping or Dark Bottom Rot",
        "summary": "Small unripe fruits drop from incomplete pollination, heat stress, or uneven watering blocking calcium movement.",
        "check_first": [
            "Check if tiny fruits yellow and fall right after flowers fade (poor pollination or heat stress).",
            "Check if the bottom of developing fruit has a sunken dark leathery patch (blossom-end rot from uneven moisture).",
            "Inspect young fruits for tiny puncture marks (fruit fly sting in gourds/guava).",
        ],
        "do_today": [
            "Water on a steady schedule and mulch soil so moisture never swings wildly.",
            "Gently tap open flowers (Tomato/Chilli) or hand-pollinate morning flowers (Gourds/Pumpkin).",
            "Bag developing gourds or guavas in breathable paper bags if fruit flies are active.",
        ],
        "care_plan": [
            {"offset": 0, "title": "Mulch soil for steady moisture & check pollination", "detail": "Stabilize watering and protect young fruits."},
            {"offset": 2, "title": "Inspect newly set baby fruits", "detail": "Check that tiny fruits stay green and firm at the stem."},
            {"offset": 5, "title": "Top-dress with balanced finished compost", "detail": "Supports steady root uptake during fruit swell."},
        ],
        "video_url": "https://www.youtube.com/watch?v=16Y7j8Z0l2I",
        "video_title": "Steady Watering for Healthy Fruit Development",
        "guide_steps": [
            "Step 1: Blossom-end rot is usually caused by irregular watering preventing calcium transport, not just soil calcium lack.",
            "Step 2: Bees need open morning flowers—avoid spraying anything on open blooms.",
        ],
        "plant_notes": {
            "tomato": "Keep Tomato soil evenly moist and mulch with dry leaves to prevent blossom-end rot.",
            "bottle_gourd": "Wrap marble-sized Bottle Gourd fruits in paper bags to prevent fruit fly stings.",
        },
    },
}


# ==================== 3. AKINATOR-STYLE ADAPTIVE QUESTION TREE ====================
SYMPTOM_CHOICES = {
    "Yellow leaves": "yellow_leaves",
    "Wilting / drooping even after watering": "wilting",
    "Brown or black spots on leaves": "brown_spots",
    "White powdery coating": "white_powder",
    "Tiny insects, webbing, or chewed holes": "insects",
    "No flowers or buds dropping": "no_flowers",
    "Young fruits dropping or rotting at bottom": "fruit_drop",
}

CONDITIONAL_QUESTIONS: Dict[str, List[Dict]] = {
    "yellow_leaves": [
        {
            "id": "cond_yellow_where",
            "text": "Which leaves are turning yellow first?",
            "options": {
                "Older bottom leaves first": "older_bottom",
                "Newest top leaves (with green veins)": "newer_top",
                "All over randomly with spots": "random_spots",
            },
        },
        {
            "id": "cond_yellow_soil",
            "text": "How does the soil feel 3 cm below the surface?",
            "options": {
                "Wet or soggy": "wet",
                "Normal damp, but hasn't been fed in weeks": "normal_hungry",
                "Bone dry and compacted": "dry",
            },
        },
    ],
    "wilting": [
        {
            "id": "cond_wilt_soil",
            "text": "Feel 3 cm deep into the soil right now—is it wet or dry?",
            "options": {
                "Dry or warm—dries out very fast": "dry_fast",
                "Wet / heavy—even though the plant looks droopy": "wet_soggy",
            },
        },
        {
            "id": "cond_wilt_shade",
            "text": "Does the plant perk back up in the evening or in shade?",
            "options": {
                "Yes, recovers in evening / shade": "recovers_shade",
                "No, stays limp all day and night": "stays_limp",
            },
        },
    ],
    "brown_spots": [
        {
            "id": "cond_spots_shape",
            "text": "What do the spots look like?",
            "options": {
                "Round dark spots with yellow edges / rings": "fungal_rings",
                "Crispy dry brown edges along leaf tips": "crispy_edges",
            },
        },
        {
            "id": "cond_spots_wet",
            "text": "Do the leaves often get wet when watering or from humidity?",
            "options": {
                "Yes, leaves get splashed or stay damp": "wet_leaves",
                "No, air is very hot and dry": "hot_dry",
            },
        },
    ],
    "white_powder": [
        {
            "id": "cond_powder_where",
            "text": "Where is the white stuff located?",
            "options": {
                "Dusty white coating on leaf surfaces": "on_leaves",
                "Fuzzy white cottony bugs tucked on stems/joints": "cottony_bugs",
                "White crust on top of soil only": "on_soil",
            },
        },
    ],
    "insects": [
        {
            "id": "cond_insect_type",
            "text": "What damage or pests do you see?",
            "options": {
                "Tiny green/white/black bugs or sticky leaves underneath": "sap_suckers",
                "Holes eaten in leaves or chewed shoot tips": "chewers",
            },
        },
        {
            "id": "cond_insect_where",
            "text": "Where are they mostly hiding?",
            "options": {
                "Underneath leaves or on soft new tips": "undersides",
                "Inside rolled leaves or bored stems": "inside_stems",
            },
        },
    ],
    "no_flowers": [
        {
            "id": "cond_flower_sun",
            "text": "How many hours of direct sunlight does it get?",
            "options": {
                "Less than 4 hours (mostly shade)": "low_sun",
                "5+ hours of good sun, with lots of green leaves": "high_sun_leafy",
                "5+ hours of sun, buds form then fall off": "buds_falling",
            },
        },
    ],
    "fruit_drop": [
        {
            "id": "cond_fruit_stage",
            "text": "When are the fruits dropping or failing?",
            "options": {
                "Tiny baby fruits yellow and drop right after flowering": "tiny_drop",
                "Growing fruits get a dark sunken bottom or sting mark": "bottom_rot_or_sting",
            },
        },
    ],
}


def build_question_flow(symptom_key: Optional[str]) -> List[Dict]:
    """Dynamically builds the 7-9 question sequence based on the chosen symptom."""
    base_questions = [
        {
            "id": "q_plant",
            "text": "1. Which plant needs help?",
            "type": "plant_select",
        },
        {
            "id": "q_symptom",
            "text": "2. What main sign did you notice first?",
            "type": "choice",
            "options": SYMPTOM_CHOICES,
        },
    ]

    # Insert symptom-specific Akinator follow-up questions right after symptom!
    cond_list = CONDITIONAL_QUESTIONS.get(symptom_key or "", [])
    step_num = 3
    dynamic_questions = list(base_questions)
    for cq in cond_list:
        dynamic_questions.append(
            {
                "id": cq["id"],
                "text": f"{step_num}. {cq['text']}",
                "type": "choice",
                "options": cq["options"],
            }
        )
        step_num += 1

    # Environment & care context questions
    env_questions = [
        {
            "id": "q_location",
            "text": f"{step_num}. Where is this plant growing?",
            "type": "choice",
            "options": {
                "Open terrace / rooftop": "terrace",
                "Sunny balcony or yard": "balcony_yard",
                "Shaded corner / indoors": "shade",
            },
        },
        {
            "id": "q_sun_dir",
            "text": f"{step_num + 1}. Which direction does the strongest sun hit it?",
            "type": "choice",
            "options": {
                "West / South-West (strong hot afternoon sun)": "west_hot",
                "East / North-East (gentle morning sun)": "east_morning",
                "Mostly blocked / low direct sun": "low_sun",
            },
        },
        {
            "id": "q_water_habit",
            "text": f"{step_num + 2}. How often is it watered right now?",
            "type": "choice",
            "options": {
                "Once or twice every day": "daily",
                "Every 2–3 days when topsoil feels dry": "moderate",
                "Only occasionally when I remember": "infrequent",
            },
        },
        {
            "id": "q_pot_drainage",
            "text": f"{step_num + 3}. What is the pot or bed drainage like?",
            "type": "choice",
            "options": {
                "Small or dark terrace pot, drains fast": "small_fast",
                "Medium/large pot or bed with good drainage": "good_drainage",
                "Heavy soil or slow drainage": "slow_drainage",
            },
        },
    ]
    dynamic_questions.extend(env_questions)
    return dynamic_questions


# ==================== 4. STRUCTURED PLANT-SPECIFIC DIAGNOSIS ENGINE ====================
def diagnose_plant(plant_id: str, answers: Dict[str, str]) -> Dict:
    """
    1. Load selected plant profile.
    2. Evaluate symptom + Akinator conditional answers + environment.
    3. Rank likely causes honestly (never claiming 100% certainty).
    4. Attach plant-specific notes, care plan (Today, +2d, +5d), and video guide.
    """
    plant = next((p for p in PLANTS_DB if p["id"] == plant_id), PLANTS_DB[0])
    symptom = answers.get("q_symptom", "yellow_leaves")
    loc = answers.get("q_location", "balcony_yard")
    sun_dir = answers.get("q_sun_dir", "east_morning")
    water_habit = answers.get("q_water_habit", "moderate")
    drainage = answers.get("q_pot_drainage", "good_drainage")

    scores: Dict[str, float] = {k: 0.0 for k in PROBLEM_RECORDS}

    # Symptom + conditional scoring
    if symptom == "yellow_leaves":
        y_where = answers.get("cond_yellow_where", "older_bottom")
        y_soil = answers.get("cond_yellow_soil", "normal_hungry")
        if y_where == "newer_top":
            scores["iron_or_new_leaf_chlorosis"] += 6.0
        elif y_where == "older_bottom":
            scores["nitrogen_or_nutrient_shortage"] += 4.5
            scores["overwatering_root_stress"] += 3.5
        else:
            scores["fungal_leaf_spot_or_mildew"] += 4.0

        if y_soil == "wet" or drainage == "slow_drainage" or water_habit == "daily":
            scores["overwatering_root_stress"] += 4.0
        elif y_soil == "normal_hungry":
            scores["nitrogen_or_nutrient_shortage"] += 3.5
        elif y_soil == "dry":
            scores["terrace_heat_scorch"] += 3.5

    elif symptom == "wilting":
        w_soil = answers.get("cond_wilt_soil", "dry_fast")
        w_shade = answers.get("cond_wilt_shade", "recovers_shade")
        if w_soil == "dry_fast" or loc == "terrace" or sun_dir == "west_hot" or drainage == "small_fast":
            scores["terrace_heat_scorch"] += 6.5
        if w_shade == "recovers_shade":
            scores["terrace_heat_scorch"] += 3.0
        if w_soil == "wet_soggy" or drainage == "slow_drainage":
            scores["overwatering_root_stress"] += 7.0

    elif symptom == "brown_spots":
        s_shape = answers.get("cond_spots_shape", "fungal_rings")
        s_wet = answers.get("cond_spots_wet", "wet_leaves")
        if s_shape == "fungal_rings" or s_wet == "wet_leaves":
            scores["fungal_leaf_spot_or_mildew"] += 7.0
        if s_shape == "crispy_edges" or sun_dir == "west_hot" or loc == "terrace":
            scores["terrace_heat_scorch"] += 5.5

    elif symptom == "white_powder":
        p_where = answers.get("cond_powder_where", "on_leaves")
        if p_where == "cottony_bugs":
            scores["sap_sucking_pests"] += 8.0
        else:
            scores["fungal_leaf_spot_or_mildew"] += 7.5

    elif symptom == "insects":
        i_type = answers.get("cond_insect_type", "sap_suckers")
        if i_type == "chewers":
            scores["chewing_caterpillars_or_borers"] += 8.0
        else:
            scores["sap_sucking_pests"] += 8.0

    elif symptom == "no_flowers":
        f_sun = answers.get("cond_flower_sun", "low_sun")
        scores["no_flowers_or_bud_drop"] += 7.5
        if f_sun == "low_sun" or sun_dir == "low_sun":
            scores["no_flowers_or_bud_drop"] += 2.5
        if loc == "terrace" and sun_dir == "west_hot":
            scores["terrace_heat_scorch"] += 3.0

    elif symptom == "fruit_drop":
        scores["fruit_drop_or_blossom_end_rot"] += 8.0
        if loc == "terrace" or sun_dir == "west_hot":
            scores["terrace_heat_scorch"] += 2.5

    # Plant-specific sensitivity adjustments
    if plant["id"] in {"periwinkle", "portulaca", "papaya", "bougainvillea"}:
        scores["overwatering_root_stress"] += 1.2
    if plant["id"] in {"spinach", "coriander", "strawberry", "pansy"} and (loc == "terrace" or sun_dir == "west_hot"):
        scores["terrace_heat_scorch"] += 1.8
    if plant["id"] in {"hibiscus", "rose", "lemon", "orange"} and symptom == "yellow_leaves":
        scores["iron_or_new_leaf_chlorosis"] += 1.2

    ranked_keys = sorted(scores.keys(), key=lambda k: scores[k], reverse=True)
    primary_key = ranked_keys[0]
    secondary_keys = [k for k in ranked_keys[1:4] if scores[k] > 0.5]

    primary = PROBLEM_RECORDS[primary_key]
    plant_specific_note = primary["plant_notes"].get(
        plant["id"],
        f"For {plant['name']} ({plant['category']}): {plant['while_growing']['problems']} {plant['while_growing']['watering']}",
    )

    possible_causes = [primary["title"]] + [PROBLEM_RECORDS[k]["title"] for k in secondary_keys]
    if symptom == "yellow_leaves":
        possible_causes.append("Natural ageing of the oldest bottom 1–2 leaves")

    return {
        "plant": plant,
        "primary_key": primary_key,
        "headline": primary["title"],
        "summary": primary["summary"],
        "plant_specific_note": plant_specific_note,
        "possible_causes": possible_causes[:4],
        "check_first": primary["check_first"],
        "do_today": primary["do_today"],
        "care_plan": primary["care_plan"],
        "video_url": primary["video_url"],
        "video_title": primary["video_title"],
        "guide_steps": primary["guide_steps"],
    }
