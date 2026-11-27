import ezdxf
from ezdxf.addons import Importer
import os
from engines.nbc_standards import get_nbc_setbacks
from engines.qc_healer import run_automated_qc_and_heal
from engines.elevation_dims import add_plan_auto_dimensions, generate_front_elevation_dxf
from engines.section_generator import generate_section_aa_dxf


def fmt_ft_in(feet_val):
    total_inches = round(feet_val * 12)
    ft = total_inches // 12
    inch = total_inches % 12
    return f"{ft}'-{inch}\""


def safe_bay_span(y_min, y_max, width, col_ys, clearance=0.9):
    """Places a sliding door cleanly between structural columns with zero overlap."""
    mid = (y_min + y_max) / 2.0
    start = max(y_min + 0.5, min(y_max - width - 0.5, mid - width / 2.0))

    def hits_col(s):
        return any((s - clearance) <= cy <= (s + width + clearance) for cy in col_ys)

    if not hits_col(start):
        return (start, start + width)

    cur = y_min + 0.5
    while cur + width <= y_max - 0.5:
        if not hits_col(cur):
            return (cur, cur + width)
        cur += 0.5
    return (start, start + width)


def generate_plan_option(
    plot_w=33.0,
    plot_l=67.0,
    facing="East",
    option="Ground Floor (Parking + Core)",
    output_path="outputs/bep_floor_plan.dxf",
    front_parking=True,
    attached_toilet=False,
    custom_layers=None,
    project_type="Mixed Use",
    bhk="2BHK",
    corner_plot=True,
    setbacks=None,
    balcony_proj=3.0,
):
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    doc = ezdxf.new("R2018")
    doc.header["$INSUNITS"] = 2  # Feet
    msp = doc.modelspace()

    lyr_cfg = custom_layers or {}
    L_PLOT = "A-PLOT-BDRY"
    L_WEXT = lyr_cfg.get("wall_ext", {}).get("name", "A-WALL-EXT")
    L_WINT = lyr_cfg.get("wall_int", {}).get("name", "A-WALL-INT")
    L_COLS = lyr_cfg.get("column", {}).get("name", "S-COLS-CONC")
    L_DOOR = lyr_cfg.get("door", {}).get("name", "A-DOOR")
    L_WIND = lyr_cfg.get("window", {}).get("name", "A-WIND")
    L_FIXT = lyr_cfg.get("fixture", {}).get("name", "A-FURN-FIX")
    L_BALC = lyr_cfg.get("balcony", {}).get("name", "A-BALC-PROJ")
    L_MEP = lyr_cfg.get("mep", {}).get("name", "M-PLMB-SHFT")
    L_SOLAR = lyr_cfg.get("solar", {}).get("name", "E-SOLAR-PV")
    L_GREEN = "L-LANDSCAPE"
    L_TEXT = "A-TEXT-ROOM"
    L_DIM = "A-DIM"

    layer_defs = [
        (L_PLOT, 7, 35),
        (L_WEXT, 1, 30),
        (L_WINT, 4, 18),
        (L_COLS, 5, 35),
        (L_DOOR, 2, 15),
        (L_WIND, 3, 15),
        (L_FIXT, 6, 13),
        (L_BALC, 30, 15),
        (L_MEP, 140, 15),
        (L_SOLAR, 50, 18),
        (L_GREEN, 92, 15),
        (L_TEXT, 7, 15),
        (L_DIM, 8, 9),
    ]
    for name, color, lw in layer_defs:
        if name not in doc.layers:
            doc.layers.add(name, color=color, lineweight=lw)

    # 1. Plot Boundary & Adjacent Roads (Clear of Bottom Auto-Dimension Chains)
    msp.add_lwpolyline([(0, 0), (plot_w, 0), (plot_w, plot_l), (0, plot_l), (0, 0)], dxfattribs={"layer": L_PLOT})
    if facing == "East" or corner_plot:
        msp.add_text("20'-0\" WIDE EAST ROAD", dxfattribs={"layer": L_DIM, "height": 0.60, "rotation": 90, "insert": (plot_w + 1.8, plot_l * 0.35)})
    if corner_plot or facing == "South":
        msp.add_text("20'-0\" WIDE SOUTH ROAD (CORNER PLOT)", dxfattribs={"layer": L_DIM, "height": 0.60, "insert": (plot_w * 0.12, -5.6)})

    # 2. NBC / BEP Setbacks
    sb = get_nbc_setbacks(plot_w, plot_l, is_corner=corner_plot, custom_setbacks=setbacks)
    if corner_plot:
        sb["south"] = max(sb["south"], balcony_proj + 0.25)
    if project_type == "Residential" and front_parking:
        sb["east"] = max(sb["east"], 8.5)

    bx0, by0 = sb["west"], sb["south"]
    bx1, by1 = plot_w - sb["east"], plot_l - sb["north"]
    builtup_w, builtup_l = bx1 - bx0, by1 - by0

    w_ext = 0.75
    w_int = 0.375
    ix0, iy0 = bx0 + w_ext, by0 + w_ext
    ix1, iy1 = bx1 - w_ext, by1 - w_ext
    iw, il = ix1 - ix0, iy1 - iy0

    plan_state = {
        "columns": [],
        "windows": [],
        "door_zones": [],
        "parking_bays": [],
        "rooms": [],
        "wall_segments": [],
        "room_records": [],
    }

    def draw_h_wall(x0, x1, yb, t=w_int, layer=L_WINT, gaps=None):
        yt = yb + t
        if not gaps:
            msp.add_lwpolyline([(x0, yb), (x1, yb), (x1, yt), (x0, yt), (x0, yb)], dxfattribs={"layer": layer})
            plan_state["wall_segments"].append((x0, yb, x1, yt))
            return
        cur_x = x0
        for gx0, gx1 in sorted(gaps):
            plan_state["door_zones"].append((gx0 - 0.3, yb - 0.3, gx1 + 0.3, yt + 0.3))
            if gx0 > cur_x + 0.05:
                msp.add_lwpolyline([(cur_x, yb), (gx0, yb), (gx0, yt), (cur_x, yt), (cur_x, yb)], dxfattribs={"layer": layer})
                plan_state["wall_segments"].append((cur_x, yb, gx0, yt))
            cur_x = max(cur_x, gx1)
        if x1 > cur_x + 0.05:
            msp.add_lwpolyline([(cur_x, yb), (x1, yb), (x1, yt), (cur_x, yt), (cur_x, yb)], dxfattribs={"layer": layer})
            plan_state["wall_segments"].append((cur_x, yb, x1, yt))

    def draw_v_wall(xl, y0, y1, t=w_int, layer=L_WINT, gaps=None):
        xr = xl + t
        if not gaps:
            msp.add_lwpolyline([(xl, y0), (xr, y0), (xr, y1), (xl, y1), (xl, y0)], dxfattribs={"layer": layer})
            plan_state["wall_segments"].append((xl, y0, xr, y1))
            return
        cur_y = y0
        for gy0, gy1 in sorted(gaps):
            plan_state["door_zones"].append((xl - 0.3, gy0 - 0.3, xr + 0.3, gy1 + 0.3))
            if gy0 > cur_y + 0.05:
                msp.add_lwpolyline([(xl, cur_y), (xr, cur_y), (xr, gy0), (xl, gy0), (xl, cur_y)], dxfattribs={"layer": layer})
                plan_state["wall_segments"].append((xl, cur_y, xr, gy0))
            cur_y = max(cur_y, gy1)
        if y1 > cur_y + 0.05:
            msp.add_lwpolyline([(xl, cur_y), (xr, cur_y), (xr, y1), (xl, y1), (xl, cur_y)], dxfattribs={"layer": layer})
            plan_state["wall_segments"].append((xl, cur_y, xr, y1))

    def draw_door(hx, hy, w, sa, ea, dx, dy):
        msp.add_line((hx, hy), (hx + dx, hy + dy), dxfattribs={"layer": L_DOOR})
        msp.add_arc(center=(hx, hy), radius=w, start_angle=sa, end_angle=ea, dxfattribs={"layer": L_DOOR})
        plan_state["door_zones"].append((hx - 0.35, hy - 0.35, hx + 0.35, hy + 0.35))

    def draw_sliding_door(x, y, width, wt=w_ext, horiz=False):
        if horiz:
            mid = x + width / 2
            msp.add_lwpolyline([(x, y), (x + width, y), (x + width, y + wt), (x, y + wt), (x, y)], dxfattribs={"layer": L_DOOR})
            msp.add_line((x + 0.1, y + wt * 0.32), (mid + 0.25, y + wt * 0.32), dxfattribs={"layer": L_DOOR})
            msp.add_line((mid - 0.25, y + wt * 0.68), (x + width - 0.1, y + wt * 0.68), dxfattribs={"layer": L_DOOR})
            plan_state["door_zones"].append((x, y, x + width, y + wt))
        else:
            mid = y + width / 2
            msp.add_lwpolyline([(x, y), (x + wt, y), (x + wt, y + width), (x, y + width), (x, y)], dxfattribs={"layer": L_DOOR})
            msp.add_line((x + wt * 0.32, y + 0.1), (x + wt * 0.32, mid + 0.25), dxfattribs={"layer": L_DOOR})
            msp.add_line((x + wt * 0.68, mid - 0.25), (x + wt * 0.68, y + width - 0.1), dxfattribs={"layer": L_DOOR})
            plan_state["door_zones"].append((x, y, x + wt, y + width))

    def draw_wc_basin(x0, y0, align_right=False):
        if align_right:
            msp.add_lwpolyline([(x0 - 1.4, y0 + 0.3), (x0 - 0.3, y0 + 0.3), (x0 - 0.3, y0 + 1.9), (x0 - 1.4, y0 + 1.9), (x0 - 1.4, y0 + 0.3)], dxfattribs={"layer": L_FIXT})
            msp.add_circle(center=(x0 - 2.4, y0 + 0.8), radius=0.42, dxfattribs={"layer": L_FIXT})
        else:
            msp.add_lwpolyline([(x0 + 0.3, y0 + 0.3), (x0 + 1.4, y0 + 0.3), (x0 + 1.4, y0 + 1.9), (x0 + 0.3, y0 + 1.9), (x0 + 0.3, y0 + 0.3)], dxfattribs={"layer": L_FIXT})
            msp.add_circle(center=(x0 + 2.4, y0 + 0.8), radius=0.42, dxfattribs={"layer": L_FIXT})

    def draw_kitchen_ota(x0, y0, x1, y1, corner="NE"):
        ota_w = 2.0
        if corner == "NE":
            pts = [(x0 + 0.8, y1), (x1, y1), (x1, y0 + 0.8), (x1 - ota_w, y0 + 0.8), (x1 - ota_w, y1 - ota_w), (x0 + 0.8, y1 - ota_w), (x0 + 0.8, y1)]
            msp.add_lwpolyline(pts, dxfattribs={"layer": L_FIXT})
            msp.add_lwpolyline([(x1 - 1.6, y1 - 3.6), (x1 - 0.3, y1 - 3.6), (x1 - 0.3, y1 - 2.2), (x1 - 1.6, y1 - 2.2), (x1 - 1.6, y1 - 3.6)], dxfattribs={"layer": L_FIXT})
        else:
            pts = [(x0 + 0.5, y0), (x1, y0), (x1, y1 - 0.5), (x1 - ota_w, y1 - 0.5), (x1 - ota_w, y0 + ota_w), (x0 + 0.5, y0 + ota_w), (x0 + 0.5, y0)]
            msp.add_lwpolyline(pts, dxfattribs={"layer": L_FIXT})
            msp.add_lwpolyline([(x1 - 1.6, y0 + 2.5), (x1 - 0.3, y0 + 2.5), (x1 - 0.3, y0 + 4.1), (x1 - 1.6, y0 + 4.1), (x1 - 1.6, y0 + 2.5)], dxfattribs={"layer": L_FIXT})

    def draw_plumbing_shafts():
        for sy in [by0 + builtup_l * 0.35, by0 + builtup_l * 0.88]:
            msp.add_lwpolyline([(bx0 - 1.8, sy), (bx0, sy), (bx0, sy + 2.6), (bx0 - 1.8, sy + 2.6), (bx0 - 1.8, sy)], dxfattribs={"layer": L_MEP})
            msp.add_line((bx0 - 1.8, sy), (bx0, sy + 2.6), dxfattribs={"layer": L_MEP})
            msp.add_mtext("MEP\\PSHAFT", dxfattribs={"layer": L_MEP, "char_height": 0.22, "attachment_point": 5, "insert": (bx0 - 0.9, sy + 1.3)})
        nx = bx0 + builtup_w * 0.16
        msp.add_lwpolyline([(nx, by1), (nx + 2.6, by1), (nx + 2.6, by1 + 1.6), (nx, by1 + 1.6), (nx, by1)], dxfattribs={"layer": L_MEP})
        msp.add_line((nx, by1), (nx + 2.6, by1 + 1.6), dxfattribs={"layer": L_MEP})
        msp.add_mtext("N-SHAFT", dxfattribs={"layer": L_MEP, "char_height": 0.22, "attachment_point": 5, "insert": (nx + 1.3, by1 + 0.8)})

    def label(x0, y0, x1, y1, title, sub="", ch=0.36, nbc_type=None, cx_off=0.0, cy_off=0.0, rot=0.0):
        wf, lf = max(0.1, x1 - x0), max(0.1, y1 - y0)
        cx, cy = (x0 + x1) / 2 + cx_off, (y0 + y1) / 2 + cy_off
        txt = f"{title}\\P{sub}\\P{fmt_ft_in(wf)} x {fmt_ft_in(lf)}" if sub else f"{title}\\P{fmt_ft_in(wf)} x {fmt_ft_in(lf)}"
        msp.add_mtext(txt, dxfattribs={"layer": L_TEXT, "char_height": ch, "attachment_point": 5, "insert": (cx, cy), "rotation": rot})
        if nbc_type:
            plan_state["room_records"].append({"name": title, "type": nbc_type, "w": wf, "l": lf})

    def draw_balconies():
        bp = min(balcony_proj, sb["east"] - 0.25)
        bp_s = min(balcony_proj, sb["south"] - 0.20)
        msp.add_lwpolyline([(bx1, by0), (bx1 + bp, by0), (bx1 + bp, by1), (bx1, by1)], dxfattribs={"layer": L_BALC})
        msp.add_text(f"{fmt_ft_in(bp)} EAST CANTILEVER BALCONY", dxfattribs={"layer": L_BALC, "height": 0.42, "rotation": 90, "insert": (bx1 + bp * 0.62, by0 + builtup_l * 0.30)})
        if corner_plot:
            msp.add_lwpolyline([(bx0, by0 - bp_s), (bx1 + bp, by0 - bp_s), (bx1 + bp, by0)], dxfattribs={"layer": L_BALC})
            msp.add_text(f"{fmt_ft_in(bp_s)} SOUTH BALCONY", dxfattribs={"layer": L_BALC, "height": 0.38, "insert": (bx0 + builtup_w * 0.35, by0 - bp_s * 0.62)})

    grid_col_xs = []

    # =====================================================================
    # MODE A: UNIVERSAL RESIDENTIAL (1BHK / 2BHK / 3BHK)
    # =====================================================================
    if project_type == "Residential":
        split_x = ix0 + iw * (0.54 if option == "Option B" else 0.50)
        y_south = iy0 + il * (0.37 if option == "Option B" else 0.35)
        toilet_h = max(4.2, min(5.0, il * 0.14))
        y_mid = y_south + w_int + toilet_h
        passage_w = 3.5
        toilet_x1 = split_x - passage_w

        grid_col_xs = [bx0 + w_ext / 2, split_x + w_int / 2, ix1 + w_ext / 2]
        col_ys = [by0 + w_ext / 2, y_south + w_int / 2, y_mid + w_int / 2, iy1 + w_ext / 2]
        main_y1, main_y0 = iy1 - 0.5, iy1 - 4.0
        balc_y0, balc_y1 = safe_bay_span(y_mid + 1.0, main_y0 - 1.0, 4.5, col_ys)

        draw_h_wall(bx0, bx1, by0, w_ext, L_WEXT)
        draw_h_wall(bx0, bx1, iy1, w_ext, L_WEXT)
        draw_v_wall(bx0, by0, by1, w_ext, L_WEXT)
        draw_v_wall(ix1, by0, by1, w_ext, L_WEXT, gaps=[(balc_y0, balc_y1), (main_y0, main_y1)])
        draw_door(ix1, main_y1, 3.5, 180, 270, -3.5, 0)
        draw_sliding_door(ix1, balc_y0, balc_y1 - balc_y0, w_ext, horiz=False)

        mbed_d1, mbed_d0 = split_x - 0.5, split_x - 3.5
        draw_h_wall(ix0, split_x, y_south, w_int, L_WINT, gaps=[(mbed_d0, mbed_d1)])
        draw_door(mbed_d1, y_south, 3.0, 180, 270, -3.0, 0)

        kit_d0, kit_d1 = split_x + w_int + 0.6, split_x + w_int + 3.6
        draw_h_wall(split_x, ix1, y_south, w_int, L_WINT, gaps=[(kit_d0, kit_d1)])
        draw_door(kit_d0, y_south, 3.0, 270, 360, 0, -3.0)
        draw_v_wall(split_x, iy0, y_south + w_int, w_int, L_WINT)

        bed2_d1, bed2_d0 = split_x - 0.5, split_x - 3.5
        draw_h_wall(ix0, split_x + w_int, y_mid, w_int, L_WINT, gaps=[(bed2_d0, bed2_d1)])
        draw_door(bed2_d1, y_mid + w_int, 3.0, 90, 180, -3.0, 0)
        draw_v_wall(split_x, y_mid + w_int, iy1, w_int, L_WINT)

        toi_d0, toi_d1 = y_south + w_int + 0.4, y_south + w_int + 2.9
        draw_v_wall(toilet_x1, y_south + w_int, y_mid, w_int, L_WINT, gaps=[(toi_d0, toi_d1)])
        draw_door(toilet_x1, toi_d0, 2.5, 90, 180, -2.5, 0)

        if bhk == "3BHK" and (iy1 - y_mid) >= 18.0:
            y_bed3 = y_mid + (iy1 - y_mid) * 0.50
            draw_h_wall(ix0, split_x, y_bed3, w_int, L_WINT, gaps=[(split_x - 3.5, split_x - 0.5)])
            draw_door(split_x - 0.5, y_bed3 + w_int, 3.0, 90, 180, -3.0, 0)
            label(ix0, y_mid + w_int, split_x, y_bed3, "BEDROOM 2", "(WEST)", nbc_type="bedroom")
            label(ix0, y_bed3 + w_int, split_x, iy1, "BEDROOM 3", "(NW)", nbc_type="bedroom")
        else:
            label(ix0, y_mid + w_int, split_x, iy1, "BEDROOM 2", "(NW)", nbc_type="bedroom")

        draw_kitchen_ota(split_x + w_int, iy0, ix1, y_south, corner="SE")
        draw_wc_basin(ix0, y_south + w_int, align_right=False)
        label(ix0, iy0, split_x, y_south, "MASTER BED", "(SW)", nbc_type="bedroom")
        label(split_x + w_int, iy0, ix1 - 1.8, y_south, "KITCHEN", "(SE)", nbc_type="kitchen")
        label(ix0, y_south + w_int, toilet_x1, y_mid, "C. TOILET", ch=0.30, nbc_type="toilet", cy_off=0.7)
        label(toilet_x1 + w_int, y_south + w_int, split_x, y_mid, "LOBBY", ch=0.26, nbc_type="corridor", rot=90)
        label(split_x + w_int, y_south + w_int, ix1, iy1, "LIVING & DINING", "(NE)", nbc_type="living")

        if front_parking:
            label(bx1, by0, plot_w, by1, "FRONT PARKING", "& SIT-OUT", ch=0.36, rot=90)

        for cx_i, cx in enumerate(grid_col_xs):
            for cy_i, cy in enumerate(col_ys):
                is_perim = (cx_i in [0, 2]) or (cy_i in [0, 3])
                plan_state["columns"].append((cx, cy, is_perim))

        plan_state["windows"].extend([
            (ix1, iy0 + 3.0, 3.5, w_ext, False),
            (bx0, iy0 + 3.0, 4.0, w_ext, False),
            (bx0, y_mid + 3.5, 4.0, w_ext, False),
            (bx0, y_south + 1.5, 2.0, w_ext, False),
        ])

    # =====================================================================
    # MODE B: MIXED-USE CORNER BUILDING (ALL 4 FLOORS)
    # =====================================================================
    else:
        core_w = min(10.5, iw * 0.43)
        core_h = min(15.0, il * 0.27)
        cx1, cy1 = ix0 + core_w, iy0 + core_h
        plan_state["rooms"].append((ix0, iy0, cx1, cy1))

        grid_col_xs = [bx0 + w_ext / 2, cx1 + w_int / 2, ix1 + w_ext / 2]
        num_bays = 5
        col_ys = [by0 + w_ext / 2 + b * ((builtup_l - w_ext) / num_bays) for b in range(num_bays + 1)]
        for b, cy_pos in enumerate(col_ys):
            for ci, cx_pos in enumerate(grid_col_xs):
                is_perim = (ci in [0, 2]) or (b in [0, num_bays])
                plan_state["columns"].append((cx_pos, cy_pos, is_perim))

        lift_x1, lift_y1 = ix0 + 6.0, iy0 + 6.0
        draw_h_wall(ix0, lift_x1 + 0.65, lift_y1, 0.65, L_COLS)
        ld0, ld1 = iy0 + 1.5, iy0 + 4.5
        if "Terrace" in option:
            draw_v_wall(lift_x1, iy0, lift_y1, 0.65, L_COLS)
            label(ix0, iy0, lift_x1, lift_y1, "LIFT MACHINE", "ROOM + OHT", ch=0.25)
        else:
            draw_v_wall(lift_x1, iy0, lift_y1, 0.65, L_COLS, gaps=[(ld0, ld1)])
            msp.add_line((lift_x1 + 0.22, ld0), (lift_x1 + 0.22, (ld0 + ld1) / 2 + 0.2), dxfattribs={"layer": L_DOOR})
            msp.add_line((lift_x1 + 0.45, (ld0 + ld1) / 2 - 0.2), (lift_x1 + 0.45, ld1), dxfattribs={"layer": L_DOOR})
            msp.add_line((ix0, iy0), (lift_x1, lift_y1), dxfattribs={"layer": L_FIXT})
            msp.add_line((ix0, lift_y1), (lift_x1, iy0), dxfattribs={"layer": L_FIXT})
            label(ix0, iy0, lift_x1, lift_y1, "6-PAX LIFT", ch=0.28)

        stair_y0, stair_y1 = lift_y1 + 0.65, cy1
        if "Terrace" in option:
            draw_h_wall(ix0, cx1 + w_int, stair_y1, w_int, L_WINT, gaps=[(cx1 - 3.5, cx1 - 0.3)])
            draw_door(cx1 - 0.3, stair_y1 + w_int, 3.2, 90, 180, 0, 3.2)
            draw_v_wall(cx1, iy0, stair_y1, w_int, L_WINT)
        else:
            draw_h_wall(ix0, cx1 + w_int, stair_y1, w_int, L_WINT)

        landing_x = ix0 + 3.2
        msp.add_line((landing_x, stair_y0), (landing_x, stair_y1), dxfattribs={"layer": L_FIXT})
        num_treads = 8
        tread_dx = (cx1 - landing_x) / num_treads
        for s in range(1, num_treads + 1):
            sx = landing_x + s * tread_dx
            msp.add_line((sx, stair_y0), (sx, stair_y1), dxfattribs={"layer": L_FIXT})
        stair_mid_y = (stair_y0 + stair_y1) / 2
        msp.add_line((landing_x, stair_mid_y), (cx1, stair_mid_y), dxfattribs={"layer": L_WINT})
        ay = stair_y0 + (stair_mid_y - stair_y0) / 2
        msp.add_line((cx1 - 0.5, ay), (landing_x + 0.6, ay), dxfattribs={"layer": L_DOOR})
        msp.add_line((landing_x + 0.6, ay), (landing_x + 1.3, ay + 0.45), dxfattribs={"layer": L_DOOR})
        msp.add_line((landing_x + 0.6, ay), (landing_x + 1.3, ay - 0.45), dxfattribs={"layer": L_DOOR})
        msp.add_mtext("5' STAIR\\P(MUMTY)" if "Terrace" in option else "5' STAIR\\P(UP)", dxfattribs={"layer": L_TEXT, "char_height": 0.26, "attachment_point": 5, "insert": (ix0 + 1.6, stair_mid_y)})

        if "Ground" in option:
            draw_h_wall(bx0, bx1, iy1, w_ext, L_WEXT)
            draw_v_wall(bx0, by0, by1, w_ext, L_WEXT)
            draw_h_wall(bx0, cx1 + w_int, by0, w_ext, L_WEXT)
            draw_v_wall(ix1, iy1 - 12.0, by1, w_ext, L_WEXT)
            draw_plumbing_shafts()

            sec_y0, sec_x0 = iy1 - 11.5, ix1 - 10.5
            wash_y0 = iy1 - 4.8
            draw_v_wall(sec_x0, sec_y0, iy1, w_int, L_WINT, gaps=[(sec_y0 + 1.2, sec_y0 + 4.2)])
            draw_h_wall(sec_x0, ix1, sec_y0, w_int, L_WINT)
            draw_h_wall(sec_x0 + w_int, ix1, wash_y0, w_int, L_WINT, gaps=[(sec_x0 + 1.0, sec_x0 + 3.5)])
            draw_door(sec_x0 + w_int, sec_y0 + 1.2, 3.0, 0, 90, 3.0, 0)
            draw_door(sec_x0 + 1.0, wash_y0 + w_int, 2.5, 0, 90, 0, 2.5)
            draw_wc_basin(ix1, wash_y0 + w_int, align_right=True)
            label(sec_x0 + w_int, sec_y0 + w_int, ix1, wash_y0, "SECURITY ROOM", ch=0.34)
            label(sec_x0 + w_int + 2.8, wash_y0 + w_int, ix1 - 2.6, iy1, "WASHROOM", ch=0.25, nbc_type="toilet", cy_off=0.5)
            plan_state["rooms"].append((sec_x0, sec_y0, ix1, iy1))

            for p in range(3):
                py0 = iy0 + 16.0 + p * 10.5
                py1 = py0 + 8.5
                px0, px1 = ix1 - 15.4, ix1 - 0.4
                plan_state["parking_bays"].append((px0, py0, px1, py1, f"CAR BAY {p+1}"))
                plan_state["room_records"].append({"name": f"Car Bay {p+1}", "type": "parking", "w": 8.5, "l": 15.0})

            label(lift_x1 + 1.0, iy0, ix1, iy0 + 14.5, "LIFT LOBBY, BIKE PARKING", "& SOUTH ENTRY", ch=0.36)
            label(ix0 + 0.6, iy0 + 16.0, ix1 - 15.8, sec_y0 - 1.0, "DRIVEWAY", "(EAST ENTRY)", ch=0.36, rot=90)

        elif "First" in option:
            y_zone1 = stair_y1
            y_zone2 = y_zone1 + 15.2
            corr_x0 = cx1
            corr_x1 = corr_x0 + 4.0

            s_balc_d = (cx1 + 3.0, cx1 + 8.0)
            e_balc_1 = safe_bay_span(iy0 + 1.0, y_zone1 - 1.0, 5.0, col_ys)
            e_balc_2 = safe_bay_span(y_zone1 + 1.0, y_zone2 - 1.0, 5.0, col_ys)

            draw_h_wall(bx0, bx1, by0, w_ext, L_WEXT, gaps=[s_balc_d])
            draw_h_wall(bx0, bx1, iy1, w_ext, L_WEXT)
            draw_v_wall(bx0, by0, by1, w_ext, L_WEXT)
            draw_v_wall(ix1, by0, by1, w_ext, L_WEXT, gaps=[e_balc_1, e_balc_2])

            draw_sliding_door(s_balc_d[0], by0, 5.0, w_ext, horiz=True)
            draw_sliding_door(ix1, e_balc_1[0], 5.0, w_ext, horiz=False)
            draw_sliding_door(ix1, e_balc_2[0], 5.0, w_ext, horiz=False)
            draw_balconies()
            draw_plumbing_shafts()

            draw_h_wall(cx1 + w_int, ix1, y_zone1, w_int, L_WINT, gaps=[(corr_x1 + 1.5, corr_x1 + 5.5)])
            draw_door(corr_x1 + 1.5, y_zone1 + w_int, 4.0, 0, 90, 0, 4.0)

            y_cl1_top = y_zone2 + 14.5
            y_pantry_top = y_cl1_top + 6.8
            y_cl2_top = y_zone2 + 15.2

            draw_v_wall(
                corr_x0, y_zone2, iy1, w_int, L_WINT,
                gaps=[
                    (y_zone2 + 2.0, y_zone2 + 5.2),
                    (y_cl1_top + 1.5, y_cl1_top + 4.5),
                    (y_pantry_top + 1.2, y_pantry_top + 4.0),
                ],
            )
            draw_door(corr_x0, y_zone2 + 2.0, 3.2, 90, 180, -3.2, 0)
            draw_door(corr_x0, y_cl1_top + 1.5, 3.0, 90, 180, -3.0, 0)
            draw_door(corr_x0, y_pantry_top + 1.2, 2.8, 90, 180, -2.8, 0)

            draw_v_wall(
                corr_x1, y_zone2, iy1, w_int, L_WINT,
                gaps=[
                    (y_zone2 + 2.0, y_zone2 + 5.2),
                    (y_cl2_top + 2.0, y_cl2_top + 5.2),
                ],
            )
            draw_door(corr_x1 + w_int, y_zone2 + 2.0, 3.2, 0, 90, 3.2, 0)
            draw_door(corr_x1 + w_int, y_cl2_top + 2.0, 3.2, 0, 90, 3.2, 0)

            draw_h_wall(ix0, corr_x0, y_zone2, w_int, L_WINT)
            draw_h_wall(corr_x1 + w_int, ix1, y_zone2, w_int, L_WINT)
            draw_h_wall(ix0, corr_x0, y_cl1_top, w_int, L_WINT)
            draw_h_wall(ix0, corr_x0, y_pantry_top, w_int, L_WINT)
            draw_h_wall(corr_x1 + w_int, ix1, y_cl2_top, w_int, L_WINT)

            draw_wc_basin(ix0, y_pantry_top + w_int, align_right=False)

            label(cx1 + 0.5, iy0, ix1, y_zone1, "RECEPTION &", "LIFT LOBBY", ch=0.38)
            label(ix0, y_zone1 + w_int, ix1, y_zone2, "INDOOR KIDS PLAY ZONE", "(COLUMN-FREE + BALCONY)", ch=0.40, nbc_type="living")
            label(corr_x0 + w_int, y_zone2 + 1.0, corr_x1, iy1 - 1.0, "4' CORRIDOR", ch=0.30, nbc_type="corridor", rot=90)
            label(ix0, y_zone2 + w_int, corr_x0, y_cl1_top, "SMART CLASSROOM 1", ch=0.34, nbc_type="classroom")
            label(ix0, y_cl1_top + w_int, corr_x0, y_pantry_top, "PANTRY", ch=0.32, nbc_type="kitchen")
            label(ix0, y_pantry_top + w_int, corr_x0, iy1, "KIDS WASHROOM", ch=0.30, nbc_type="toilet", cy_off=0.7)
            label(corr_x1 + w_int, y_zone2 + w_int, ix1, y_cl2_top, "SMART CLASSROOM 2", ch=0.34, nbc_type="classroom")
            label(corr_x1 + w_int, y_cl2_top + w_int, ix1, iy1, "PRINCIPAL &", "STAFF ROOM", ch=0.34, nbc_type="classroom")

            plan_state["windows"].extend([
                (bx0, y_zone2 + 4.5, 5.0, w_ext, False),
                (ix1, y_zone2 + 5.0, 5.0, w_ext, False),
                (ix1, y_cl2_top + 4.0, 4.5, w_ext, False),
                (bx0, y_pantry_top + 2.0, 2.2, w_ext, False),
            ])

        elif "Typical" in option:
            corr_x1 = cx1 + 3.75
            u1_x0 = corr_x1 + w_int
            y_flat_split = iy0 + il * 0.58
            y_u1_bed = iy0 + 10.6
            y_u1_liv = y_u1_bed + w_int + 11.2
            y_u1_toi = y_u1_liv + w_int + 4.4
            y_u2_liv_top = y_flat_split + w_int + 12.8

            s_u1_bed_balc = (u1_x0 + 2.2, u1_x0 + 7.2)
            e_u1_liv_balc = safe_bay_span(y_u1_bed + 1.0, y_u1_liv - 1.0, 5.0, col_ys)
            e_u2_liv_balc = safe_bay_span(y_flat_split + 1.0, y_u2_liv_top - 1.0, 5.5, col_ys)

            draw_h_wall(bx0, bx1, by0, w_ext, L_WEXT, gaps=[s_u1_bed_balc])
            draw_h_wall(bx0, bx1, iy1, w_ext, L_WEXT)
            draw_v_wall(bx0, by0, by1, w_ext, L_WEXT)
            draw_v_wall(ix1, by0, by1, w_ext, L_WEXT, gaps=[e_u1_liv_balc, e_u2_liv_balc])

            draw_sliding_door(s_u1_bed_balc[0], by0, 5.0, w_ext, horiz=True)
            draw_sliding_door(ix1, e_u1_liv_balc[0], 5.0, w_ext, horiz=False)
            draw_sliding_door(ix1, e_u2_liv_balc[0], 5.5, w_ext, horiz=False)
            draw_balconies()
            draw_plumbing_shafts()

            draw_v_wall(cx1, cy1 + w_int, y_flat_split, w_int, L_WINT)
            draw_v_wall(corr_x1, iy0, y_flat_split, w_int, L_WINT, gaps=[(y_u1_bed + 1.5, y_u1_bed + 4.7)])
            draw_door(corr_x1 + w_int, y_u1_bed + 1.5, 3.2, 0, 90, 3.2, 0)
            label(cx1 + w_int, cy1 + 1.0, corr_x1, y_flat_split - 1.0, "CORRIDOR", ch=0.28, nbc_type="corridor", rot=90)

            u2_bed_d0, u2_bed_d1 = cx1 - 3.6, cx1 - 0.6
            u2_main_d0, u2_main_d1 = cx1 + w_int + 0.3, cx1 + w_int + 3.4
            draw_h_wall(ix0, cx1 + w_int, y_flat_split, w_int, L_WINT, gaps=[(u2_bed_d0, u2_bed_d1)])
            draw_door(u2_bed_d1, y_flat_split, 3.0, 180, 270, 0, -3.0)
            draw_h_wall(cx1 + w_int, corr_x1 + w_int, y_flat_split, w_int, L_WINT, gaps=[(u2_main_d0, u2_main_d1)])
            draw_door(u2_main_d1, y_flat_split + w_int, 3.1, 90, 180, 0, 3.1)
            draw_h_wall(corr_x1 + w_int, ix1, y_flat_split, w_int, L_WINT)

            draw_h_wall(u1_x0, ix1, y_u1_bed, w_int, L_WINT, gaps=[(u1_x0 + 0.5, u1_x0 + 3.5)])
            draw_door(u1_x0 + 3.5, y_u1_bed, 3.0, 180, 270, 0, -3.0)

            u1_toi_x1 = u1_x0 + 5.6
            draw_h_wall(u1_x0, u1_toi_x1 + w_int, y_u1_liv, w_int, L_WINT)
            draw_h_wall(u1_x0, u1_toi_x1 + w_int, y_u1_toi, w_int, L_WINT)
            draw_v_wall(u1_toi_x1, y_u1_liv + w_int, y_u1_toi, w_int, L_WINT, gaps=[(y_u1_liv + w_int + 0.4, y_u1_liv + w_int + 2.8)])
            draw_door(u1_toi_x1, y_u1_liv + w_int + 0.4, 2.4, 90, 180, -2.4, 0)
            draw_wc_basin(u1_x0, y_u1_liv + w_int, align_right=False)

            u1_util_y = y_flat_split - 3.2
            draw_h_wall(u1_x0, u1_x0 + 3.6, u1_util_y, w_int, L_WINT)
            draw_kitchen_ota(u1_x0 + 3.6, y_u1_toi + w_int, ix1, y_flat_split, corner="NE")

            label(u1_x0, iy0, ix1, y_u1_bed, "UNIT 1: BEDROOM", "(BALCONY ACCESS)", ch=0.33, nbc_type="bedroom")
            label(u1_x0, y_u1_bed + w_int, ix1, y_u1_liv, "UNIT 1: LIVING", "(BALCONY ACCESS)", ch=0.33, nbc_type="living")
            label(u1_x0, y_u1_liv + w_int, u1_toi_x1, y_u1_toi, "U1 BATH", ch=0.24, nbc_type="toilet", cy_off=1.0)
            label(u1_x0, u1_util_y + w_int, u1_x0 + 3.6, y_flat_split, "UTILITY", ch=0.23)
            label(u1_x0 + 2.4, y_u1_toi + w_int, ix1 - 2.3, y_flat_split - 2.2, "U1 KITCHEN", ch=0.27, nbc_type="kitchen")

            y_u2_bath = cy1 + w_int + 5.6
            draw_h_wall(ix0, cx1, y_u2_bath, w_int, L_WINT, gaps=[(cx1 - 3.0, cx1 - 0.5)])
            draw_door(cx1 - 0.5, y_u2_bath, 2.5, 180, 270, 0, -2.5)
            draw_wc_basin(ix0, cy1 + w_int, align_right=False)
            label(ix0, cy1 + w_int, cx1, y_u2_bath, "UNIT 2: BATH", ch=0.28, nbc_type="toilet", cy_off=0.8)
            label(ix0, y_u2_bath + w_int, cx1, y_flat_split, "UNIT 2: BEDROOM", "(WEST)", ch=0.34, nbc_type="bedroom")

            mid_x = cx1
            draw_h_wall(ix0, mid_x, y_u2_liv_top, w_int, L_WINT, gaps=[(mid_x - 3.6, mid_x - 0.8)])
            draw_door(mid_x - 0.8, y_u2_liv_top + w_int, 2.8, 90, 180, 0, 2.8)
            draw_h_wall(mid_x, ix1, y_u2_liv_top, w_int, L_WINT, gaps=[(mid_x + w_int + 0.8, mid_x + w_int + 3.8)])
            draw_door(mid_x + w_int + 0.8, y_u2_liv_top + w_int, 3.0, 0, 90, 0, 3.0)
            draw_v_wall(mid_x, y_u2_liv_top + w_int, iy1, w_int, L_WINT)

            u2_wc_y = iy1 - 4.8
            draw_h_wall(ix0, mid_x, u2_wc_y, w_int, L_WINT, gaps=[(mid_x - 3.2, mid_x - 0.7)])
            draw_door(mid_x - 0.7, u2_wc_y + w_int, 2.5, 90, 180, 0, 2.5)
            draw_wc_basin(ix0, u2_wc_y + w_int, align_right=False)
            draw_kitchen_ota(mid_x + w_int, y_u2_liv_top + w_int, ix1, iy1, corner="NE")

            label(ix0, y_flat_split + w_int, ix1, y_u2_liv_top, "UNIT 2: LIVING & DINING", "(COLUMN-FREE + BALCONY)", ch=0.38, nbc_type="living")
            label(ix0, y_u2_liv_top + w_int, mid_x, u2_wc_y, "UNIT 2: UTILITY", ch=0.30)
            label(ix0, u2_wc_y + w_int, mid_x, iy1, "UNIT 2: C. WC", ch=0.28, nbc_type="toilet", cy_off=0.7)
            label(mid_x + w_int, y_u2_liv_top + w_int, ix1 - 2.2, iy1 - 2.2, "UNIT 2: KITCHEN", "(NE)", ch=0.34, nbc_type="kitchen")

            plan_state["windows"].extend([
                (ix1, iy0 + 3.5, 4.0, w_ext, False),
                (bx0, y_u2_bath + 4.5, 4.5, w_ext, False),
                (bx0, cy1 + 2.0, 2.0, w_ext, False),
                (bx0, u2_wc_y + 1.5, 2.0, w_ext, False),
                (ix1, y_u2_liv_top + 4.0, 4.0, w_ext, False),
            ])

        else:
            draw_h_wall(bx0, bx1, by0, w_ext, L_WEXT)
            draw_h_wall(bx0, bx1, iy1, w_ext, L_WEXT)
            draw_v_wall(bx0, by0, by1, w_ext, L_WEXT)
            draw_v_wall(ix1, by0, by1, w_ext, L_WEXT)
            draw_plumbing_shafts()

            sol_y0, sol_y1 = iy1 - 16.5, iy1 - 2.0
            sol_x0, sol_x1 = ix0 + 2.0, ix1 - 6.2
            msp.add_lwpolyline([(sol_x0, sol_y0), (sol_x1, sol_y0), (sol_x1, sol_y1), (sol_x0, sol_y1), (sol_x0, sol_y0)], dxfattribs={"layer": L_SOLAR})
            rows, cols = 3, 4
            pw, ph = (sol_x1 - sol_x0) / cols, (sol_y1 - sol_y0) / rows
            for r in range(rows):
                for c in range(cols):
                    px0, py0 = sol_x0 + c * pw + 0.3, sol_y0 + r * ph + 0.4
                    px1, py1 = sol_x0 + (c + 1) * pw - 0.3, sol_y0 + (r + 1) * ph - 0.4
                    msp.add_lwpolyline([(px0, py0), (px1, py0), (px1, py1), (px0, py1), (px0, py0)], dxfattribs={"layer": L_SOLAR})
                    msp.add_line((px0, (py0 + py1) / 2), (px1, (py0 + py1) / 2), dxfattribs={"layer": L_SOLAR})
            msp.add_mtext(
                f"SOUTH-FACING SOLAR PV ARRAY (10 kW)\\P{fmt_ft_in(sol_x1 - sol_x0)} x {fmt_ft_in(sol_y1 - sol_y0)}",
                dxfattribs={"layer": L_TEXT, "char_height": 0.32, "attachment_point": 5, "insert": ((sol_x0 + sol_x1) / 2, sol_y0 - 1.3)},
            )

            inv_x0, inv_y0 = sol_x1 + 0.8, iy1 - 8.5
            draw_v_wall(inv_x0, inv_y0, iy1, w_int, L_WINT)
            draw_h_wall(inv_x0, ix1, inv_y0, w_int, L_WINT, gaps=[(inv_x0 + 0.8, inv_x0 + 3.4)])
            draw_door(inv_x0 + 0.8, inv_y0 + w_int, 2.6, 0, 90, 0, 2.6)
            label(inv_x0 + w_int, inv_y0 + w_int, ix1, iy1, "INVERTER &", "SOLAR CTRL", ch=0.25)

            perg_x0, perg_y0, perg_x1, perg_y1 = cx1 + 1.5, iy0 + 1.5, ix1 - 1.5, iy0 + 14.5
            msp.add_lwpolyline([(perg_x0, perg_y0), (perg_x1, perg_y0), (perg_x1, perg_y1), (perg_x0, perg_y1), (perg_x0, perg_y0)], dxfattribs={"layer": L_BALC})
            for ry in range(1, 8):
                yy = perg_y0 + ry * ((perg_y1 - perg_y0) / 8)
                msp.add_line((perg_x0, yy), (perg_x1, yy), dxfattribs={"layer": L_BALC})
            msp.add_mtext(
                f"PERGOLA SEATING DECK (CROWN)\\P{fmt_ft_in(perg_x1 - perg_x0)} x {fmt_ft_in(perg_y1 - perg_y0)}",
                dxfattribs={"layer": L_TEXT, "char_height": 0.30, "attachment_point": 5, "insert": ((perg_x0 + perg_x1) / 2, perg_y1 + 1.1)},
            )

            grn_x0, grn_y0, grn_x1, grn_y1 = ix1 - 5.8, perg_y1 + 3.0, ix1 - 1.0, sol_y0 - 3.2
            msp.add_lwpolyline([(grn_x0, grn_y0), (grn_x1, grn_y0), (grn_x1, grn_y1), (grn_x0, grn_y1), (grn_x0, grn_y0)], dxfattribs={"layer": L_GREEN})
            for gy in [grn_y0 + 3.0, (grn_y0 + grn_y1) / 2, grn_y1 - 3.0]:
                msp.add_circle(center=((grn_x0 + grn_x1) / 2, gy), radius=1.2, dxfattribs={"layer": L_GREEN})
            label(grn_x0, grn_y0, grn_x1, grn_y1, "GREEN ZONE", ch=0.28, rot=90)

            dry_x0, dry_y0, dry_x1, dry_y1 = ix0 + 1.0, cy1 + 4.5, cx1 - 0.5, sol_y0 - 3.2
            msp.add_lwpolyline([(dry_x0, dry_y0), (dry_x1, dry_y0), (dry_x1, dry_y1), (dry_x0, dry_y1), (dry_x0, dry_y0)], dxfattribs={"layer": L_FIXT})
            label(dry_x0, dry_y0, dry_x1, dry_y1, "UTILITY DRYING", "AREA", ch=0.30)

            label(cx1 + 0.5, perg_y1 + 3.0, grn_x0 - 0.5, sol_y0 - 3.2, "4'-6\" WALKING PATH", "& OPEN TERRACE", ch=0.32, rot=90)

    # ================= PASS 2: AUTOMATED QA/QC & NBC 2016 AUDIT =================
    healed_state, qc_logs, nbc_report = run_automated_qc_and_heal(plan_state)

    for cx, cy, _ in healed_state["columns"]:
        x0, y0, x1, y1 = cx - 0.375, cy - 0.5, cx + 0.375, cy + 0.5
        msp.add_lwpolyline([(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)], dxfattribs={"layer": L_COLS})
        msp.add_line((x0, y0), (x1, y1), dxfattribs={"layer": L_COLS})
        msp.add_line((x0, y1), (x1, y0), dxfattribs={"layer": L_COLS})

    for wx, wy, ww, wt, horiz in healed_state["windows"]:
        if horiz:
            msp.add_lwpolyline([(wx, wy), (wx + ww, wy), (wx + ww, wy + wt), (wx, wy + wt), (wx, wy)], dxfattribs={"layer": L_WIND})
            msp.add_line((wx, wy + wt / 2), (wx + ww, wy + wt / 2), dxfattribs={"layer": L_WIND})
        else:
            msp.add_lwpolyline([(wx, wy), (wx + wt, wy), (wx + wt, wy + ww), (wx, wy + ww), (wx, wy)], dxfattribs={"layer": L_WIND})
            msp.add_line((wx + wt / 2, wy), (wx + wt / 2, wy + ww), dxfattribs={"layer": L_WIND})

    for bx_s, by_s, bx_e, by_e, b_lbl in healed_state["parking_bays"]:
        msp.add_lwpolyline([(bx_s, by_s), (bx_e, by_s), (bx_e, by_e), (bx_s, by_e), (bx_s, by_s)], dxfattribs={"layer": L_FIXT})
        label(bx_s, by_s, bx_e, by_e, b_lbl, ch=0.34)

    # ================= PASS 3: ARCHITECTURAL AUTO-DIMENSIONS =================
    add_plan_auto_dimensions(msp, plot_w, plot_l, bx0, by0, bx1, by1, col_xs=grid_col_xs, layer=L_DIM)

    msp.add_text(
        f"BEP FLOOR PLAN: {option.upper()} | PLOT: {fmt_ft_in(plot_w)} x {fmt_ft_in(plot_l)} ({facing.upper()} - AUTO-DIM & QC VERIFIED)",
        dxfattribs={"layer": L_DIM, "height": 0.48, "insert": (0, -7.2)},
    )
    msp.add_text("N ^", dxfattribs={"layer": L_DIM, "height": 1.05, "insert": (plot_w - 2.5, plot_l + 3.2)})

    doc.saveas(output_path)
    return output_path, builtup_w, builtup_l, qc_logs, nbc_report


def generate_master_all_floors_dxf(
    plot_w=33.0,
    plot_l=67.0,
    facing="East",
    output_path="outputs/Master_BEP_All_Floors_Elev_Section.dxf",
    front_parking=True,
    attached_toilet=False,
    custom_layers=None,
    project_type="Mixed Use",
    bhk="2BHK",
    corner_plot=True,
    setbacks=None,
    balcony_proj=3.0,
):
    """
    Combines ALL Floor Plans + 2D Front Elevation + 2D Building Section A-A + Auto-Dimensions
    side-by-side inside ONE single Master AutoCAD (.dxf) Model Space file!
    """
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    master_doc = ezdxf.new("R2018")
    master_doc.header["$INSUNITS"] = 2
    master_msp = master_doc.modelspace()

    if project_type == "Mixed Use":
        floor_list = [
            "Ground Floor (Parking + Core)",
            "First Floor (Play School)",
            "Typical Floor (2x 1BHK Units)",
            "Terrace Floor (Solar + Amenities)",
        ]
    else:
        floor_list = ["Option A", "Option B", "Option C"]

    spacing_x = plot_w + 22.0

    if "A-SHEET-TITLE" not in master_doc.layers:
        master_doc.layers.add("A-SHEET-TITLE", color=7, lineweight=35)

    for idx, flr in enumerate(floor_list):
        tmp_path = f"outputs/_tmp_floor_{idx}.dxf"
        generate_plan_option(
            plot_w=plot_w,
            plot_l=plot_l,
            facing=facing,
            option=flr,
            output_path=tmp_path,
            front_parking=front_parking,
            attached_toilet=attached_toilet,
            custom_layers=custom_layers,
            project_type=project_type,
            bhk=bhk,
            corner_plot=corner_plot,
            setbacks=setbacks,
            balcony_proj=balcony_proj,
        )
        src_doc = ezdxf.readfile(tmp_path)
        dx = idx * spacing_x
        if dx > 0:
            for entity in src_doc.modelspace():
                entity.translate(dx, 0, 0)

        importer = Importer(src_doc, master_doc)
        importer.import_modelspace()
        importer.finalize()

        master_msp.add_text(
            f"0{idx + 1}. {flr.upper()}",
            dxfattribs={"layer": "A-SHEET-TITLE", "height": 1.35, "insert": (dx, plot_l + 5.0)},
        )

    # Append 2D Front Elevation
    tmp_elev = "outputs/_tmp_elevation.dxf"
    _, elev_total_w, _, _ = generate_front_elevation_dxf(
        plot_w=plot_w,
        plot_l=plot_l,
        facing=facing,
        output_path=tmp_elev,
        project_type=project_type,
        corner_plot=corner_plot,
        setbacks=setbacks,
        balcony_proj=balcony_proj,
    )
    elev_doc = ezdxf.readfile(tmp_elev)
    dx_elev = len(floor_list) * spacing_x + 8.0
    for entity in elev_doc.modelspace():
        entity.translate(dx_elev, 0, 0)

    imp_elev = Importer(elev_doc, master_doc)
    imp_elev.import_modelspace()
    imp_elev.finalize()

    elev_num = len(floor_list) + 1
    master_msp.add_text(
        f"0{elev_num}. 2D FRONT ELEVATION ({facing.upper()} FACADE)",
        dxfattribs={"layer": "A-SHEET-TITLE", "height": 1.35, "insert": (dx_elev, plot_l + 5.0)},
    )

    # Append 2D Building Section A-A right next to Elevation
    tmp_sect = "outputs/_tmp_section.dxf"
    _, sect_total_w, _, _ = generate_section_aa_dxf(
        plot_w=plot_w,
        plot_l=plot_l,
        facing=facing,
        output_path=tmp_sect,
        project_type=project_type,
        corner_plot=corner_plot,
        setbacks=setbacks,
        balcony_proj=balcony_proj,
    )
    sect_doc = ezdxf.readfile(tmp_sect)
    dx_sect = dx_elev + elev_total_w + 18.0
    for entity in sect_doc.modelspace():
        entity.translate(dx_sect, 0, 0)

    imp_sect = Importer(sect_doc, master_doc)
    imp_sect.import_modelspace()
    imp_sect.finalize()

    sect_num = elev_num + 1
    master_msp.add_text(
        f"0{sect_num}. 2D SECTION A-A (LIFT, STAIR & FOOTINGS)",
        dxfattribs={"layer": "A-SHEET-TITLE", "height": 1.35, "insert": (dx_sect, plot_l + 5.0)},
    )

    # Master Drawing Title Border enclosing Plans + Elevation + Section + Footings
    total_w = dx_sect + sect_total_w + 14.0
    master_msp.add_lwpolyline(
        [(-8.0, -14.0), (total_w, -14.0), (total_w, plot_l + 9.5), (-8.0, plot_l + 9.5), (-8.0, -14.0)],
        dxfattribs={"layer": "A-SHEET-TITLE"},
    )
    master_msp.add_text(
        f"MASTER ARCHITECTURAL & STRUCTURAL SET | {project_type.upper()} ({fmt_ft_in(plot_w)} x {fmt_ft_in(plot_l)}) | ALL FLOORS + ELEVATION + SECTION A-A + AUTO-DIMS",
        dxfattribs={"layer": "A-SHEET-TITLE", "height": 1.65, "insert": (-5.0, -12.6)},
    )

    master_doc.saveas(output_path)
    return output_path