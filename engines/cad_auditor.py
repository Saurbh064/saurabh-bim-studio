import ezdxf
import os

VALID_LINEWEIGHTS = [0, 5, 9, 13, 15, 18, 20, 25, 30, 35, 40, 50, 53, 60, 70, 80, 90, 100]

def closest_lw(lw):
    return min(VALID_LINEWEIGHTS, key=lambda x: abs(x - int(lw)))

def create_bep_template_dxf(bep_rules: dict, output_path="outputs/BEP_Compliant_Template.dxf"):
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    doc = ezdxf.new("R2018")
    doc.header["$INSUNITS"] = bep_rules.get("insunits_code", 4)
    msp = doc.modelspace()

    for lyr in bep_rules.get("layers", []):
        name = lyr["name"]
        color = int(lyr.get("color", 7))
        lw = closest_lw(lyr.get("lineweight", 15))
        if name not in doc.layers:
            doc.layers.add(name, color=color, lineweight=lw)

    # Add a legend preview inside Model Space so user sees all layers immediately
    y_pos = 0
    for lyr in bep_rules.get("layers", []):
        msp.add_line((0, y_pos), (50, y_pos), dxfattribs={"layer": lyr["name"]})
        msp.add_text(
            f"LAYER: {lyr['name']} ({lyr['category'].upper()})",
            dxfattribs={"layer": lyr["name"], "height": 2.0, "insert": (55, y_pos - 0.8)},
        )
        y_pos -= 8

    doc.saveas(output_path)
    return output_path

def audit_and_fix_dxf(input_dxf_path: str, bep_rules: dict, output_path="outputs/BEP_Fixed_Drawing.dxf"):
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    doc = ezdxf.readfile(input_dxf_path)
    msp = doc.modelspace()

    target_layers = {l["category"]: l for l in bep_rules.get("layers", [])}
    
    # Ensure all BEP layers exist in document
    for lyr in bep_rules.get("layers", []):
        if lyr["name"] not in doc.layers:
            doc.layers.add(lyr["name"], color=int(lyr.get("color", 7)), lineweight=closest_lw(lyr.get("lineweight", 15)))

    # Keyword mapping to detect non-standard layer names
    keyword_map = {
        "wall_ext": ["ext", "outer", "wall-full", "wall_1", "walls"],
        "wall_int": ["int", "part", "inner", "prtn", "wall_2"],
        "door": ["door", "dr", "swing"],
        "window": ["win", "wnd", "glaz"],
        "column": ["col", "str", "pillar"],
        "text": ["text", "txt", "anno", "label", "room"],
        "dim": ["dim", "meas", "plot"],
    }

    audit_log = []
    renamed_entities = 0

    for entity in msp:
        old_layer = entity.dxf.layer
        old_lower = old_layer.lower()
        
        # Skip if already matching BEP layer name
        if any(old_layer == l["name"] for l in bep_rules.get("layers", [])):
            continue

        matched_cat = None
        for cat, keywords in keyword_map.items():
            if any(kw in old_lower for kw in keywords):
                matched_cat = cat
                break

        if matched_cat and matched_cat in target_layers:
            new_layer_name = target_layers[matched_cat]["name"]
            entity.dxf.layer = new_layer_name
            renamed_entities += 1
            entry = f"'{old_layer}'  --->  '{new_layer_name}'"
            if entry not in audit_log:
                audit_log.append(entry)

    doc.saveas(output_path)
    return output_path, audit_log, renamed_entities