"""
Multi-Country Architectural & Structural Standards Registry:
Supports India (NBC 2016), USA (IRC / IBC), UK (Building Regs) & Austria (OIB / ÖNORM).
Provides wall assemblies, floor heights, pitched gable roof specs, units & currency rates.
"""

SQFT_TO_SQM = 0.092903

REGIONAL_PROFILES = {
    "India (NBC 2016)": {
        "code": "NBC 2016 (India)",
        "unit_system": "Imperial",
        "area_unit": "sq.ft",
        "currency": "₹",
        "default_rate": 1850,
        "rate_min": 800,
        "rate_max": 5000,
        "rate_step": 50,
        "ext_wall_ft": 0.75,      # 9" (230mm) Brickwork
        "int_wall_ft": 0.375,     # 4.5" (115mm) Partition
        "floor_h_ft": 10.0,       # 10'-0" floor-to-floor
        "roof_type": "Flat RCC",
        "roof_pitch_deg": 0.0,
        "eave_overhang_ft": 0.0,
        "ext_wall_mat": "Brickwork Wall 230mm",
        "int_wall_mat": "Partition Wall 115mm",
        "roof_mat": "Slab Concrete Grey",
        "wall_hex": "#E5E7EB",
        "roof_hex": "#9EA7B3",
        "default_setbacks": {"east": 4.0, "north": 3.0, "west": 3.0, "south": 3.25},
        "summary": "RCC Frame + 230mm Brick Walls, Flat Terrace with Parapet, Pergola & Solar PV",
    },
    "USA (IRC / IBC)": {
        "code": "IRC / IBC (USA)",
        "unit_system": "Imperial",
        "area_unit": "sq.ft",
        "currency": "$",
        "default_rate": 220,
        "rate_min": 100,
        "rate_max": 600,
        "rate_step": 10,
        "ext_wall_ft": 0.55,      # 2x6 Timber Stud + Sheathing + Siding (~6.6")
        "int_wall_ft": 0.375,     # 2x4 Timber Stud + Drywall (4.5")
        "floor_h_ft": 9.5,        # 9'-6" floor-to-floor
        "roof_type": "Pitched Gable",
        "roof_pitch_deg": 30.0,   # Classic 7:12 American pitch
        "eave_overhang_ft": 2.0,
        "ext_wall_mat": "Timber Stud Siding",
        "int_wall_mat": "Partition Wall 115mm",
        "roof_mat": "Asphalt Roof Shingles",
        "wall_hex": "#F3EDE2",
        "roof_hex": "#374151",
        "default_setbacks": {"east": 5.0, "north": 4.0, "west": 4.0, "south": 4.0},
        "summary": "2x6 Timber Stud Framing, 30° Asphalt Shingle Gable Roof, 2'-0\" Eaves & Chimney",
    },
    "UK (Building Regs)": {
        "code": "UK Building Regs (Part A-M)",
        "unit_system": "Metric",
        "area_unit": "m²",
        "currency": "£",
        "default_rate": 2400,
        "rate_min": 1200,
        "rate_max": 6000,
        "rate_step": 100,
        "ext_wall_ft": 0.984,     # 300mm Insulated Brick-Block Cavity Wall
        "int_wall_ft": 0.328,     # 100mm Internal Stud/Block Wall
        "floor_h_ft": 8.85,       # 2.70m floor-to-floor
        "roof_type": "Pitched Gable",
        "roof_pitch_deg": 38.0,   # Traditional UK pitched slate roof
        "eave_overhang_ft": 1.5,
        "ext_wall_mat": "UK Red Brick Cavity",
        "int_wall_mat": "Partition Wall 115mm",
        "roof_mat": "UK Slate Roof",
        "wall_hex": "#B86B52",
        "roof_hex": "#475569",
        "default_setbacks": {"east": 4.5, "north": 3.5, "west": 3.5, "south": 3.5},
        "summary": "300mm Insulated Brick Cavity Walls, 38° Natural Slate Pitched Roof & Metric Areas (m²)",
    },
    "Austria (OIB / ÖNORM)": {
        "code": "OIB-Richtlinien / ÖNORM (Austria)",
        "unit_system": "Metric",
        "area_unit": "m²",
        "currency": "€",
        "default_rate": 2900,
        "rate_min": 1500,
        "rate_max": 7500,
        "rate_step": 100,
        "ext_wall_ft": 1.312,     # 400mm High-Thermal Brick / CLT Passive Wall
        "int_wall_ft": 0.394,     # 120mm Solid Partition Wall
        "floor_h_ft": 9.2,        # 2.80m floor-to-floor
        "roof_type": "Pitched Gable",
        "roof_pitch_deg": 42.0,   # Steep Alpine snow-load gable roof
        "eave_overhang_ft": 3.0,  # Deep Alpine overhanging eaves
        "ext_wall_mat": "Alpine White Stucco",
        "int_wall_mat": "Partition Wall 115mm",
        "roof_mat": "Alpine Terracotta Tile",
        "wall_hex": "#F8FAFC",
        "roof_hex": "#B43E26",
        "default_setbacks": {"east": 5.0, "north": 4.0, "west": 4.0, "south": 4.5},
        "summary": "400mm Passive-House Thermal Walls, 42° Alpine Terracotta Roof & Deep Snow Eaves",
    },
}


def get_region_profile(region_name: str) -> dict:
    return REGIONAL_PROFILES.get(region_name, REGIONAL_PROFILES["India (NBC 2016)"])


def convert_boq_for_region(boq_sqft: dict, region_name: str, regional_rate: float) -> dict:
    """Adapts BOQ areas and cost dynamically to Imperial (sq.ft) or Metric (m²) and local currency."""
    prof = get_region_profile(region_name)
    is_metric = prof["unit_system"] == "Metric"
    cur = prof["currency"]

    plot_sqft = float(boq_sqft.get("Plot Area (sq.ft)", 0))
    built_sqft = float(boq_sqft.get("Built-up Area (sq.ft)", 0))
    carpet_sqft = float(boq_sqft.get("RERA Carpet Area (sq.ft)", 0))

    if is_metric:
        plot_val = round(plot_sqft * SQFT_TO_SQM, 2)
        built_val = round(built_sqft * SQFT_TO_SQM, 2)
        carpet_val = round(carpet_sqft * SQFT_TO_SQM, 2)
        est_cost = round(built_val * regional_rate)
        return {
            "Building Code": prof["code"],
            "Plot Area (m²)": plot_val,
            "Built-up Area (m²)": built_val,
            "Net Usable Area (m²)": carpet_val,
            f"Estimated Civil Cost ({cur})": est_cost,
            "Concrete / Cement (Bags)": boq_sqft.get("Cement (Bags)", 0),
            "Structural Steel (MT)": boq_sqft.get("Steel (MT)", 0),
            "Masonry / Wall Units": boq_sqft.get("Bricks (Nos)", 0),
        }
    else:
        est_cost = round(built_sqft * regional_rate)
        out = dict(boq_sqft)
        out.pop("Estimated Civil Cost (₹)", None)
        return {
            "Building Code": prof["code"],
            "Plot Area (sq.ft)": plot_sqft,
            "Built-up Area (sq.ft)": built_sqft,
            "Net Carpet Area (sq.ft)": carpet_sqft,
            f"Estimated Civil Cost ({cur})": est_cost,
            "Cement (Bags)": boq_sqft.get("Cement (Bags)", 0),
            "Steel (MT)": boq_sqft.get("Steel (MT)", 0),
            "Bricks / Blocks (Nos)": boq_sqft.get("Bricks (Nos)", 0),
        }