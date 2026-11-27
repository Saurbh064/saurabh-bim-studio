import ezdxf
import os
from engines.nbc_standards import get_nbc_setbacks


def fmt_ft_in(feet_val):
    total_inches = round(abs(feet_val) * 12)
    ft = total_inches // 12
    inch = total_inches % 12
    return f"{ft}'-{inch}\""


def draw_arch_dim(msp, p1, p2, dim_pos, vertical=False, layer="A-DIM", text_h=0.42, label_override=None):
    """
    Draws clean Neufert/Indian Architectural tick-mark dimension line on layer A-DIM.
    100% compatible with AutoCAD, Matplotlib, and Master DXF Importer (zero block collisions).
    """
    tick = 0.25
    ext_over = 0.35

    if not vertical:
        x1, y1 = p1
        x2, y2 = p2
        if abs(x2 - x1) < 0.2:
            return
        dy = dim_pos
        dir_sign = 1.0 if dy >= y1 else -1.0
        # Extension lines
        msp.add_line((x1, y1 + dir_sign * 0.2), (x1, dy + dir_sign * ext_over), dxfattribs={"layer": layer})
        msp.add_line((x2, y2 + dir_sign * 0.2), (x2, dy + dir_sign * ext_over), dxfattribs={"layer": layer})
        # Dimension line
        msp.add_line((x1 - 0.25, dy), (x2 + 0.25, dy), dxfattribs={"layer": layer})
        # 45-degree architectural ticks
        msp.add_line((x1 - tick, dy - tick), (x1 + tick, dy + tick), dxfattribs={"layer": layer})
        msp.add_line((x2 - tick, dy - tick), (x2 + tick, dy + tick), dxfattribs={"layer": layer})
        # Text
        txt = label_override or fmt_ft_in(abs(x2 - x1))
        msp.add_mtext(
            txt,
            dxfattribs={
                "layer": layer,
                "char_height": text_h,
                "attachment_point": 5,
                "insert": ((x1 + x2) / 2.0, dy + 0.42),
            },
        )
    else:
        x1, y1 = p1
        x2, y2 = p2
        if abs(y2 - y1) < 0.2:
            return
        dx = dim_pos
        dir_sign = 1.0 if dx >= x1 else -1.0
        # Extension lines
        msp.add_line((x1 + dir_sign * 0.2, y1), (dx + dir_sign * ext_over, y1), dxfattribs={"layer": layer})
        msp.add_line((x2 + dir_sign * 0.2, y2), (dx + dir_sign * ext_over, y2), dxfattribs={"layer": layer})
        # Dimension line
        msp.add_line((dx, y1 - 0.25), (dx, y2 + 0.25), dxfattribs={"layer": layer})
        # 45-degree architectural ticks
        msp.add_line((dx - tick, y1 - tick), (dx + tick, y1 + tick), dxfattribs={"layer": layer})
        msp.add_line((dx - tick, y2 - tick), (dx + tick, y2 + tick), dxfattribs={"layer": layer})
        # Text rotated 90 deg
        txt = label_override or fmt_ft_in(abs(y2 - y1))
        msp.add_mtext(
            txt,
            dxfattribs={
                "layer": layer,
                "char_height": text_h,
                "attachment_point": 5,
                "insert": (dx - 0.48, (y1 + y2) / 2.0),
                "rotation": 90.0,
            },
        )


def add_plan_auto_dimensions(msp, plot_w, plot_l, bx0, by0, bx1, by1, col_xs=None, layer="A-DIM"):
    """Adds complete exterior setback chains, built-up dims, overall plot dims & column grid dims."""
    # Bottom Inner Chain: West Setback | Built-up Width | East Setback
    draw_arch_dim(msp, (0, 0), (bx0, 0), dim_pos=-1.6, vertical=False, layer=layer, text_h=0.38)
    draw_arch_dim(msp, (bx0, 0), (bx1, 0), dim_pos=-1.6, vertical=False, layer=layer, text_h=0.38)
    draw_arch_dim(msp, (bx1, 0), (plot_w, 0), dim_pos=-1.6, vertical=False, layer=layer, text_h=0.38)
    # Bottom Outer Chain: Total Plot Width
    draw_arch_dim(msp, (0, 0), (plot_w, 0), dim_pos=-3.4, vertical=False, layer=layer, text_h=0.45)

    # Left Inner Chain: South Setback | Built-up Length | North Setback
    draw_arch_dim(msp, (0, 0), (0, by0), dim_pos=-1.6, vertical=True, layer=layer, text_h=0.38)
    draw_arch_dim(msp, (0, by0), (0, by1), dim_pos=-1.6, vertical=True, layer=layer, text_h=0.38)
    draw_arch_dim(msp, (0, by1), (0, plot_l), dim_pos=-1.6, vertical=True, layer=layer, text_h=0.38)
    # Left Outer Chain: Total Plot Length
    draw_arch_dim(msp, (0, 0), (0, plot_l), dim_pos=-3.5, vertical=True, layer=layer, text_h=0.45)

    # Top Chain: Structural Column Grid Spacing
    if col_xs and len(col_xs) >= 2:
        s_cols = sorted(col_xs)
        for i in range(len(s_cols) - 1):
            draw_arch_dim(msp, (s_cols[i], plot_l), (s_cols[i + 1], plot_l), dim_pos=plot_l + 1.5, vertical=False, layer=layer, text_h=0.38)


def draw_level_marker(msp, x_start, x_end, y_lvl, title, layer="A-DIM", text_layer="A-TEXT-ROOM"):
    """Draws standard architectural elevation datum triangle + level tag."""
    msp.add_line((x_start, y_lvl), (x_end, y_lvl), dxfattribs={"layer": layer})
    # Datum triangle pointing down to level line
    tx = x_end - 2.2
    msp.add_lwpolyline([(tx, y_lvl), (tx - 0.45, y_lvl + 0.65), (tx + 0.45, y_lvl + 0.65), (tx, y_lvl)], dxfattribs={"layer": layer})
    sign = "+" if y_lvl > 0 else "±"
    lvl_str = f"{title} ({sign}{fmt_ft_in(y_lvl)})"
    msp.add_text(lvl_str, dxfattribs={"layer": text_layer, "height": 0.48, "insert": (x_end + 0.4, y_lvl + 0.15)})


def generate_front_elevation_dxf(
    plot_w=33.0,
    plot_l=67.0,
    facing="East",
    output_path="outputs/Front_Elevation_2D.dxf",
    project_type="Mixed Use",
    corner_plot=True,
    setbacks=None,
    balcony_proj=3.0,
):
    """
    Generates a 2D Architectural Front Elevation (.dxf) matching BEP facade elements:
    - Mixed Use (G+3): Stilt Parking, Floating Balconies, Glass Railings, Corner Glazing,
      Vertical Wood Panels, Warm LED Strips, Pergola Crown, Mumty/OHT & Solar PV Array.
    - Residential (G+0): Contemporary Bungalow Porch, Living Glazing, Wood Louvers & Mumty.
    """
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    doc = ezdxf.new("R2018")
    doc.header["$INSUNITS"] = 2  # Feet
    msp = doc.modelspace()

    layers = [
        ("A-ELEV-OUTL", 7, 35),   # White - Primary Building Outline
        ("A-ELEV-SLAB", 1, 25),   # Red - Floor Slabs & Cantilever Fascias
        ("A-ELEV-COLS", 5, 30),   # Blue - Structural Stilt Columns
        ("A-ELEV-GLAZ", 4, 15),   # Cyan - Glass Railings & Corner Glazing
        ("A-ELEV-WOOD", 30, 15),  # Orange - Vertical Wood Panels & Pergola Crown
        ("A-ELEV-LED", 2, 13),    # Yellow - Warm LED Strips & Solar Panels
        ("A-ELEV-GRND", 3, 35),   # Green - Ground Line
        ("A-TEXT-ROOM", 7, 15),   # White - Labels
        ("A-DIM", 8, 9),          # Grey - Auto-Dimensions & Datum Markers
    ]
    for name, color, lw in layers:
        if name not in doc.layers:
            doc.layers.add(name, color=color, lineweight=lw)

    sb = get_nbc_setbacks(plot_w, plot_l, is_corner=corner_plot, custom_setbacks=setbacks)
    if corner_plot:
        sb["south"] = max(sb["south"], balcony_proj + 0.25)
    builtup_w = plot_w - sb["west"] - sb["east"]
    builtup_l = plot_l - sb["south"] - sb["north"]

    # =====================================================================
    # MODE A: MIXED-USE G+3 CONTEMPORARY FRONT ELEVATION (EAST FACADE)
    # =====================================================================
    if project_type == "Mixed Use":
        ew = builtup_l  # East road facade width (~60.75 ft)
        slab_t = 0.65

        # Key Elevation Levels (ft)
        y_gl = 0.0
        y_pl = 2.0
        y_f1 = 12.0   # First Floor Slab (10' Stilt Clear)
        y_f2 = 22.5   # Second Floor Slab (10'-6" Play School)
        y_f3 = 32.5   # Third Floor Slab (10'-0" Typical)
        y_ter = 42.5  # Terrace Slab (10'-0" Typical)
        y_par = 46.0  # 3'-6" Parapet Top
        y_prg = 52.0  # Pergola Crown Top
        y_mum = 53.5  # Staircase Mumty / Lift Machine Room
        y_oht = 58.5  # Overhead Water Tank Top

        # 1. Ground Line & Plinth
        msp.add_line((-5.5, y_gl), (ew + 8.0, y_gl), dxfattribs={"layer": "A-ELEV-GRND"})
        msp.add_lwpolyline([(0, y_gl), (ew, y_gl), (ew, y_pl), (0, y_pl), (0, y_gl)], dxfattribs={"layer": "A-ELEV-OUTL"})

        # 2. Structural Stilt Parking Columns (6 Columns = 5 Bays matching Plan Grid!)
        num_bays = 5
        bay_w = ew / num_bays
        col_xs = [i * bay_w for i in range(num_bays + 1)]
        for cx in col_xs:
            x0, x1 = max(0.0, cx - 0.45), min(ew, cx + 0.45)
            msp.add_lwpolyline([(x0, y_pl), (x1, y_pl), (x1, y_f1), (x0, y_f1), (x0, y_pl)], dxfattribs={"layer": "A-ELEV-COLS"})

        # Ground Floor Right Security Cabin Wall & Window
        sec_x0 = ew - 11.5
        msp.add_lwpolyline([(sec_x0, y_pl), (ew, y_pl), (ew, y_f1), (sec_x0, y_f1), (sec_x0, y_pl)], dxfattribs={"layer": "A-ELEV-OUTL"})
        msp.add_lwpolyline([(sec_x0 + 2.5, y_pl + 3.0), (ew - 2.5, y_pl + 3.0), (ew - 2.5, y_pl + 7.2), (sec_x0 + 2.5, y_pl + 7.2), (sec_x0 + 2.5, y_pl + 3.0)], dxfattribs={"layer": "A-ELEV-GLAZ"})
        msp.add_mtext("STILT CAR & BIKE PARKING\\P(OPEN BAYS)", dxfattribs={"layer": "A-TEXT-ROOM", "char_height": 0.55, "attachment_point": 5, "insert": (ew * 0.42, (y_pl + y_f1) / 2)})
        msp.add_mtext("SECURITY", dxfattribs={"layer": "A-TEXT-ROOM", "char_height": 0.42, "attachment_point": 5, "insert": ((sec_x0 + ew) / 2, y_pl + 1.4)})

        # 3. Upper Building Envelope (1st, 2nd, 3rd Floors + Parapet)
        msp.add_lwpolyline([(0, y_f1), (ew, y_f1), (ew, y_par), (0, y_par), (0, y_f1)], dxfattribs={"layer": "A-ELEV-OUTL"})

        # 4. Floating Cantilever Balcony Slabs + Warm LED Soffit Strips + Glass Railings
        balc_left = -balcony_proj if corner_plot else 0.0
        for flr_idx, y_base in enumerate([y_f1, y_f2, y_f3]):
            flr_top = [y_f2, y_f3, y_ter][flr_idx]
            # Floating Slab Fascia (Red)
            msp.add_lwpolyline([(balc_left, y_base), (ew, y_base), (ew, y_base + slab_t), (balc_left, y_base + slab_t), (balc_left, y_base)], dxfattribs={"layer": "A-ELEV-SLAB"})
            # Warm LED Strip below cantilever balcony soffit (Yellow)
            msp.add_line((balc_left + 0.4, y_base - 0.15), (ew - 0.4, y_base - 0.15), dxfattribs={"layer": "A-ELEV-LED"})

            # 3'-6" Glass Railing along balcony
            rail_y0, rail_y1 = y_base + slab_t, y_base + slab_t + 3.5
            msp.add_lwpolyline([(balc_left, rail_y0), (ew, rail_y0), (ew, rail_y1), (balc_left, rail_y1), (balc_left, rail_y0)], dxfattribs={"layer": "A-ELEV-GLAZ"})
            # Vertical glass railing mullions every 4 ft
            mx = balc_left + 4.0
            while mx < ew:
                msp.add_line((mx, rail_y0), (mx, rail_y1), dxfattribs={"layer": "A-ELEV-GLAZ"})
                mx += 4.0

            # Corner Glazing Feature on South-East Corner (Left side of East Facade)
            cg_x0, cg_x1 = 0.6, 8.5
            msp.add_lwpolyline([(cg_x0, rail_y1), (cg_x1, rail_y1), (cg_x1, flr_top - 1.2), (cg_x0, flr_top - 1.2), (cg_x0, rail_y1)], dxfattribs={"layer": "A-ELEV-GLAZ"})
            msp.add_line(((cg_x0 + cg_x1) / 2, rail_y1), ((cg_x0 + cg_x1) / 2, flr_top - 1.2), dxfattribs={"layer": "A-ELEV-GLAZ"})

            # Sliding Balcony Doors & Windows across facade bays
            for bx in [15.5, 29.0, 44.5]:
                if bx + 6.5 < ew - 1.0:
                    msp.add_lwpolyline([(bx, rail_y1), (bx + 6.5, rail_y1), (bx + 6.5, flr_top - 1.4), (bx, flr_top - 1.4), (bx, rail_y1)], dxfattribs={"layer": "A-ELEV-GLAZ"})
                    msp.add_line((bx + 3.25, rail_y1), (bx + 3.25, flr_top - 1.4), dxfattribs={"layer": "A-ELEV-GLAZ"})

        # Play School Branding Fascia Band on 1st Floor
        msp.add_mtext("PREMIUM PLAY SCHOOL FACADE", dxfattribs={"layer": "A-TEXT-ROOM", "char_height": 0.58, "attachment_point": 5, "insert": (ew * 0.52, y_f1 + 7.2)})
        msp.add_mtext("2ND FLOOR — 1BHK RESIDENCES", dxfattribs={"layer": "A-TEXT-ROOM", "char_height": 0.50, "attachment_point": 5, "insert": (ew * 0.52, y_f2 + 6.8)})
        msp.add_mtext("3RD FLOOR — 1BHK RESIDENCES", dxfattribs={"layer": "A-TEXT-ROOM", "char_height": 0.50, "attachment_point": 5, "insert": (ew * 0.52, y_f3 + 6.8)})

        # 5. Vertical Wood Texture Cladding Panels (Continuous 1st to 3rd Floor Accent Strips!)
        for wx0, wx1 in [(9.8, 13.8), (38.0, 42.0)]:
            msp.add_lwpolyline([(wx0, y_f1), (wx1, y_f1), (wx1, y_par), (wx0, y_par), (wx0, y_f1)], dxfattribs={"layer": "A-ELEV-WOOD"})
            vx = wx0 + 0.5
            while vx < wx1:
                msp.add_line((vx, y_f1), (vx, y_par), dxfattribs={"layer": "A-ELEV-WOOD"})
                vx += 0.5

        # 6. Terrace Slab & Rooftop Features (Pergola Crown, Mumty + OHT, Solar PV Panels)
        msp.add_lwpolyline([(balc_left, y_ter), (ew, y_ter), (ew, y_ter + slab_t), (balc_left, y_ter + slab_t), (balc_left, y_ter)], dxfattribs={"layer": "A-ELEV-SLAB"})

        # Staircase Mumty & Lift Machine Room (Left / SW Core Alignment)
        mum_x0, mum_x1 = 0.0, 14.5
        msp.add_lwpolyline([(mum_x0, y_par), (mum_x1, y_par), (mum_x1, y_mum), (mum_x0, y_mum), (mum_x0, y_par)], dxfattribs={"layer": "A-ELEV-OUTL"})
        msp.add_mtext("MUMTY &\\PLIFT ROOM", dxfattribs={"layer": "A-TEXT-ROOM", "char_height": 0.45, "attachment_point": 5, "insert": ((mum_x0 + mum_x1) / 2, (y_par + y_mum) / 2)})

        # Overhead Water Tank (Above Lift Core)
        oht_x0, oht_x1 = 0.8, 7.2
        msp.add_lwpolyline([(oht_x0, y_mum), (oht_x1, y_mum), (oht_x1, y_oht), (oht_x0, y_oht), (oht_x0, y_mum)], dxfattribs={"layer": "A-ELEV-COLS"})
        msp.add_mtext("OHT", dxfattribs={"layer": "A-TEXT-ROOM", "char_height": 0.48, "attachment_point": 5, "insert": ((oht_x0 + oht_x1) / 2, (y_mum + y_oht) / 2)})

        # Pergola Rooftop Crown (Mid-Front Zone)
        prg_x0, prg_x1 = 15.5, 36.5
        msp.add_lwpolyline([(prg_x0, y_par), (prg_x0 + 0.7, y_par), (prg_x0 + 0.7, y_prg), (prg_x0, y_prg), (prg_x0, y_par)], dxfattribs={"layer": "A-ELEV-WOOD"})
        msp.add_lwpolyline([(prg_x1 - 0.7, y_par), (prg_x1, y_par), (prg_x1, y_prg), (prg_x1 - 0.7, y_prg), (prg_x1 - 0.7, y_par)], dxfattribs={"layer": "A-ELEV-WOOD"})
        msp.add_lwpolyline([(prg_x0 - 0.8, y_prg - 0.8), (prg_x1 + 0.8, y_prg - 0.8), (prg_x1 + 0.8, y_prg), (prg_x0 - 0.8, y_prg), (prg_x0 - 0.8, y_prg - 0.8)], dxfattribs={"layer": "A-ELEV-WOOD"})
        px = prg_x0 + 1.5
        while px < prg_x1 - 1.0:
            msp.add_line((px, y_prg - 0.8), (px, y_prg), dxfattribs={"layer": "A-ELEV-WOOD"})
            px += 1.4
        msp.add_mtext("PERGOLA ROOFTOP CROWN", dxfattribs={"layer": "A-TEXT-ROOM", "char_height": 0.45, "attachment_point": 5, "insert": ((prg_x0 + prg_x1) / 2, y_prg + 1.2)})

        # South-Facing Solar PV Panels Silhouette (Right / North Roof Zone)
        for sx in [ew - 19.0, ew - 13.0, ew - 7.0]:
            msp.add_line((sx, y_par), (sx + 4.8, y_par + 2.6), dxfattribs={"layer": "A-ELEV-LED"})
            msp.add_line((sx, y_par + 0.35), (sx + 4.8, y_par + 2.95), dxfattribs={"layer": "A-ELEV-LED"})
            msp.add_line((sx + 4.4, y_par), (sx + 4.4, y_par + 2.4), dxfattribs={"layer": "A-DIM"})
        msp.add_mtext("SOLAR PV ARRAY", dxfattribs={"layer": "A-TEXT-ROOM", "char_height": 0.42, "attachment_point": 5, "insert": (ew - 11.0, y_par + 4.2)})

        # 7. Elevation Level Datum Markers (Right Side)
        for yl, lbl in [
            (y_gl, "GL"),
            (y_pl, "PLINTH"),
            (y_f1, "1ST FLR"),
            (y_f2, "2ND FLR"),
            (y_f3, "3RD FLR"),
            (y_ter, "TERRACE"),
            (y_par, "PARAPET"),
            (y_mum, "MUMTY"),
            (y_oht, "OHT TOP"),
        ]:
            draw_level_marker(msp, ew + 0.5, ew + 4.5, yl, lbl)

        # 8. Auto-Dimensions (Left Floor-to-Floor + Total Height | Bottom Column Grid + Total Facade)
        lvl_chain = [y_gl, y_pl, y_f1, y_f2, y_f3, y_ter, y_par]
        for i in range(len(lvl_chain) - 1):
            draw_arch_dim(msp, (balc_left, lvl_chain[i]), (balc_left, lvl_chain[i + 1]), dim_pos=balc_left - 1.8, vertical=True, text_h=0.40)
        draw_arch_dim(msp, (balc_left, y_gl), (balc_left, y_oht), dim_pos=balc_left - 3.9, vertical=True, text_h=0.48)

        for i in range(len(col_xs) - 1):
            draw_arch_dim(msp, (col_xs[i], y_gl), (col_xs[i + 1], y_gl), dim_pos=-1.8, vertical=False, text_h=0.40)
        draw_arch_dim(msp, (0, y_gl), (ew, y_gl), dim_pos=-3.7, vertical=False, text_h=0.48)

        msp.add_text(
            f"2D FRONT ELEVATION ({facing.upper()} ROAD FACADE) | MODERN CONTEMPORARY MIXED-USE | TOTAL HEIGHT: {fmt_ft_in(y_oht)}",
            dxfattribs={"layer": "A-DIM", "height": 0.62, "insert": (0, -6.2)},
        )
        doc.saveas(output_path)
        return output_path, ew + 12.0, builtup_w, builtup_l

    # =====================================================================
    # MODE B: UNIVERSAL RESIDENTIAL BUNGALOW FRONT ELEVATION (G+0)
    # =====================================================================
    else:
        ew = builtup_w
        y_gl, y_pl, y_sl, y_par, y_mum = 0.0, 2.0, 12.5, 15.8, 23.0

        msp.add_line((-4.0, y_gl), (ew + 7.0, y_gl), dxfattribs={"layer": "A-ELEV-GRND"})
        msp.add_lwpolyline([(0, y_gl), (ew, y_gl), (ew, y_pl), (0, y_pl), (0, y_gl)], dxfattribs={"layer": "A-ELEV-OUTL"})
        msp.add_lwpolyline([(0, y_pl), (ew, y_pl), (ew, y_par), (0, y_par), (0, y_pl)], dxfattribs={"layer": "A-ELEV-OUTL"})
        msp.add_lwpolyline([(-1.0, y_sl), (ew + 1.0, y_sl), (ew + 1.0, y_sl + 0.6), (-1.0, y_sl + 0.6), (-1.0, y_sl)], dxfattribs={"layer": "A-ELEV-SLAB"})

        # Main Door + Living Glazing + Wood Louvers
        msp.add_lwpolyline([(ew * 0.14, y_pl), (ew * 0.14 + 3.5, y_pl), (ew * 0.14 + 3.5, y_pl + 7.2), (ew * 0.14, y_pl + 7.2), (ew * 0.14, y_pl)], dxfattribs={"layer": "A-ELEV-WOOD"})
        msp.add_lwpolyline([(ew * 0.48, y_pl + 2.5), (ew * 0.85, y_pl + 2.5), (ew * 0.85, y_pl + 7.2), (ew * 0.48, y_pl + 7.2), (ew * 0.48, y_pl + 2.5)], dxfattribs={"layer": "A-ELEV-GLAZ"})
        # Parapet Glass Insert
        msp.add_lwpolyline([(ew * 0.25, y_sl + 1.0), (ew * 0.75, y_sl + 1.0), (ew * 0.75, y_par - 0.4), (ew * 0.25, y_par - 0.4), (ew * 0.25, y_sl + 1.0)], dxfattribs={"layer": "A-ELEV-GLAZ"})
        # Staircase Mumty
        msp.add_lwpolyline([(0.5, y_par), (ew * 0.38, y_par), (ew * 0.38, y_mum), (0.5, y_mum), (0.5, y_par)], dxfattribs={"layer": "A-ELEV-OUTL"})

        for yl, lbl in [(y_gl, "GL"), (y_pl, "PLINTH"), (y_sl, "TERRACE"), (y_par, "PARAPET"), (y_mum, "MUMTY")]:
            draw_level_marker(msp, ew + 0.8, ew + 3.8, yl, lbl)

        for a, b in [(y_gl, y_pl), (y_pl, y_sl), (y_sl, y_par)]:
            draw_arch_dim(msp, (0, a), (0, b), dim_pos=-1.6, vertical=True, text_h=0.38)
        draw_arch_dim(msp, (0, y_gl), (0, y_mum), dim_pos=-3.4, vertical=True, text_h=0.45)
        draw_arch_dim(msp, (0, y_gl), (ew, y_gl), dim_pos=-2.0, vertical=False, text_h=0.45)

        msp.add_text(
            f"2D FRONT ELEVATION ({facing.upper()} FACING RESIDENTIAL) | HEIGHT: {fmt_ft_in(y_mum)}",
            dxfattribs={"layer": "A-DIM", "height": 0.50, "insert": (0, -4.5)},
        )
        doc.saveas(output_path)
        return output_path, ew + 10.0, builtup_w, builtup_l