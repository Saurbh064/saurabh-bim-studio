"""
Architectural Standards Rulebook:
- National Building Code of India (NBC 2016, Part 3)
- Neufert Architects' Data
- UDCPR Maharashtra Residential & Mixed-Use Norms
"""

NBC_MIN_DIMS_FT = {
    "bedroom": {"min_w": 7.9, "min_area": 102.0, "label": "Habitable Bedroom (NBC >= 9.5 sq.m)"},
    "living": {"min_w": 7.9, "min_area": 102.0, "label": "Living / Dining (NBC >= 9.5 sq.m)"},
    "kitchen": {"min_w": 5.9, "min_area": 54.0, "label": "Kitchen (NBC >= 5.0 sq.m)"},
    "toilet": {"min_w": 3.9, "min_area": 19.4, "label": "Bath / WC (NBC >= 1.8 sq.m)"},
    "classroom": {"min_w": 9.0, "min_area": 120.0, "label": "Classroom (Play School Norm)"},
    "corridor": {"min_w": 3.3, "min_area": 0.0, "label": "Circulation Corridor (NBC >= 1.0m)"},
    "parking": {"min_w": 8.2, "min_area": 120.0, "label": "Car Bay (NBC >= 2.5m x 4.5m)"},
}


def get_nbc_setbacks(plot_w: float, plot_l: float, is_corner: bool = False, custom_setbacks: dict = None):
    """Returns BEP-specified setbacks if provided, else calculates UDCPR/NBC standard setbacks."""
    if custom_setbacks:
        return {
            "east": float(custom_setbacks.get("east", 4.0)),
            "west": float(custom_setbacks.get("west", 3.0)),
            "north": float(custom_setbacks.get("north", 3.0)),
            "south": float(custom_setbacks.get("south", 3.0 if is_corner else 2.5)),
        }

    area = plot_w * plot_l
    if area <= 800:
        sb = {"east": 3.0, "west": 2.0, "north": 2.0, "south": 2.0}
    elif area <= 1500:
        sb = {"east": 4.5, "west": 3.0, "north": 2.5, "south": 2.5}
    else:
        sb = {"east": 5.0, "west": 3.0, "north": 3.0, "south": 3.0}

    if is_corner:
        sb["south"] = max(sb["south"], 3.0)
    return sb


def validate_nbc_compliance(room_records: list):
    """
    Audits every generated room against NBC 2016 minimum width & area rules.
    Each record: {"name": str, "type": str, "w": float, "l": float}
    """
    report = []
    passed = 0
    for rec in room_records:
        rtype = rec.get("type", "")
        if rtype not in NBC_MIN_DIMS_FT:
            continue
        rule = NBC_MIN_DIMS_FT[rtype]
        w_val = min(rec["w"], rec["l"])
        area = round(rec["w"] * rec["l"], 1)
        ok_w = w_val >= (rule["min_w"] - 0.15)
        ok_a = area >= (rule["min_area"] - 2.0)
        status = "PASS" if (ok_w and ok_a) else "CHECK"
        if status == "PASS":
            passed += 1
        report.append({
            "Room": rec["name"],
            "Size (ft)": f"{rec['w']:.1f}' x {rec['l']:.1f}'",
            "Area (sq.ft)": area,
            "NBC Rule": rule["label"],
            "Status": status,
        })
    return report, passed, len(report)