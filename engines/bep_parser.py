import json
import re
from pypdf import PdfReader
from google import genai

SAMPLE_MIXED_USE_BEP = """
FINAL BIM EXECUTION PLAN (BEP) - Premium Mixed Use Corner Building
Total Plot Size: 33 ft x 67 ft, East Facing Corner Plot (East 20 ft Road, South 20 ft Road)
Setbacks: East 4 ft, North 3 ft, West 3 ft, South 3 ft. Balcony Projection: East 3 ft, South 3 ft.
Floors: Ground Floor (Parking, Security Room, Washroom, SW 6-Pax Lift & 5ft Staircase),
First Floor (Play School: Reception, Kids Play Zone, 2 Smart Classrooms, Pantry, Kids Washroom, Staff Room),
Second & Third Floor (Two Independent 1BHK Units with Utility & Balcony),
Terrace Floor (Pergola Seating, Green Landscape, Walking Path, Drying Area, South-Facing Solar Panels).
"""

DEFAULT_SPEC = {
    "project_type": "Mixed Use",
    "bhk": "2BHK",
    "plot_w": 33.0,
    "plot_l": 67.0,
    "facing": "East",
    "corner_plot": True,
    "setbacks": {"east": 4.0, "north": 3.0, "west": 3.0, "south": 3.0},
    "balcony_proj": 3.0,
    "front_parking": True,
    "attached_toilet": True,
    "layers": {
        "wall_ext": {"name": "A-WALL-EXT", "color": 1},
        "wall_int": {"name": "A-WALL-INT", "color": 4},
        "column": {"name": "S-COLS-CONC", "color": 5},
        "door": {"name": "A-DOOR", "color": 2},
        "window": {"name": "A-WIND", "color": 3},
        "fixture": {"name": "A-FURN-FIX", "color": 6},
        "balcony": {"name": "A-BALC-PROJ", "color": 30},
        "mep": {"name": "M-PLMB-SHFT", "color": 140},
        "solar": {"name": "E-SOLAR-PV", "color": 50},
    },
}


def extract_text_from_pdf(pdf_file):
    reader = PdfReader(pdf_file)
    text = ""
    for page in reader.pages[:25]:
        text += (page.extract_text() or "") + "\n"
    return text


def smart_regex_extract(doc_text: str):
    spec = json.loads(json.dumps(DEFAULT_SPEC))
    low = doc_text.lower()

    dim_match = re.search(r"(\d{2,3}(?:\.\d+)?)\s*(?:ft|feet|')?\s*[x×\*by]+\s*(\d{2,3}(?:\.\d+)?)", low)
    if dim_match:
        spec["plot_w"] = float(dim_match.group(1))
        spec["plot_l"] = float(dim_match.group(2))

    for f in ["east", "west", "north", "south"]:
        if f"{f} facing" in low or f"facing: {f}" in low or f"facing {f}" in low:
            spec["facing"] = f.capitalize()
            break

    spec["corner_plot"] = "corner" in low
    is_mixed = any(k in low for k in ["mixed use", "mixed-use", "play school", "commercial", "terrace", "6 passenger lift", "lift lobby"])
    if is_mixed:
        spec["project_type"] = "Mixed Use"
    else:
        spec["project_type"] = "Residential"
        if "3bhk" in low or "3 bhk" in low:
            spec["bhk"] = "3BHK"
        elif "1bhk" in low or "1 bhk" in low:
            spec["bhk"] = "1BHK"
        else:
            spec["bhk"] = "2BHK"

    # Extract explicit setbacks if mentioned
    for side in ["east", "west", "north", "south"]:
        m = re.search(rf"{side}[^\n\d]{{0,25}}(\d+(?:\.\d+)?)\s*(?:ft|feet|')", low)
        if m and float(m.group(1)) <= 15.0:
            spec["setbacks"][side] = float(m.group(1))

    bal_m = re.search(r"balcony[^\n\d]{0,30}(\d+(?:\.\d+)?)\s*(?:ft|feet|')", low)
    if bal_m and float(bal_m.group(1)) <= 6.0:
        spec["balcony_proj"] = float(bal_m.group(1))

    if spec["corner_plot"]:
        spec["setbacks"]["south"] = max(spec["setbacks"]["south"], spec["balcony_proj"])

    spec["front_parking"] = any(k in low for k in ["parking", "stilt", "sit-out", "porch"])
    spec["attached_toilet"] = any(k in low for k in ["attached", "en-suite", "master toilet"])
    return spec


def parse_full_bep_and_brief(doc_text: str, api_key: str = None):
    if not doc_text.strip():
        return DEFAULT_SPEC, "Loaded Standard Mixed-Use Corner BEP (33' x 67' East Facing)"

    if not api_key:
        spec = smart_regex_extract(doc_text)
        tag = spec["project_type"] if spec["project_type"] == "Mixed Use" else f"Residential {spec['bhk']}"
        return spec, f"✅ Extracted BEP: {tag} | {spec['plot_w']:.0f}' x {spec['plot_l']:.0f}' | {spec['facing']} Facing"

    try:
        client = genai.Client(api_key=api_key)
        prompt = f"""
        You are a Principal Architect & Senior BIM Manager following NBC 2016 and ISO 19650.
        Read this BEP / Client Brief PDF and extract exact architectural parameters into valid JSON:
        {{
          "project_type": "Mixed Use" or "Residential",
          "bhk": "1BHK" or "2BHK" or "3BHK",
          "plot_w": 33.0,
          "plot_l": 67.0,
          "facing": "East" or "North" or "West" or "South",
          "corner_plot": true,
          "setbacks": {{"east": 4.0, "north": 3.0, "west": 3.0, "south": 3.0}},
          "balcony_proj": 3.0,
          "front_parking": true,
          "attached_toilet": true,
          "layers": {{
            "wall_ext": {{"name": "A-WALL-EXT", "color": 1}},
            "wall_int": {{"name": "A-WALL-INT", "color": 4}},
            "column": {{"name": "S-COLS-CONC", "color": 5}},
            "door": {{"name": "A-DOOR", "color": 2}},
            "window": {{"name": "A-WIND", "color": 3}},
            "fixture": {{"name": "A-FURN-FIX", "color": 6}},
            "balcony": {{"name": "A-BALC-PROJ", "color": 30}},
            "mep": {{"name": "M-PLMB-SHFT", "color": 140}},
            "solar": {{"name": "E-SOLAR-PV", "color": 50}}
          }}
        }}
        DOCUMENT:
        {doc_text[:15000]}
        """
        resp = client.models.generate_content(model="gemini-2.5-flash", contents=prompt)
        raw = resp.text.strip().replace("```json", "").replace("```", "").strip()
        parsed = json.loads(raw)
        if parsed.get("corner_plot"):
            parsed.setdefault("setbacks", {})["south"] = max(
                float(parsed["setbacks"].get("south", 3.0)), float(parsed.get("balcony_proj", 3.0))
            )
        return parsed, f"✅ Gemini AI Parsed BEP: {parsed['project_type']} ({parsed['plot_w']}' x {parsed['plot_l']}')"
    except Exception:
        spec = smart_regex_extract(doc_text)
        return spec, f"✅ Extracted BEP: {spec['project_type']} | {spec['plot_w']:.0f}' x {spec['plot_l']:.0f}'"
        