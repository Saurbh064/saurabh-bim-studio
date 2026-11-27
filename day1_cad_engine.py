import ezdxf
from ezdxf.enums import TextEntityAlignment
import os

def generate_vastu_2bhk_dxf(plot_w=30.0, plot_l=40.0, facing="East", output_path="outputs/vastu_2bhk_plan.dxf"):
    """
    Generates a clean, layered 2BHK Vastu-compliant AutoCAD DXF floor plan (in Feet).
    """
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    
    # Create a new DXF document (AutoCAD 2018 format)
    doc = ezdxf.new("R2018")
    doc.header["$INSUNITS"] = 2  # 2 = Feet
    msp = doc.modelspace()

    # 1. Setup Standard Architectural Layers
    layers = [
        ("A-PLOT-BDRY", 7, 35),   # White/Black, thick line
        ("A-WALL-EXT", 1, 30),    # Red (9-inch outer wall)
        ("A-WALL-INT", 4, 18),    # Cyan (4.5-inch inner wall)
        ("A-DOOR", 2, 15),        # Yellow (Doors)
        ("A-WIND", 3, 15),        # Green (Windows)
        ("A-TEXT-ROOM", 7, 15),   # White/Black (Room labels)
        ("A-DIM", 8, 9),         # Grey (Dimensions)
    ]
    for name, color, lineweight in layers:
        if name not in doc.layers:
            doc.layers.add(name, color=color, lineweight=lineweight)

    # 2. Draw Plot Boundary
    plot_pts = [(0, 0), (plot_w, 0), (plot_w, plot_l), (0, plot_l), (0, 0)]
    msp.add_lwpolyline(plot_pts, dxfattribs={"layer": "A-PLOT-BDRY"})

    # 3. Calculate Buildable Area (Setbacks: Front(East)=5ft, Rear(West)=3ft, Sides(N/S)=2.5ft)
    sb_west = 3.0
    sb_east = 5.0
    sb_south = 2.5
    sb_north = 2.5

    bx0, by0 = sb_west, sb_south
    bx1, by1 = plot_w - sb_east, plot_l - sb_north
    bw = bx1 - bx0  # Buildable Width (e.g., 22 ft)
    bl = by1 - by0  # Buildable Length (e.g., 35 ft)

    # Helper function to draw a room box + label
    def draw_room(x0, y0, x1, y1, name, is_outer=False):
        layer = "A-WALL-EXT" if is_outer else "A-WALL-INT"
        pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]
        msp.add_lwpolyline(pts, dxfattribs={"layer": layer})
        
        w_ft = x1 - x0
        l_ft = y1 - y0
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        
        label = f"{name}\\P{w_ft:.1f}' x {l_ft:.1f}'"
        msp.add_mtext(
            label,
            dxfattribs={
                "layer": "A-TEXT-ROOM",
                "char_height": 0.65,
                "attachment_point": 5,  # Middle Center
                "insert": (cx, cy),
            },
        )

    # Helper function to draw a simple Door Symbol (3ft width)
    def draw_door(x, y, width=3.0, horizontal=True):
        if horizontal:
            msp.add_line((x, y), (x, y + width), dxfattribs={"layer": "A-DOOR"})
            msp.add_arc(center=(x, y), radius=width, start_angle=0, end_angle=90, dxfattribs={"layer": "A-DOOR"})
        else:
            msp.add_line((x, y), (x + width, y), dxfattribs={"layer": "A-DOOR"})
            msp.add_arc(center=(x, y), radius=width, start_angle=0, end_angle=90, dxfattribs={"layer": "A-DOOR"})

    # Helper function to draw a Window Symbol (4ft width)
    def draw_window(x, y, width=4.0, horizontal=True):
        if horizontal:
            msp.add_line((x, y - 0.3), (x + width, y - 0.3), dxfattribs={"layer": "A-WIND"})
            msp.add_line((x, y + 0.3), (x + width, y + 0.3), dxfattribs={"layer": "A-WIND"})
        else:
            msp.add_line((x - 0.3, y), (x - 0.3, y + width), dxfattribs={"layer": "A-WIND"})
            msp.add_line((x + 0.3, y), (x + 0.3, y + width), dxfattribs={"layer": "A-WIND"})

    # 4. Outer Building Shell (9-inch wall outer line + inner offset)
    wall_t = 0.75  # 9 inches = 0.75 ft
    outer_pts = [(bx0, by0), (bx1, by0), (bx1, by1), (bx0, by1), (bx0, by0)]
    inner_pts = [
        (bx0 + wall_t, by0 + wall_t),
        (bx1 - wall_t, by0 + wall_t),
        (bx1 - wall_t, by1 - wall_t),
        (bx0 + wall_t, by1 - wall_t),
        (bx0 + wall_t, by0 + wall_t),
    ]
    msp.add_lwpolyline(outer_pts, dxfattribs={"layer": "A-WALL-EXT"})
    msp.add_lwpolyline(inner_pts, dxfattribs={"layer": "A-WALL-EXT"})

    # 5. Vastu Room Layout Logic (North = Top, East = Right, South = Bottom, West = Left)
    ix0, iy0 = bx0 + wall_t, by0 + wall_t
    ix1, iy1 = bx1 - wall_t, by1 - wall_t
    iw = ix1 - ix0
    il = iy1 - iy0

    # Grid splits (Proportional to any plot size!)
    split_x = ix0 + (iw * 0.52)        # Left wing (West) vs Right wing (East)
    split_y_south = iy0 + (il * 0.35)  # South row (Master Bed + Kitchen)
    split_y_mid = iy0 + (il * 0.62)    # Middle row (Toilet + Living)

    # South-West (SW): Master Bedroom (Vastu Ideal)
    draw_room(ix0, iy0, split_x, split_y_south, "MASTER BEDROOM (SW)")

    # South-East (SE): Kitchen (Agni Corner - Vastu Ideal)
    draw_room(split_x, iy0, ix1, split_y_south, "KITCHEN (SE)")

    # West-Middle: Common Toilet + Passage
    draw_room(ix0, split_y_south, ix0 + (iw * 0.32), split_y_mid, "TOILET")

    # North-West (NW): Bedroom 2
    draw_room(ix0, split_y_mid, split_x, iy1, "BEDROOM 2 (NW)")

    # North-East (NE) + East-Middle: Spacious Living Hall & Dining (Ishanya Entrance)
    draw_room(split_x, split_y_south, ix1, iy1, "LIVING & DINING HALL (NE)")

    # 6. Add Doors & Windows
    draw_door(ix1 - 4.0, iy1 - 0.2, width=3.5, horizontal=True)         # Main Entrance (North-East)
    draw_door(split_x - 3.2, split_y_south, width=3.0, horizontal=True) # Master Bed Door
    draw_door(split_x, iy0 + 2.0, width=3.0, horizontal=False)          # Kitchen Door
    draw_door(split_x - 3.2, split_y_mid, width=3.0, horizontal=True)   # Bed 2 Door

    draw_window(bx1, split_y_mid + 2.0, width=5.0, horizontal=False)    # Living East Window
    draw_window(bx0, iy0 + 3.0, width=4.0, horizontal=False)            # Master Bed West Window
    draw_window(split_x + 2.0, by0, width=3.5, horizontal=True)         # Kitchen South Window

    # 7. Add Plot Dimensions & North Arrow Text
    msp.add_text(
        f"PLOT: {plot_w:.0f}' x {plot_l:.0f}' ({facing.upper()} FACING - VASTU COMPLIANT)",
        dxfattribs={"layer": "A-DIM", "height": 0.9, "insert": (0, -2.5)},
    )
    msp.add_text(
        "N ^",
        dxfattribs={"layer": "A-DIM", "height": 1.2, "insert": (plot_w - 3.0, plot_l + 1.5)},
    )

    doc.saveas(output_path)
    print(f"✅ Success! AutoCAD DXF generated at: {output_path}")

if __name__ == "__main__":
    # Test with a standard 30x40 ft plot
    generate_vastu_2bhk_dxf(plot_w=30.0, plot_l=40.0, facing="East")