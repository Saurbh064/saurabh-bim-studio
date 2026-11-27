import json
import io
import math
import zipfile
from engines.nbc_standards import get_nbc_setbacks
from engines.regional_standards import get_region_profile
from engines.bim_qc_healer import run_bim_3d_qc_and_heal


def build_bim_json_spec(
    plot_w=33.0,
    plot_l=67.0,
    facing="East",
    project_type="Mixed Use",
    bhk="2BHK",
    corner_plot=True,
    setbacks=None,
    balcony_proj=3.0,
    region="India (NBC 2016)",
    roof_style="Auto (Region Default)",
):
    """
    Generates complete Global 3D BIM Model Specification in Decimal Feet (Revit Native Units):
    Supports India (NBC 2016), USA (IRC), UK (Building Regs) & Austria (OIB/ÖNORM)
    with Regional Wall Thickness, Floor Heights, Pitched Gable Roof + Chimney, Rooms & Grids.
    """
    prof = get_region_profile(region)
    use_pitched_roof = (
        (roof_style == "Pitched Gable Roof")
        or (roof_style == "Auto (Region Default)" and prof["roof_type"] == "Pitched Gable")
    )

    eff_setbacks = setbacks if (setbacks and region == "India (NBC 2016)") else prof["default_setbacks"]
    sb = get_nbc_setbacks(plot_w, plot_l, is_corner=corner_plot, custom_setbacks=eff_setbacks)
    if corner_plot and project_type == "Mixed Use":
        sb["south"] = max(sb["south"], balcony_proj + 0.25)

    bx0, by0 = sb["west"], sb["south"]
    bx1, by1 = plot_w - sb["east"], plot_l - sb["north"]

    w_ext = prof["ext_wall_ft"]
    w_int = prof["int_wall_ft"]
    flr_h = prof["floor_h_ft"]

    wx_w = bx0 + w_ext / 2.0
    wx_e = bx1 - w_ext / 2.0
    wy_s = by0 + w_ext / 2.0
    wy_n = by1 - w_ext / 2.0

    ix0, iy0 = bx0 + w_ext, by0 + w_ext
    ix1, iy1 = bx1 - w_ext, by1 - w_ext
    iw, il = ix1 - ix0, iy1 - iy0

    spec = {
        "schema_version": "3.0",
        "units": "Feet (Revit Internal Units)",
        "region": prof,
        "region_name": region,
        "project": {
            "type": project_type,
            "plot_w": plot_w,
            "plot_l": plot_l,
            "facing": facing,
            "corner_plot": corner_plot,
            "balcony_proj": balcony_proj,
            "use_pitched_roof": use_pitched_roof,
        },
        "levels": [],
        "grids": {"u_axes": [], "v_axes": []},
        "rooms": [],
        "columns": [],
        "walls": [],
        "slabs": [],
        "railings": [],
        "stairs": [],
        "facade_wood": [],
        "pergola": [],
        "solar_panels": [],
        "oht": [],
        "pitched_roof": None,
    }

    def add_wall(x1, y1, x2, y2, base_lvl, top_lvl, w_type="EXT_9IN", height=10.0, openings=None):
        spec["walls"].append({
            "start": [round(x1, 3), round(y1, 3)],
            "end": [round(x2, 3), round(y2, 3)],
            "base_level": base_lvl,
            "top_level": top_lvl,
            "height_ft": round(height, 3),
            "thickness_ft": round(w_int if "INT" in w_type else w_ext, 3),
            "wall_type": w_type,
            "openings": openings or [],
        })

    def add_slab(points, level_name, slab_type="RCC_SLAB_6IN", thickness_ft=0.6):
        spec["slabs"].append({
            "level": level_name,
            "slab_type": slab_type,
            "thickness_ft": thickness_ft,
            "boundary": [[round(px, 3), round(py, 3)] for px, py in points],
        })

    def add_railing(x1, y1, x2, y2, level_name, height_ft=3.5):
        spec["railings"].append({
            "start": [round(x1, 3), round(y1, 3)],
            "end": [round(x2, 3), round(y2, 3)],
            "level": level_name,
            "height_ft": height_ft,
        })

    def add_room(level_name, number, name, x0, y0, x1, y1, height_ft=9.5):
        if (x1 - x0) < 1.5 or (y1 - y0) < 1.5:
            return
        spec["rooms"].append({
            "level": level_name,
            "number": str(number),
            "name": name,
            "x0": round(x0, 3),
            "y0": round(y0, 3),
            "x1": round(x1, 3),
            "y1": round(y1, 3),
            "height_ft": round(height_ft, 3),
        })

    def attach_pitched_roof(base_lvl, z_plate):
        pitch_deg = prof["roof_pitch_deg"] if prof["roof_pitch_deg"] > 5.0 else 30.0
        overhang = prof["eave_overhang_ft"] if prof["eave_overhang_ft"] > 0.2 else 2.0
        half_wall_w = (bx1 - bx0) / 2.0
        tan_p = math.tan(math.radians(pitch_deg))
        ridge_h = round(half_wall_w * tan_p, 3)
        eave_drop = round(overhang * tan_p, 3)

        # Chimney placed cleanly on West slope near North-West quarter
        chim_x0 = bx0 + half_wall_w * 0.45
        chim_y0 = by0 + (by1 - by0) * 0.70
        spec["pitched_roof"] = {
            "level": base_lvl,
            "z_plate": round(z_plate, 3),
            "pitch_deg": pitch_deg,
            "overhang_ft": overhang,
            "ridge_h": ridge_h,
            "eave_drop": eave_drop,
            "wall_x0": round(bx0, 3),
            "wall_x1": round(bx1, 3),
            "wall_y0": round(by0, 3),
            "wall_y1": round(by1, 3),
            "roof_x0": round(bx0 - overhang, 3),
            "roof_x1": round(bx1 + overhang, 3),
            "roof_y0": round(by0 - overhang, 3),
            "roof_y1": round(by1 + overhang, 3),
            "wall_thick_ft": round(w_ext, 3),
            "roof_thick_ft": 0.75,
            "roof_mat": prof["roof_mat"] if prof["roof_type"] == "Pitched Gable" else "Alpine Terracotta Tile",
            "wall_mat": prof["ext_wall_mat"],
            "chimney": {
                "x0": round(chim_x0, 3),
                "y0": round(chim_y0, 3),
                "x1": round(chim_x0 + 2.4, 3),
                "y1": round(chim_y0 + 2.4, 3),
                "z0": round(z_plate, 3),
                "z1": round(z_plate + ridge_h + 2.2, 3),
            },
        }

    if project_type == "Mixed Use":
        z0 = 0.0
        z1 = 2.0
        z2 = round(z1 + flr_h, 2)
        z3 = round(z2 + flr_h + 0.5, 2)
        z4 = round(z3 + flr_h, 2)
        z5 = round(z4 + flr_h, 2)
        z6 = round(z5 + 3.5, 2)
        z7 = round(z5 + 11.0, 2)

        levels = [
            {"name": "00_Ground_Level", "elevation_ft": z0},
            {"name": "01_Plinth_Level", "elevation_ft": z1},
            {"name": "02_First_Floor_PlaySchool", "elevation_ft": z2},
            {"name": "03_Second_Floor_1BHK", "elevation_ft": z3},
            {"name": "04_Third_Floor_1BHK", "elevation_ft": z4},
            {"name": "05_Terrace_Floor", "elevation_ft": z5},
        ]
        if not use_pitched_roof:
            levels.extend([
                {"name": "06_Parapet_Top", "elevation_ft": z6},
                {"name": "07_Mumty_Roof", "elevation_ft": z7},
            ])
        spec["levels"] = levels

        core_w = min(10.5, iw * 0.43)
        core_h = min(15.0, il * 0.27)
        cx1, cy1 = ix0 + core_w, iy0 + core_h
        lift_x1, lift_y1 = ix0 + 6.0, iy0 + 6.0

        # 1. Structural Grids & RCC Columns
        col_xs = [wx_w, cx1, wx_e]
        num_bays = 5
        col_ys = [wy_s + b * ((wy_n - wy_s) / num_bays) for b in range(num_bays + 1)]

        for tag, gx in zip(["A", "B", "C"], col_xs):
            spec["grids"]["u_axes"].append({
                "tag": tag,
                "start": [round(gx, 3), round(wy_s - 6.0, 3)],
                "end": [round(gx, 3), round(wy_n + 6.0, 3)],
            })
        for idx_y, gy in enumerate(col_ys, start=1):
            spec["grids"]["v_axes"].append({
                "tag": str(idx_y),
                "start": [round(wx_w - 6.0, 3), round(gy, 3)],
                "end": [round(wx_e + 6.5, 3), round(gy, 3)],
            })

        for b, cy_pos in enumerate(col_ys):
            for ci, cx_pos in enumerate(col_xs):
                if ci == 1 and b not in [0, num_bays]:
                    continue
                spec["columns"].append({
                    "x": round(cx_pos, 3),
                    "y": round(cy_pos, 3),
                    "width_ft": round(min(0.85, w_ext), 3),
                    "depth_ft": 1.0,
                    "base_level": "00_Ground_Level",
                    "top_level": "05_Terrace_Floor",
                    "material": "RCC_CONCRETE",
                })

        # 2. Plinth Slab
        add_slab([(bx0, by0), (bx1, by0), (bx1, by1), (bx0, by1)], "01_Plinth_Level", "PLINTH_SLAB", 0.75)

        # 3. Lift Shear Core
        lift_top_lvl = "05_Terrace_Floor" if use_pitched_roof else "07_Mumty_Roof"
        lift_total_h = (z5 - z1) if use_pitched_roof else (z7 - z1)
        lift_doors = [
            {"type": "DOOR", "offset_ft": 1.8, "width_ft": 3.0, "sill_ft": 0.0, "height_ft": 7.0},
            {"type": "DOOR", "offset_ft": 1.8, "width_ft": 3.0, "sill_ft": round(z2 - z1, 2), "height_ft": 7.0},
            {"type": "DOOR", "offset_ft": 1.8, "width_ft": 3.0, "sill_ft": round(z3 - z1, 2), "height_ft": 7.0},
            {"type": "DOOR", "offset_ft": 1.8, "width_ft": 3.0, "sill_ft": round(z4 - z1, 2), "height_ft": 7.0},
        ]
        add_wall(wx_w, lift_y1, lift_x1, lift_y1, "01_Plinth_Level", lift_top_lvl, "SHEAR_LIFT_8IN", lift_total_h)
        add_wall(lift_x1, wy_s, lift_x1, lift_y1, "01_Plinth_Level", lift_top_lvl, "SHEAR_LIFT_8IN", lift_total_h, openings=lift_doors)

        # 4. Dog-Legged Staircase Flights
        stair_y0, stair_y1 = lift_y1 + 0.65, cy1
        stair_mid_y = (stair_y0 + stair_y1) / 2.0
        landing_x = ix0 + 3.2
        for b_lvl, h_ft in [
            ("01_Plinth_Level", z2 - z1),
            ("02_First_Floor_PlaySchool", z3 - z2),
            ("03_Second_Floor_1BHK", z4 - z3),
            ("04_Third_Floor_1BHK", z5 - z4),
        ]:
            spec["stairs"].append({
                "base_level": b_lvl,
                "height_ft": round(h_ft, 2),
                "x0": round(ix0, 3), "x_land": round(landing_x, 3), "x1": round(cx1, 3),
                "y0": round(stair_y0, 3), "y_mid": round(stair_mid_y, 3), "y1": round(stair_y1, 3),
            })

        # 5. Ground Floor
        h_gnd = round(z2 - z1, 2)
        add_wall(wx_w, wy_n, wx_e, wy_n, "01_Plinth_Level", "02_First_Floor_PlaySchool", "EXT_9IN", h_gnd)
        add_wall(wx_w, wy_s, wx_w, wy_n, "01_Plinth_Level", "02_First_Floor_PlaySchool", "EXT_9IN", h_gnd)
        add_wall(wx_w, wy_s, cx1, wy_s, "01_Plinth_Level", "02_First_Floor_PlaySchool", "EXT_9IN", h_gnd)
        sec_x0, sec_y0 = ix1 - 10.5, iy1 - 11.5
        add_wall(wx_e, sec_y0, wx_e, wy_n, "01_Plinth_Level", "02_First_Floor_PlaySchool", "EXT_9IN", h_gnd,
                 openings=[{"type": "WINDOW", "offset_ft": 3.0, "width_ft": 4.5, "sill_ft": 3.0, "height_ft": 4.0}])
        add_wall(sec_x0, sec_y0, sec_x0, wy_n, "01_Plinth_Level", "02_First_Floor_PlaySchool", "INT_4.5IN", h_gnd,
                 openings=[{"type": "DOOR", "offset_ft": 1.2, "width_ft": 3.0, "sill_ft": 0.0, "height_ft": 7.0}])
        add_wall(sec_x0, sec_y0, wx_e, sec_y0, "01_Plinth_Level", "02_First_Floor_PlaySchool", "INT_4.5IN", h_gnd)

        add_room("01_Plinth_Level", "G01", "STILT PARKING / GARAGE", ix0 + 0.5, cy1 + 0.5, sec_x0 - 0.5, iy1 - 0.5, h_gnd - 0.5)
        add_room("01_Plinth_Level", "G02", "SECURITY / UTILITY ROOM", sec_x0 + 0.3, sec_y0 + 0.3, ix1 - 0.3, iy1 - 0.3, h_gnd - 0.5)
        add_room("01_Plinth_Level", "G03", "LIFT LOBBY & ENTRY", cx1 + 0.5, iy0 + 0.5, ix1 - 0.5, cy1 - 0.5, h_gnd - 0.5)

        # 6. Upper Floors
        bp_e = min(balcony_proj, sb["east"] - 0.25)
        bp_s = min(balcony_proj, sb["south"] - 0.20) if corner_plot else 0.0
        wall_len_ew = wx_e - wx_w
        wall_len_ns = wy_n - wy_s

        upper_defs = [
            ("02_First_Floor_PlaySchool", "03_Second_Floor_1BHK", round(z3 - z2, 2), "playschool", "1"),
            ("03_Second_Floor_1BHK", "04_Third_Floor_1BHK", round(z4 - z3, 2), "typical", "2"),
            ("04_Third_Floor_1BHK", "05_Terrace_Floor", round(z5 - z4, 2), "typical", "3"),
        ]
        for b_lvl, t_lvl, h_ft, mode, flr_prefix in upper_defs:
            add_slab([(bx0, by0 - bp_s), (bx1 + bp_e, by0 - bp_s), (bx1 + bp_e, by1), (bx0, by1)], b_lvl, "RCC_SLAB_6IN", 0.65)
            add_railing(bx1 + bp_e - 0.15, by0 - bp_s, bx1 + bp_e - 0.15, by1, b_lvl, 3.5)
            add_railing(bx1, by1 - 0.1, bx1 + bp_e, by1 - 0.1, b_lvl, 3.5)
            if corner_plot:
                add_railing(bx0, by0 - bp_s + 0.15, bx1 + bp_e, by0 - bp_s + 0.15, b_lvl, 3.5)
                add_railing(bx0 + 0.1, by0 - bp_s, bx0 + 0.1, by0, b_lvl, 3.5)

            door_h = min(7.5, h_ft - 1.2)
            s_ops = [o for o in [
                {"type": "SLIDING_DOOR", "offset_ft": max(13.0, wall_len_ew * 0.56), "width_ft": 5.0, "sill_ft": 0.0, "height_ft": door_h}
            ] if o["offset_ft"] + o["width_ft"] < wall_len_ew - 1.0]
            e_ops = [o for o in [
                {"type": "SLIDING_DOOR", "offset_ft": 4.2, "width_ft": 5.0, "sill_ft": 0.0, "height_ft": door_h},
                {"type": "SLIDING_DOOR", "offset_ft": 16.5, "width_ft": 5.0, "sill_ft": 0.0, "height_ft": door_h},
                {"type": "SLIDING_DOOR", "offset_ft": 39.5, "width_ft": 5.0, "sill_ft": 0.0, "height_ft": door_h},
                {"type": "WINDOW", "offset_ft": 51.0, "width_ft": 4.5, "sill_ft": 3.0, "height_ft": min(4.5, h_ft - 4.0)},
            ] if o["offset_ft"] + o["width_ft"] < wall_len_ns - 1.0]
            w_ops = [o for o in [
                {"type": "WINDOW", "offset_ft": 16.5, "width_ft": 4.5, "sill_ft": 3.0, "height_ft": min(4.5, h_ft - 4.0)},
                {"type": "WINDOW", "offset_ft": 40.5, "width_ft": 4.5, "sill_ft": 3.0, "height_ft": min(4.5, h_ft - 4.0)},
            ] if o["offset_ft"] + o["width_ft"] < wall_len_ns - 1.0]

            add_wall(wx_w, wy_s, wx_e, wy_s, b_lvl, t_lvl, "EXT_9IN", h_ft, openings=s_ops)
            add_wall(wx_e, wy_s, wx_e, wy_n, b_lvl, t_lvl, "EXT_9IN", h_ft, openings=e_ops)
            add_wall(wx_e, wy_n, wx_w, wy_n, b_lvl, t_lvl, "EXT_9IN", h_ft)
            add_wall(wx_w, wy_n, wx_w, wy_s, b_lvl, t_lvl, "EXT_9IN", h_ft, openings=w_ops)
            add_wall(wx_w, cy1, cx1, cy1, b_lvl, t_lvl, "INT_4.5IN", h_ft)

            if mode == "playschool":
                y_z2 = cy1 + 15.2
                corr_x0, corr_x1 = cx1, cx1 + 4.0
                add_wall(cx1, cy1, wx_e, cy1, b_lvl, t_lvl, "INT_4.5IN", h_ft,
                         openings=[{"type": "DOOR", "offset_ft": 5.0, "width_ft": 4.0, "sill_ft": 0.0, "height_ft": 7.0}])
                add_wall(corr_x0, y_z2, corr_x0, wy_n, b_lvl, t_lvl, "INT_4.5IN", h_ft,
                         openings=[
                             {"type": "DOOR", "offset_ft": 2.0, "width_ft": 3.2, "sill_ft": 0.0, "height_ft": 7.0},
                             {"type": "DOOR", "offset_ft": 16.0, "width_ft": 3.0, "sill_ft": 0.0, "height_ft": 7.0},
                             {"type": "DOOR", "offset_ft": 23.0, "width_ft": 2.8, "sill_ft": 0.0, "height_ft": 7.0},
                         ])
                add_wall(corr_x1, y_z2, corr_x1, wy_n, b_lvl, t_lvl, "INT_4.5IN", h_ft,
                         openings=[
                             {"type": "DOOR", "offset_ft": 2.0, "width_ft": 3.2, "sill_ft": 0.0, "height_ft": 7.0},
                             {"type": "DOOR", "offset_ft": 17.2, "width_ft": 3.2, "sill_ft": 0.0, "height_ft": 7.0},
                         ])
                add_wall(wx_w, y_z2, corr_x0, y_z2, b_lvl, t_lvl, "INT_4.5IN", h_ft)
                add_wall(corr_x1, y_z2, wx_e, y_z2, b_lvl, t_lvl, "INT_4.5IN", h_ft)
                add_wall(wx_w, y_z2 + 14.5, corr_x0, y_z2 + 14.5, b_lvl, t_lvl, "INT_4.5IN", h_ft)
                add_wall(wx_w, y_z2 + 21.3, corr_x0, y_z2 + 21.3, b_lvl, t_lvl, "INT_4.5IN", h_ft)
                add_wall(corr_x1, y_z2 + 15.2, wx_e, y_z2 + 15.2, b_lvl, t_lvl, "INT_4.5IN", h_ft)

                add_room(b_lvl, "101", "RECEPTION & LOBBY", cx1 + 0.3, iy0 + 0.3, ix1 - 0.3, cy1 - 0.3, h_ft - 0.5)
                add_room(b_lvl, "102", "OPEN ACTIVITY HALL", ix0 + 0.3, cy1 + 0.3, ix1 - 0.3, y_z2 - 0.3, h_ft - 0.5)
                add_room(b_lvl, "103", "CORRIDOR", corr_x0 + 0.25, y_z2 + 0.3, corr_x1 - 0.25, iy1 - 0.3, h_ft - 0.5)
                add_room(b_lvl, "104", "ROOM / STUDIO 1", ix0 + 0.3, y_z2 + 0.3, corr_x0 - 0.3, y_z2 + 14.2, h_ft - 0.5)
                add_room(b_lvl, "105", "PANTRY", ix0 + 0.3, y_z2 + 14.8, corr_x0 - 0.3, y_z2 + 21.0, h_ft - 0.5)
                add_room(b_lvl, "106", "WASHROOM", ix0 + 0.3, y_z2 + 21.6, corr_x0 - 0.3, iy1 - 0.3, h_ft - 0.5)
                add_room(b_lvl, "107", "ROOM / STUDIO 2", corr_x1 + 0.3, y_z2 + 0.3, ix1 - 0.3, y_z2 + 14.9, h_ft - 0.5)
                add_room(b_lvl, "108", "ADMIN & STAFF OFFICE", corr_x1 + 0.3, y_z2 + 15.5, ix1 - 0.3, iy1 - 0.3, h_ft - 0.5)
            else:
                corr_x1 = cx1 + 3.75
                y_split = iy0 + il * 0.58
                add_wall(cx1, cy1, cx1, y_split, b_lvl, t_lvl, "INT_4.5IN", h_ft)
                add_wall(corr_x1, wy_s, corr_x1, y_split, b_lvl, t_lvl, "INT_4.5IN", h_ft,
                         openings=[{"type": "DOOR", "offset_ft": 12.2, "width_ft": 3.2, "sill_ft": 0.0, "height_ft": 7.0}])
                add_wall(wx_w, y_split, wx_e, y_split, b_lvl, t_lvl, "INT_4.5IN", h_ft,
                         openings=[
                             {"type": "DOOR", "offset_ft": max(1.2, (cx1 - wx_w) - 3.6), "width_ft": 3.0, "sill_ft": 0.0, "height_ft": 7.0},
                             {"type": "DOOR", "offset_ft": (cx1 - wx_w) + 0.4, "width_ft": 3.1, "sill_ft": 0.0, "height_ft": 7.0},
                         ])
                add_wall(corr_x1, iy0 + 10.6, wx_e, iy0 + 10.6, b_lvl, t_lvl, "INT_4.5IN", h_ft,
                         openings=[{"type": "DOOR", "offset_ft": 0.6, "width_ft": 3.0, "sill_ft": 0.0, "height_ft": 7.0}])
                add_wall(wx_w, cy1 + 5.8, cx1, cy1 + 5.8, b_lvl, t_lvl, "INT_4.5IN", h_ft,
                         openings=[{"type": "DOOR", "offset_ft": max(1.0, (cx1 - wx_w) - 3.0), "width_ft": 2.5, "sill_ft": 0.0, "height_ft": 7.0}])
                add_wall(wx_w, y_split + 13.0, wx_e, y_split + 13.0, b_lvl, t_lvl, "INT_4.5IN", h_ft,
                         openings=[
                             {"type": "DOOR", "offset_ft": max(1.2, (cx1 - wx_w) - 3.6), "width_ft": 2.8, "sill_ft": 0.0, "height_ft": 7.0},
                             {"type": "DOOR", "offset_ft": (cx1 - wx_w) + 0.9, "width_ft": 3.0, "sill_ft": 0.0, "height_ft": 7.0},
                         ])
                add_wall(cx1, y_split + 13.0, cx1, wy_n, b_lvl, t_lvl, "INT_4.5IN", h_ft)

                add_room(b_lvl, f"{flr_prefix}01", "UNIT 1: BEDROOM", corr_x1 + 0.3, iy0 + 0.3, ix1 - 0.3, iy0 + 10.3, h_ft - 0.5)
                add_room(b_lvl, f"{flr_prefix}02", "UNIT 1: LIVING & KITCHEN", corr_x1 + 0.3, iy0 + 10.9, ix1 - 0.3, y_split - 0.3, h_ft - 0.5)
                add_room(b_lvl, f"{flr_prefix}03", "COMMON CORRIDOR", cx1 + 0.25, cy1 + 0.3, corr_x1 - 0.25, y_split - 0.3, h_ft - 0.5)
                add_room(b_lvl, f"{flr_prefix}04", "UNIT 2: BATH", ix0 + 0.3, cy1 + 0.3, cx1 - 0.3, cy1 + 5.5, h_ft - 0.5)
                add_room(b_lvl, f"{flr_prefix}05", "UNIT 2: BEDROOM", ix0 + 0.3, cy1 + 6.1, cx1 - 0.3, y_split - 0.3, h_ft - 0.5)
                add_room(b_lvl, f"{flr_prefix}06", "UNIT 2: LIVING & DINING", ix0 + 0.3, y_split + 0.3, ix1 - 0.3, y_split + 12.7, h_ft - 0.5)
                add_room(b_lvl, f"{flr_prefix}07", "UNIT 2: UTILITY & WC", ix0 + 0.3, y_split + 13.3, cx1 - 0.3, iy1 - 0.3, h_ft - 0.5)
                add_room(b_lvl, f"{flr_prefix}08", "UNIT 2: KITCHEN", cx1 + 0.3, y_split + 13.3, ix1 - 0.3, iy1 - 0.3, h_ft - 0.5)

        # 7. Vertical Wood Cladding (for Flat Contemporary Facade)
        if not use_pitched_roof:
            for wy0, wy1 in [(by0 + 11.5, by0 + 14.5), (by0 + 31.0, by0 + 34.0)]:
                spec["facade_wood"].append({
                    "x": round(bx1 + bp_e - 0.12, 3),
                    "y0": round(wy0, 3), "y1": round(wy1, 3),
                    "z0": z2, "z1": z6,
                })

        # 8. Roof Assembly: Pitched Gable (USA/UK/Austria) vs Flat RCC Terrace (India)
        if use_pitched_roof:
            add_slab([(bx0, by0), (bx1, by0), (bx1, by1), (bx0, by1)], "05_Terrace_Floor", "ATTIC_FLOOR_SLAB", 0.65)
            attach_pitched_roof("05_Terrace_Floor", z5)
        else:
            add_slab([(bx0, by0 - bp_s), (bx1 + bp_e, by0 - bp_s), (bx1 + bp_e, by1), (bx0, by1)], "05_Terrace_Floor", "TERRACE_SLAB", 0.65)
            add_wall(cx1, wy_s, wx_e, wy_s, "05_Terrace_Floor", "06_Parapet_Top", "PARAPET_9IN", 3.5)
            add_wall(wx_e, wy_s, wx_e, wy_n, "05_Terrace_Floor", "06_Parapet_Top", "PARAPET_9IN", 3.5)
            add_wall(wx_e, wy_n, wx_w, wy_n, "05_Terrace_Floor", "06_Parapet_Top", "PARAPET_9IN", 3.5)
            add_wall(wx_w, wy_n, wx_w, cy1, "05_Terrace_Floor", "06_Parapet_Top", "PARAPET_9IN", 3.5)

            add_wall(wx_w, cy1, cx1, cy1, "05_Terrace_Floor", "07_Mumty_Roof", "EXT_9IN", 11.0,
                     openings=[{"type": "DOOR", "offset_ft": max(1.2, (cx1 - wx_w) - 3.6), "width_ft": 3.2, "sill_ft": 0.0, "height_ft": 7.0}])
            add_wall(cx1, wy_s, cx1, cy1, "05_Terrace_Floor", "07_Mumty_Roof", "EXT_9IN", 11.0)
            add_wall(wx_w, wy_s, cx1, wy_s, "05_Terrace_Floor", "07_Mumty_Roof", "EXT_9IN", 11.0)
            add_wall(wx_w, wy_s, wx_w, cy1, "05_Terrace_Floor", "07_Mumty_Roof", "EXT_9IN", 11.0)
            add_slab([(bx0, by0), (cx1 + w_ext / 2.0, by0), (cx1 + w_ext / 2.0, cy1 + w_ext / 2.0), (bx0, cy1 + w_ext / 2.0)], "07_Mumty_Roof", "MUMTY_SLAB", 0.6)

            add_room("05_Terrace_Floor", "T01", "PERGOLA SEATING DECK", cx1 + 1.5, iy0 + 1.5, ix1 - 1.5, iy0 + 14.5, 9.0)
            add_room("05_Terrace_Floor", "T02", "OPEN TERRACE & WALKWAY", ix0 + 1.0, cy1 + 2.0, ix1 - 1.0, iy1 - 18.0, 9.0)
            add_room("05_Terrace_Floor", "T03", "SOLAR PV ARRAY (10 kW)", ix0 + 1.5, iy1 - 16.5, ix1 - 1.5, iy1 - 1.5, 9.0)

            spec["oht"].append({
                "x0": round(ix0, 3), "y0": round(iy0, 3),
                "x1": round(lift_x1, 3), "y1": round(lift_y1, 3),
                "z0": z7, "z1": z7 + 5.0,
            })

            px0, py0, px1, py1 = cx1 + 1.5, iy0 + 1.5, ix1 - 1.5, iy0 + 14.5
            spec["pergola"].append({
                "x0": round(px0, 3), "y0": round(py0, 3),
                "x1": round(px1, 3), "y1": round(py1, 3),
                "z_base": z5, "z_top": z5 + 9.5,
            })

            sol_x0, sol_x1 = ix0 + 2.0, ix1 - 6.0
            sol_y0, sol_y1 = iy1 - 16.0, iy1 - 2.5
            rows, cols = 3, 4
            pw, ph = (sol_x1 - sol_x0) / cols, (sol_y1 - sol_y0) / rows
            for r in range(rows):
                for c in range(cols):
                    spec["solar_panels"].append({
                        "x0": round(sol_x0 + c * pw + 0.3, 3),
                        "x1": round(sol_x0 + (c + 1) * pw - 0.3, 3),
                        "y0": round(sol_y0 + r * ph + 0.4, 3),
                        "y1": round(sol_y0 + (r + 1) * ph - 0.4, 3),
                        "z_base": z5 + 0.7,
                    })

    else:
        # UNIVERSAL RESIDENTIAL / VILLA / SUBURBAN HOUSE (INDIA, USA, UK, AUSTRIA)
        z0 = 0.0
        z1 = 2.0
        z2 = round(z1 + flr_h, 2)
        z3 = round(z2 + 3.3, 2)

        spec["levels"] = [
            {"name": "00_Ground_Level", "elevation_ft": z0},
            {"name": "01_Plinth_Level", "elevation_ft": z1},
            {"name": "02_Roof_Plate_Level", "elevation_ft": z2},
        ]
        if not use_pitched_roof:
            spec["levels"].append({"name": "03_Parapet_Top", "elevation_ft": z3})

        split_x = ix0 + iw * 0.50
        y_south = iy0 + il * 0.35
        y_mid = y_south + w_int + 4.8

        for tag, gx in zip(["A", "B", "C"], [wx_w, split_x, wx_e]):
            spec["grids"]["u_axes"].append({"tag": tag, "start": [round(gx, 3), round(wy_s - 5.0, 3)], "end": [round(gx, 3), round(wy_n + 5.0, 3)]})
        for idx_y, gy in enumerate([wy_s, y_south, y_mid, wy_n], start=1):
            spec["grids"]["v_axes"].append({"tag": str(idx_y), "start": [round(wx_w - 5.0, 3), round(gy, 3)], "end": [round(wx_e + 5.0, 3), round(gy, 3)]})

        for cx in [wx_w, split_x, wx_e]:
            for cy in [wy_s, y_south, y_mid, wy_n]:
                spec["columns"].append({
                    "x": round(cx, 3), "y": round(cy, 3),
                    "width_ft": round(min(0.85, w_ext), 3), "depth_ft": 0.9,
                    "base_level": "00_Ground_Level", "top_level": "02_Roof_Plate_Level",
                    "material": "RCC_CONCRETE",
                })

        add_slab([(bx0, by0), (bx1, by0), (bx1, by1), (bx0, by1)], "01_Plinth_Level", "PLINTH_SLAB", 0.65)

        wall_len_ns = wy_n - wy_s
        door_h = min(7.2, flr_h - 1.2)
        win_h = min(4.5, flr_h - 4.0)
        e_ops = [
            {"type": "WINDOW", "offset_ft": 3.0, "width_ft": 4.2, "sill_ft": 3.0, "height_ft": win_h},
            {"type": "SLIDING_DOOR", "offset_ft": wall_len_ns * 0.50, "width_ft": 5.0, "sill_ft": 0.0, "height_ft": door_h},
            {"type": "DOOR", "offset_ft": max(1.2, wall_len_ns - 4.8), "width_ft": 3.5, "sill_ft": 0.0, "height_ft": door_h},
        ]
        w_ops = [
            {"type": "WINDOW", "offset_ft": 3.5, "width_ft": 4.2, "sill_ft": 3.0, "height_ft": win_h},
            {"type": "WINDOW", "offset_ft": wall_len_ns * 0.62, "width_ft": 4.2, "sill_ft": 3.0, "height_ft": win_h},
        ]
        s_ops = [
            {"type": "WINDOW", "offset_ft": 3.5, "width_ft": 4.5, "sill_ft": 3.0, "height_ft": win_h},
        ] if (wx_e - wx_w) > 12.0 else []

        add_wall(wx_w, wy_s, wx_e, wy_s, "01_Plinth_Level", "02_Roof_Plate_Level", "EXT_9IN", flr_h, openings=s_ops)
        add_wall(wx_e, wy_s, wx_e, wy_n, "01_Plinth_Level", "02_Roof_Plate_Level", "EXT_9IN", flr_h, openings=e_ops)
        add_wall(wx_e, wy_n, wx_w, wy_n, "01_Plinth_Level", "02_Roof_Plate_Level", "EXT_9IN", flr_h)
        add_wall(wx_w, wy_n, wx_w, wy_s, "01_Plinth_Level", "02_Roof_Plate_Level", "EXT_9IN", flr_h, openings=w_ops)

        add_wall(wx_w, y_south, wx_e, y_south, "01_Plinth_Level", "02_Roof_Plate_Level", "INT_4.5IN", flr_h,
                 openings=[
                     {"type": "DOOR", "offset_ft": max(1.2, (split_x - wx_w) - 3.6), "width_ft": 3.0, "sill_ft": 0.0, "height_ft": 7.0},
                     {"type": "DOOR", "offset_ft": (split_x - wx_w) + 0.8, "width_ft": 3.0, "sill_ft": 0.0, "height_ft": 7.0},
                 ])
        add_wall(wx_w, y_mid, split_x, y_mid, "01_Plinth_Level", "02_Roof_Plate_Level", "INT_4.5IN", flr_h,
                 openings=[{"type": "DOOR", "offset_ft": max(1.2, (split_x - wx_w) - 3.6), "width_ft": 3.0, "sill_ft": 0.0, "height_ft": 7.0}])
        add_wall(split_x, wy_s, split_x, y_south, "01_Plinth_Level", "02_Roof_Plate_Level", "INT_4.5IN", flr_h)
        add_wall(split_x, y_mid, split_x, wy_n, "01_Plinth_Level", "02_Roof_Plate_Level", "INT_4.5IN", flr_h)

        # Roof: Pitched Gable (USA/UK/Austria) vs Flat RCC Slab + Parapet (India)
        if use_pitched_roof:
            add_slab([(bx0, by0), (bx1, by0), (bx1, by1), (bx0, by1)], "02_Roof_Plate_Level", "CEILING_SLAB", 0.55)
            attach_pitched_roof("02_Roof_Plate_Level", z2)
        else:
            add_slab([(bx0 - 1.0, by0 - 1.0), (bx1 + 1.0, by0 - 1.0), (bx1 + 1.0, by1 + 1.0), (bx0 - 1.0, by1 + 1.0)], "02_Roof_Plate_Level", "ROOF_SLAB", 0.65)
            add_wall(wx_w, wy_s, wx_e, wy_s, "02_Roof_Plate_Level", "03_Parapet_Top", "PARAPET_9IN", 3.3)
            add_wall(wx_e, wy_s, wx_e, wy_n, "02_Roof_Plate_Level", "03_Parapet_Top", "PARAPET_9IN", 3.3)
            add_wall(wx_e, wy_n, wx_w, wy_n, "02_Roof_Plate_Level", "03_Parapet_Top", "PARAPET_9IN", 3.3)
            add_wall(wx_w, wy_n, wx_w, wy_s, "02_Roof_Plate_Level", "03_Parapet_Top", "PARAPET_9IN", 3.3)

        # Regional Room Naming
        if "USA" in region:
            r_names = ("PRIMARY SUITE", "OPEN KITCHEN & ISLAND", "FULL BATHROOM", "GUEST BEDROOM / DEN", "GREAT ROOM & DINING")
        elif "UK" in region:
            r_names = ("MASTER BEDROOM", "KITCHEN & UTILITY", "FAMILY BATHROOM", "BEDROOM 2", "LOUNGE & DINING")
        elif "Austria" in region:
            r_names = ("SCHLAFZIMMER 1", "KÜCHE & SPEIS", "BAD / WC", "ZIMMER 2", "WOHN- & ESSBEREICH")
        else:
            r_names = ("MASTER BEDROOM", "KITCHEN", "COMMON TOILET", "BEDROOM 2", "LIVING & DINING")

        add_room("01_Plinth_Level", "101", r_names[0], ix0 + 0.3, iy0 + 0.3, split_x - 0.3, y_south - 0.3, flr_h - 0.5)
        add_room("01_Plinth_Level", "102", r_names[1], split_x + 0.3, iy0 + 0.3, ix1 - 0.3, y_south - 0.3, flr_h - 0.5)
        add_room("01_Plinth_Level", "103", r_names[2], ix0 + 0.3, y_south + 0.3, split_x - 0.3, y_mid - 0.3, flr_h - 0.5)
        add_room("01_Plinth_Level", "104", r_names[3], ix0 + 0.3, y_mid + 0.3, split_x - 0.3, iy1 - 0.3, flr_h - 0.5)
        add_room("01_Plinth_Level", "105", r_names[4], split_x + 0.3, y_south + 0.3, ix1 - 0.3, iy1 - 0.3, flr_h - 0.5)

    healed = run_bim_3d_qc_and_heal(spec)
    roof_tag = f"Pitched Gable ({spec['pitched_roof']['pitch_deg']}°)" if spec.get("pitched_roof") else "Flat RCC Terrace"
    healed["qc_logs"].insert(
        0,
        f"Regional Code Applied: {prof['code']} | Ext Wall: {round(w_ext * 304.8)}mm | Roof: {roof_tag}.",
    )
    return healed


def get_pyrevit_tag_dim_script():
    return '''# -*- coding: utf-8 -*-
from Autodesk.Revit.DB import (
    Transaction, FilteredElementCollector, BuiltInCategory,
    ViewPlan, ViewType, Grid, Reference, ReferenceArray,
    Line, XYZ, UV, LinkElementId, LocationPoint
)

try:
    from pyrevit import forms
    HAS_PYREVIT = True
except Exception:
    HAS_PYREVIT = False

doc = __revit__.ActiveUIDocument.Document


def get_grid_groups(doc):
    v_grids, h_grids = [], []
    for g in FilteredElementCollector(doc).OfClass(Grid):
        c = g.Curve
        p0, p1 = c.GetEndPoint(0), c.GetEndPoint(1)
        if abs(p1.X - p0.X) < abs(p1.Y - p0.Y):
            v_grids.append((p0.X, g, min(p0.Y, p1.Y), max(p0.Y, p1.Y)))
        else:
            h_grids.append((p0.Y, g, min(p0.X, p1.X), max(p0.X, p1.X)))
    v_grids.sort(key=lambda t: t[0])
    h_grids.sort(key=lambda t: t[0])
    return v_grids, h_grids


def add_grid_dimensions_to_view(doc, view, v_grids, h_grids):
    dims_added = 0
    if len(v_grids) >= 2:
        min_y = min(t[2] for t in v_grids)
        min_x, max_x = v_grids[0][0], v_grids[-1][0]
        try:
            ref_chain = ReferenceArray()
            for _, g, _, _ in v_grids:
                ref_chain.Append(Reference(g))
            doc.Create.NewDimension(view, Line.CreateBound(XYZ(min_x, min_y + 2.5, 0.0), XYZ(max_x, min_y + 2.5, 0.0)), ref_chain)
            dims_added += 1
            if len(v_grids) > 2:
                ref_ov = ReferenceArray()
                ref_ov.Append(Reference(v_grids[0][1]))
                ref_ov.Append(Reference(v_grids[-1][1]))
                doc.Create.NewDimension(view, Line.CreateBound(XYZ(min_x, min_y + 0.5, 0.0), XYZ(max_x, min_y + 0.5, 0.0)), ref_ov)
                dims_added += 1
        except Exception:
            pass

    if len(h_grids) >= 2:
        min_x = min(t[2] for t in h_grids)
        min_y, max_y = h_grids[0][0], h_grids[-1][0]
        try:
            ref_chain = ReferenceArray()
            for _, g, _, _ in h_grids:
                ref_chain.Append(Reference(g))
            doc.Create.NewDimension(view, Line.CreateBound(XYZ(min_x + 2.5, min_y, 0.0), XYZ(min_x + 2.5, max_y, 0.0)), ref_chain)
            dims_added += 1
            if len(h_grids) > 2:
                ref_ov = ReferenceArray()
                ref_ov.Append(Reference(h_grids[0][1]))
                ref_ov.Append(Reference(h_grids[-1][1]))
                doc.Create.NewDimension(view, Line.CreateBound(XYZ(min_x + 0.5, min_y, 0.0), XYZ(min_x + 0.5, max_y, 0.0)), ref_ov)
                dims_added += 1
        except Exception:
            pass
    return dims_added


def main():
    floor_plans = [
        v for v in FilteredElementCollector(doc).OfClass(ViewPlan)
        if not v.IsTemplate and v.ViewType == ViewType.FloorPlan and v.GenLevel is not None
    ]
    rooms = list(FilteredElementCollector(doc).OfCategory(BuiltInCategory.OST_Rooms).WhereElementIsNotElementType())
    v_grids, h_grids = get_grid_groups(doc)

    tags_created = 0
    dims_created = 0

    t = Transaction(doc, "Saurabh BIM Studio - Auto Room Tags & Grid Dimensions")
    t.Start()
    try:
        for vp in floor_plans:
            lvl_id = vp.GenLevel.Id
            for rm in rooms:
                try:
                    if rm.LevelId == lvl_id and rm.Area > 0.1 and isinstance(rm.Location, LocationPoint):
                        pt = rm.Location.Point
                        doc.Create.NewRoomTag(LinkElementId(rm.Id), UV(pt.X, pt.Y), vp.Id)
                        tags_created += 1
                except Exception:
                    continue
            dims_created += add_grid_dimensions_to_view(doc, vp, v_grids, h_grids)

        t.Commit()
        msg = "Auto-Drafting Complete!\\nRoom Tags Placed: {}\\nGrid Dimension Chains: {}".format(tags_created, dims_created)
        if HAS_PYREVIT:
            forms.alert(msg, title="Saurabh BIM Studio")
        else:
            print(msg)
    except Exception as e:
        t.RollBack()
        print("Error: {}".format(e))


if __name__ == "__main__":
    main()
'''


def get_pyrevit_script_code():
    return get_pyrevit_tag_dim_script()


def create_pyrevit_bundle_zip(spec: dict):
    buf = io.BytesIO()
    yaml_txt = (
        "title: Auto-Tag & Dims\n"
        "tooltip: Places Room Name Tags and Grid Dimensions across all Floor Plans in Revit.\n"
        "author: Saurabh BIM Studio\n"
    )
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("bim_model_spec.json", json.dumps(spec, indent=2))
        zf.writestr(
            "SaurabhBIM.extension/BEP_3D.tab/Drafting.panel/AutoTagDims.pushbutton/script.py",
            get_pyrevit_tag_dim_script(),
        )
        zf.writestr(
            "SaurabhBIM.extension/BEP_3D.tab/Drafting.panel/AutoTagDims.pushbutton/bundle.yaml",
            yaml_txt,
        )
    buf.seek(0)
    return buf