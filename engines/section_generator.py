import ezdxf
import os
from engines.nbc_standards import get_nbc_setbacks
from engines.elevation_dims import fmt_ft_in, draw_arch_dim, draw_level_marker


def generate_section_aa_dxf(
    plot_w=33.0,
    plot_l=67.0,
    facing="East",
    output_path="outputs/Building_Section_AA.dxf",
    project_type="Mixed Use",
    corner_plot=True,
    setbacks=None,
    balcony_proj=3.0,
):
    """
    Generates 2D Architectural & Structural Section A-A (.dxf) cutting through:
    - RCC Isolated Footings & Lift Pit (Substructure)
    - SW Lift Shaft & Dog-Legged Staircase Flights (Vertical Core)
    - Floor Slabs, RCC Beams, Interior Partition Cuts & Balconies
    - Terrace Parapet, Pergola Crown, Mumty, OHT & Solar PV Array
    """
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    doc = ezdxf.new("R2018")
    doc.header["$INSUNITS"] = 2  # Feet
    msp = doc.modelspace()

    layers = [
        ("A-SECT-CUT", 1, 35),     # Red - Cut Structural Slabs, Beams & Outer Walls
        ("A-SECT-FNDN", 5, 30),    # Blue - RCC Footings, Columns & Lift Pit
        ("A-SECT-INT", 4, 18),     # Cyan - Cut Internal Partitions & Doors
        ("A-SECT-STAIR", 6, 20),   # Magenta - Cut Staircase Flights & Landings
        ("A-SECT-ELEM", 30, 15),   # Orange - Pergola, Balconies & Railings
        ("A-SECT-SOLAR", 2, 15),   # Yellow - Solar PV Array & Lift Car
        ("A-SECT-GRND", 3, 35),    # Green - Ground / Earth Line
        ("A-TEXT-ROOM", 7, 15),    # White - Section Room Labels
        ("A-DIM", 8, 9),           # Grey - Auto-Dimensions & Level Markers
    ]
    for name, color, lw in layers:
        if name not in doc.layers:
            doc.layers.add(name, color=color, lineweight=lw)

    sb = get_nbc_setbacks(plot_w, plot_l, is_corner=corner_plot, custom_setbacks=setbacks)
    if corner_plot:
        sb["south"] = max(sb["south"], balcony_proj + 0.25)
    builtup_w = plot_w - sb["west"] - sb["east"]
    builtup_l = plot_l - sb["south"] - sb["north"]

    def draw_footing(cx, y_top, depth=5.0, fw=4.5, fh=1.4):
        """Draws RCC Isolated Footing + Pedestal Column below Ground Level."""
        y_bot = -depth
        # Column shaft below GL
        msp.add_lwpolyline([(cx - 0.45, y_bot + fh), (cx + 0.45, y_bot + fh), (cx + 0.45, y_top), (cx - 0.45, y_top), (cx - 0.45, y_bot + fh)], dxfattribs={"layer": "A-SECT-FNDN"})
        # Stepped Footing Pad
        msp.add_lwpolyline([(cx - fw / 2, y_bot), (cx + fw / 2, y_bot), (cx + fw / 2, y_bot + fh * 0.6), (cx + 0.45, y_bot + fh), (cx - 0.45, y_bot + fh), (cx - fw / 2, y_bot + fh * 0.6), (cx - fw / 2, y_bot)], dxfattribs={"layer": "A-SECT-FNDN"})
        # PCC Bed (6" below footing)
        msp.add_lwpolyline([(cx - fw / 2 - 0.4, y_bot - 0.5), (cx + fw / 2 + 0.4, y_bot - 0.5), (cx + fw / 2 + 0.4, y_bot), (cx - fw / 2 - 0.4, y_bot), (cx - fw / 2 - 0.4, y_bot - 0.5)], dxfattribs={"layer": "A-DIM"})

    def draw_stair_flight(x_start, x_end, y_bot, y_top):
        """Draws dog-legged staircase flight with mid-landing cut in section."""
        y_mid = (y_bot + y_top) / 2.0
        x_land = x_start + 3.0
        # Mid-landing slab
        msp.add_lwpolyline([(x_start, y_mid - 0.5), (x_land, y_mid - 0.5), (x_land, y_mid), (x_start, y_mid), (x_start, y_mid - 0.5)], dxfattribs={"layer": "A-SECT-STAIR"})
        # Lower flight waist slab + steps (Right to Left UP)
        msp.add_line((x_end, y_bot), (x_land, y_mid), dxfattribs={"layer": "A-SECT-STAIR"})
        msp.add_line((x_end, y_bot - 0.55), (x_land, y_mid - 0.55), dxfattribs={"layer": "A-SECT-STAIR"})
        steps = 8
        dx = (x_end - x_land) / steps
        dy = (y_mid - y_bot) / steps
        pts_low = [(x_end, y_bot)]
        for i in range(steps):
            cx = x_end - i * dx
            cy = y_bot + i * dy
            pts_low.append((cx, cy + dy))
            pts_low.append((cx - dx, cy + dy))
        msp.add_lwpolyline(pts_low, dxfattribs={"layer": "A-SECT-STAIR"})
        # Upper flight waist slab (Left to Right UP)
        msp.add_line((x_land, y_mid), (x_end, y_top), dxfattribs={"layer": "A-SECT-STAIR"})
        msp.add_line((x_land, y_mid - 0.55), (x_end, y_top - 0.55), dxfattribs={"layer": "A-SECT-STAIR"})

    # =====================================================================
    # MODE A: MIXED-USE G+3 LONGITUDINAL SECTION A-A (THROUGH CORE & HALLS)
    # =====================================================================
    if project_type == "Mixed Use":
        sw = builtup_l
        slab_t = 0.65
        beam_d = 1.25
        y_fnd = -5.0
        y_pit = -4.2
        y_gl = 0.0
        y_pl = 2.0
        y_f1 = 12.0
        y_f2 = 22.5
        y_f3 = 32.5
        y_ter = 42.5
        y_par = 46.0
        y_prg = 52.0
        y_mum = 53.5
        y_oht = 58.5

        # 1. Ground Line & Earth Hatch Indicator
        msp.add_line((-5.5, y_gl), (sw + 8.0, y_gl), dxfattribs={"layer": "A-SECT-GRND"})
        # Plinth Filling & Plinth Slab
        msp.add_lwpolyline([(0, y_gl), (sw, y_gl), (sw, y_pl), (0, y_pl), (0, y_gl)], dxfattribs={"layer": "A-SECT-CUT"})
        msp.add_mtext("COMPACTED MURUM FILLING + PCC", dxfattribs={"layer": "A-DIM", "char_height": 0.36, "attachment_point": 5, "insert": (sw * 0.55, 1.0)})

        # 2. Structural Grid Columns & RCC Footings (6 Columns = 5 Bays)
        num_bays = 5
        bay_w = sw / num_bays
        col_xs = [i * bay_w for i in range(num_bays + 1)]
        for idx, cx in enumerate(col_xs):
            if idx == 0:
                continue  # Left corner sits on Lift Pit Raft
            draw_footing(cx, y_pl, depth=5.0)
            # Continuous Column line from Plinth to Terrace
            x0, x1 = max(0.0, cx - 0.40), min(sw, cx + 0.40)
            msp.add_lwpolyline([(x0, y_pl), (x1, y_pl), (x1, y_ter), (x0, y_ter), (x0, y_pl)], dxfattribs={"layer": "A-SECT-FNDN"})

        # 3. SW Core Cut: Lift Pit (-4'-2") + Lift Shaft + Lift Car + Dog-Legged Staircase!
        lift_x0, lift_x1 = 0.0, 6.2
        stair_x0, stair_x1 = 6.6, 15.0

        # Lift Pit & Shear Shaft Walls
        msp.add_lwpolyline([(lift_x0 - 0.6, y_pit - 0.8), (lift_x1 + 0.6, y_pit - 0.8), (lift_x1 + 0.6, y_mum), (lift_x1, y_mum), (lift_x1, y_pit), (lift_x0, y_pit), (lift_x0, y_mum), (lift_x0 - 0.6, y_mum), (lift_x0 - 0.6, y_pit - 0.8)], dxfattribs={"layer": "A-SECT-FNDN"})
        msp.add_mtext("LIFT PIT\\P(-4'-2\")", dxfattribs={"layer": "A-TEXT-ROOM", "char_height": 0.30, "attachment_point": 5, "insert": (3.1, -2.1)})

        # Lift Car parked at 1st Floor inside Shaft
        msp.add_lwpolyline([(0.7, y_f1 + 0.65), (5.5, y_f1 + 0.65), (5.5, y_f1 + 8.0), (0.7, y_f1 + 8.0), (0.7, y_f1 + 0.65)], dxfattribs={"layer": "A-SECT-SOLAR"})
        msp.add_line((3.1, y_f1 + 8.0), (3.1, y_mum - 0.6), dxfattribs={"layer": "A-SECT-SOLAR"})  # Hoist cable
        msp.add_mtext("6-PAX\\PLIFT CAR", dxfattribs={"layer": "A-TEXT-ROOM", "char_height": 0.32, "attachment_point": 5, "insert": (3.1, y_f1 + 4.3)})

        # Staircase Flights across all floors (Plinth -> 1st -> 2nd -> 3rd -> Terrace)
        for yb, yt in [(y_pl, y_f1), (y_f1, y_f2), (y_f2, y_f3), (y_f3, y_ter)]:
            draw_stair_flight(stair_x0, stair_x1, yb, yt)

        # 4. Outer Cut Walls (Left Core Wall + Right North Wall) & Parapet
        msp.add_lwpolyline([(sw - 0.75, y_pl), (sw, y_pl), (sw, y_par), (sw - 0.75, y_par), (sw - 0.75, y_pl)], dxfattribs={"layer": "A-SECT-CUT"})
        msp.add_lwpolyline([(0.0, y_ter), (0.75, y_ter), (0.75, y_par), (0.0, y_par), (0.0, y_ter)], dxfattribs={"layer": "A-SECT-CUT"})

        # 5. Cut RCC Slabs + Drop Beams + South Cantilever Balcony Cut (Left Projection)
        balc_left = -balcony_proj if corner_plot else 0.0
        floor_slabs = [
            (y_f1, y_f2, "1ST FLR: PLAY SCHOOL (CLASSROOMS & PLAY ZONE)", [30.5, 45.5]),
            (y_f2, y_f3, "2ND FLR: RESIDENTIAL 1BHK UNITS (UNIT 1 & UNIT 2)", [35.0, 48.0]),
            (y_f3, y_ter, "3RD FLR: RESIDENTIAL 1BHK UNITS (UNIT 1 & UNIT 2)", [35.0, 48.0]),
        ]
        for y_base, y_top, flr_title, part_xs in floor_slabs:
            # Cut RCC Slab (stops at lift shaft, continues across staircase/rooms)
            msp.add_lwpolyline([(balc_left, y_base), (lift_x0, y_base), (lift_x0, y_base + slab_t), (balc_left, y_base + slab_t), (balc_left, y_base)], dxfattribs={"layer": "A-SECT-CUT"})
            msp.add_lwpolyline([(stair_x1, y_base), (sw, y_base), (sw, y_base + slab_t), (stair_x1, y_base + slab_t), (stair_x1, y_base)], dxfattribs={"layer": "A-SECT-CUT"})
            # South Balcony Glass Railing Cut on Left
            if corner_plot:
                msp.add_lwpolyline([(balc_left, y_base + slab_t), (balc_left + 0.35, y_base + slab_t), (balc_left + 0.35, y_base + slab_t + 3.5), (balc_left, y_base + slab_t + 3.5), (balc_left, y_base + slab_t)], dxfattribs={"layer": "A-SECT-ELEM"})
            # RCC Drop Beams under Grid Columns
            for cx in col_xs[2:]:
                msp.add_lwpolyline([(cx - 0.40, y_base - beam_d), (cx + 0.40, y_base - beam_d), (cx + 0.40, y_base), (cx - 0.40, y_base), (cx - 0.40, y_base - beam_d)], dxfattribs={"layer": "A-SECT-CUT"})
            # Cut Internal 4.5" Partition Walls + Door Openings
            for px in part_xs:
                msp.add_lwpolyline([(px, y_base + slab_t), (px + 0.38, y_base + slab_t), (px + 0.38, y_top), (px, y_top), (px, y_base + slab_t)], dxfattribs={"layer": "A-SECT-INT"})
                # Door elevation in cut room
                msp.add_lwpolyline([(px + 2.0, y_base + slab_t), (px + 5.0, y_base + slab_t), (px + 5.0, y_base + slab_t + 7.0), (px + 2.0, y_base + slab_t + 7.0), (px + 2.0, y_base + slab_t)], dxfattribs={"layer": "A-SECT-INT"})
            # Floor Interior Label
            msp.add_mtext(flr_title, dxfattribs={"layer": "A-TEXT-ROOM", "char_height": 0.48, "attachment_point": 5, "insert": (sw * 0.56, (y_base + y_top) / 2.0 + 0.5)})

        # Ground Floor Stilt Parking Label + Security Cut
        sec_x0 = sw - 11.5
        msp.add_lwpolyline([(sec_x0, y_pl), (sec_x0 + 0.38, y_pl), (sec_x0 + 0.38, y_f1), (sec_x0, y_f1), (sec_x0, y_pl)], dxfattribs={"layer": "A-SECT-INT"})
        msp.add_mtext("GROUND FLR: STILT PARKING (10'-0\" CLEAR)", dxfattribs={"layer": "A-TEXT-ROOM", "char_height": 0.50, "attachment_point": 5, "insert": (sw * 0.50, (y_pl + y_f1) / 2.0)})
        msp.add_mtext("SECURITY &\\PWASHROOM", dxfattribs={"layer": "A-TEXT-ROOM", "char_height": 0.38, "attachment_point": 5, "insert": ((sec_x0 + sw) / 2.0, (y_pl + y_f1) / 2.0)})

        # 6. Terrace Slab + Mumty + Lift Machine Room + OHT + Pergola + Solar
        msp.add_lwpolyline([(balc_left, y_ter), (sw, y_ter), (sw, y_ter + slab_t), (balc_left, y_ter + slab_t), (balc_left, y_ter)], dxfattribs={"layer": "A-SECT-CUT"})
        msp.add_lwpolyline([(0.0, y_ter + slab_t), (15.0, y_ter + slab_t), (15.0, y_mum), (0.0, y_mum), (0.0, y_ter + slab_t)], dxfattribs={"layer": "A-SECT-CUT"})
        msp.add_lwpolyline([(0.6, y_mum), (7.0, y_mum), (7.0, y_oht), (0.6, y_oht), (0.6, y_mum)], dxfattribs={"layer": "A-SECT-FNDN"})
        msp.add_mtext("OHT (10,000 L)", dxfattribs={"layer": "A-TEXT-ROOM", "char_height": 0.40, "attachment_point": 5, "insert": (3.8, (y_mum + y_oht) / 2.0)})
        msp.add_mtext("STAIR MUMTY &\\PLIFT MACHINE RM", dxfattribs={"layer": "A-TEXT-ROOM", "char_height": 0.38, "attachment_point": 5, "insert": (8.0, (y_par + y_mum) / 2.0)})

        # Pergola Crown & Solar Panels in Section
        prg_x0, prg_x1 = 16.5, 36.0
        msp.add_lwpolyline([(prg_x0, y_ter + slab_t), (prg_x0 + 0.6, y_ter + slab_t), (prg_x0 + 0.6, y_prg), (prg_x0, y_prg), (prg_x0, y_ter + slab_t)], dxfattribs={"layer": "A-SECT-ELEM"})
        msp.add_lwpolyline([(prg_x1 - 0.6, y_ter + slab_t), (prg_x1, y_ter + slab_t), (prg_x1, y_prg), (prg_x1 - 0.6, y_prg), (prg_x1 - 0.6, y_ter + slab_t)], dxfattribs={"layer": "A-SECT-ELEM"})
        msp.add_lwpolyline([(prg_x0 - 0.6, y_prg - 0.7), (prg_x1 + 0.6, y_prg - 0.7), (prg_x1 + 0.6, y_prg), (prg_x0 - 0.6, y_prg), (prg_x0 - 0.6, y_prg - 0.7)], dxfattribs={"layer": "A-SECT-ELEM"})
        msp.add_mtext("ROOFTOP PERGOLA", dxfattribs={"layer": "A-TEXT-ROOM", "char_height": 0.42, "attachment_point": 5, "insert": ((prg_x0 + prg_x1) / 2.0, y_prg + 1.1)})

        for sx in [sw - 19.0, sw - 13.0, sw - 7.0]:
            msp.add_line((sx, y_ter + slab_t + 0.6), (sx + 4.8, y_ter + slab_t + 3.2), dxfattribs={"layer": "A-SECT-SOLAR"})
            msp.add_line((sx + 4.4, y_ter + slab_t), (sx + 4.4, y_ter + slab_t + 3.0), dxfattribs={"layer": "A-DIM"})
        msp.add_mtext("SOLAR PV (SOUTH TILT)", dxfattribs={"layer": "A-TEXT-ROOM", "char_height": 0.38, "attachment_point": 5, "insert": (sw - 11.0, y_ter + 5.2)})

        # 7. Level Datum Markers (Right) + Auto-Dimensions (Left & Bottom)
        for yl, lbl in [
            (y_fnd, "FOOTING"),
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
            draw_level_marker(msp, sw + 0.6, sw + 4.5, yl, lbl)

        lvl_chain = [y_fnd, y_gl, y_pl, y_f1, y_f2, y_f3, y_ter, y_par]
        for i in range(len(lvl_chain) - 1):
            draw_arch_dim(msp, (balc_left, lvl_chain[i]), (balc_left, lvl_chain[i + 1]), dim_pos=balc_left - 1.8, vertical=True, text_h=0.38)
        draw_arch_dim(msp, (balc_left, y_fnd), (balc_left, y_oht), dim_pos=balc_left - 4.0, vertical=True, text_h=0.46)

        for i in range(len(col_xs) - 1):
            draw_arch_dim(msp, (col_xs[i], y_fnd - 0.5), (col_xs[i + 1], y_fnd - 0.5), dim_pos=y_fnd - 2.0, vertical=False, text_h=0.38)
        draw_arch_dim(msp, (0, y_fnd - 0.5), (sw, y_fnd - 0.5), dim_pos=y_fnd - 3.9, vertical=False, text_h=0.46)

        msp.add_text(
            f"2D BUILDING SECTION A-A (THROUGH LIFT, STAIRCASE & RCC FOOTINGS) | TOTAL DEPTH TO OHT: {fmt_ft_in(y_oht - y_fnd)}",
            dxfattribs={"layer": "A-DIM", "height": 0.58, "insert": (0, y_fnd - 6.0)},
        )
        doc.saveas(output_path)
        return output_path, sw + 13.0, builtup_w, builtup_l

    # =====================================================================
    # MODE B: RESIDENTIAL BUNGALOW SECTION A-A (G+0)
    # =====================================================================
    else:
        sw = builtup_w
        y_fnd, y_gl, y_pl, y_sl, y_par, y_mum = -4.5, 0.0, 2.0, 12.5, 15.8, 23.0
        msp.add_line((-4.0, y_gl), (sw + 7.0, y_gl), dxfattribs={"layer": "A-SECT-GRND"})
        msp.add_lwpolyline([(0, y_gl), (sw, y_gl), (sw, y_pl), (0, y_pl), (0, y_gl)], dxfattribs={"layer": "A-SECT-CUT"})

        for cx in [0.4, sw * 0.5, sw - 0.4]:
            draw_footing(cx, y_pl, depth=4.5, fw=4.0, fh=1.2)
        msp.add_lwpolyline([(0, y_pl), (0.75, y_pl), (0.75, y_par), (0, y_par), (0, y_pl)], dxfattribs={"layer": "A-SECT-CUT"})
        msp.add_lwpolyline([(sw - 0.75, y_pl), (sw, y_pl), (sw, y_par), (sw - 0.75, y_par), (sw - 0.75, y_pl)], dxfattribs={"layer": "A-SECT-CUT"})
        msp.add_lwpolyline([(-1.0, y_sl), (sw + 1.0, y_sl), (sw + 1.0, y_sl + 0.6), (-1.0, y_sl + 0.6), (-1.0, y_sl)], dxfattribs={"layer": "A-SECT-CUT"})
        msp.add_lwpolyline([(sw * 0.5, y_pl), (sw * 0.5 + 0.38, y_pl), (sw * 0.5 + 0.38, y_sl), (sw * 0.5, y_sl), (sw * 0.5, y_pl)], dxfattribs={"layer": "A-SECT-INT"})
        msp.add_lwpolyline([(0.5, y_par), (sw * 0.38, y_par), (sw * 0.38, y_mum), (0.5, y_mum), (0.5, y_par)], dxfattribs={"layer": "A-SECT-CUT"})

        msp.add_mtext("MASTER BED / BED 2", dxfattribs={"layer": "A-TEXT-ROOM", "char_height": 0.42, "attachment_point": 5, "insert": (sw * 0.25, 7.2)})
        msp.add_mtext("LIVING & KITCHEN", dxfattribs={"layer": "A-TEXT-ROOM", "char_height": 0.42, "attachment_point": 5, "insert": (sw * 0.75, 7.2)})

        for yl, lbl in [(y_fnd, "FOOTING"), (y_gl, "GL"), (y_pl, "PLINTH"), (y_sl, "SLAB"), (y_par, "PARAPET"), (y_mum, "MUMTY")]:
            draw_level_marker(msp, sw + 0.8, sw + 3.8, yl, lbl)

        for a, b in [(y_fnd, y_gl), (y_gl, y_pl), (y_pl, y_sl), (y_sl, y_par)]:
            draw_arch_dim(msp, (0, a), (0, b), dim_pos=-1.6, vertical=True, text_h=0.38)
        draw_arch_dim(msp, (0, y_fnd), (0, y_mum), dim_pos=-3.6, vertical=True, text_h=0.45)
        draw_arch_dim(msp, (0, y_fnd - 0.5), (sw, y_fnd - 0.5), dim_pos=y_fnd - 2.2, vertical=False, text_h=0.45)

        msp.add_text(
            f"2D RESIDENTIAL SECTION A-A ({facing.upper()}) | FOOTING TO MUMTY: {fmt_ft_in(y_mum - y_fnd)}",
            dxfattribs={"layer": "A-DIM", "height": 0.50, "insert": (0, y_fnd - 4.4)},
        )
        doc.saveas(output_path)
        return output_path, sw + 10.0, builtup_w, builtup_l