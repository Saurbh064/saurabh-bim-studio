import math
import plotly.graph_objects as go


class MeshBatch:
    """Combines multiple 3D prisms of the same material into a single high-speed Plotly Mesh3d."""
    def __init__(self, name, color, opacity=1.0):
        self.name = name
        self.color = color
        self.opacity = opacity
        self.x, self.y, self.z = [], [], []
        self.i, self.j, self.k = [], [], []

    def add_oriented_box(self, x1, y1, x2, y2, thickness, z0, z1):
        dx, dy = x2 - x1, y2 - y1
        L = math.hypot(dx, dy)
        if L < 0.02 or z1 <= z0:
            return
        nx, ny = (-dy / L) * (thickness / 2.0), (dx / L) * (thickness / 2.0)
        pts = [
            (x1 - nx, y1 - ny, z0), (x2 - nx, y2 - ny, z0),
            (x2 + nx, y2 + ny, z0), (x1 + nx, y1 + ny, z0),
            (x1 - nx, y1 - ny, z1), (x2 - nx, y2 - ny, z1),
            (x2 + nx, y2 + ny, z1), (x1 + nx, y1 + ny, z1),
        ]
        self._append_hexahedron(pts)

    def add_axis_box(self, x0, y0, x1, y1, z0, z1):
        if x1 <= x0 or y1 <= y0 or z1 <= z0:
            return
        pts = [
            (x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
            (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1),
        ]
        self._append_hexahedron(pts)

    def add_tilted_panel(self, x0, y0, x1, y1, z_base, tilt_deg=20.0):
        dy = y1 - y0
        dz = dy * math.tan(math.radians(tilt_deg))
        t = 0.2
        pts = [
            (x0, y0, z_base), (x1, y0, z_base), (x1, y1, z_base + dz), (x0, y1, z_base + dz),
            (x0, y0, z_base + t), (x1, y0, z_base + t), (x1, y1, z_base + dz + t), (x0, y1, z_base + dz + t),
        ]
        self._append_hexahedron(pts)

    def add_gable_roof_deck(self, rx0, rx1, ry0, ry1, z_eave_out, z_ridge, tv):
        """Builds Left & Right pitched roof slopes as clean watertight hexahedrons."""
        cx = (rx0 + rx1) / 2.0
        # Left slope (rx0 -> cx)
        pts_l = [
            (rx0, ry0, z_eave_out), (cx, ry0, z_ridge), (cx, ry1, z_ridge), (rx0, ry1, z_eave_out),
            (rx0, ry0, z_eave_out + tv), (cx, ry0, z_ridge + tv), (cx, ry1, z_ridge + tv), (rx0, ry1, z_eave_out + tv),
        ]
        # Right slope (cx -> rx1)
        pts_r = [
            (cx, ry0, z_ridge), (rx1, ry0, z_eave_out), (rx1, ry1, z_eave_out), (cx, ry1, z_ridge),
            (cx, ry0, z_ridge + tv), (rx1, ry0, z_eave_out + tv), (rx1, ry1, z_eave_out + tv), (cx, ry1, z_ridge + tv),
        ]
        self._append_hexahedron(pts_l)
        self._append_hexahedron(pts_r)

    def add_gable_triangle_prism(self, wx0, wx1, y_a, y_b, z_base, z_ridge):
        """Builds triangular gable end wall prism between y_a and y_b."""
        cx = (wx0 + wx1) / 2.0
        base = len(self.x)
        pts = [
            (wx0, y_a, z_base), (wx1, y_a, z_base), (cx, y_a, z_ridge),
            (wx0, y_b, z_base), (wx1, y_b, z_base), (cx, y_b, z_ridge),
        ]
        for px, py, pz in pts:
            self.x.append(px)
            self.y.append(py)
            self.z.append(pz)
        tris = [
            (0, 1, 2), (3, 5, 4),          # front & back triangles
            (0, 3, 4), (0, 4, 1),          # bottom
            (1, 4, 5), (1, 5, 2),          # right slope
            (2, 5, 3), (2, 3, 0),          # left slope
        ]
        for a, b, c in tris:
            self.i.append(base + a)
            self.j.append(base + b)
            self.k.append(base + c)

    def _append_hexahedron(self, pts):
        base = len(self.x)
        for px, py, pz in pts:
            self.x.append(px)
            self.y.append(py)
            self.z.append(pz)
        tris = [
            (0, 1, 2), (0, 2, 3),
            (4, 6, 5), (4, 7, 6),
            (0, 4, 5), (0, 5, 1),
            (1, 5, 6), (1, 6, 2),
            (2, 6, 7), (2, 7, 3),
            (3, 7, 4), (3, 4, 0),
        ]
        for a, b, c in tris:
            self.i.append(base + a)
            self.j.append(base + b)
            self.k.append(base + c)

    def to_trace(self):
        if not self.x:
            return None
        return go.Mesh3d(
            x=self.x, y=self.y, z=self.z,
            i=self.i, j=self.j, k=self.k,
            name=self.name,
            color=self.color,
            opacity=self.opacity,
            flatshading=True,
            lighting=dict(ambient=0.55, diffuse=0.8, specular=0.25, roughness=0.5),
            showlegend=True,
        )


def build_plotly_3d_figure(spec: dict, view_mode="Full Architectural 3D"):
    """
    Renders an interactive 360-degree Global 3D BIM model inside Streamlit using Plotly.
    Automatically switches regional wall colors & renders Pitched Gable Roofs + Chimneys!
    """
    elev_map = {lv["name"]: lv["elevation_ft"] for lv in spec.get("levels", [])}
    reg = spec.get("region", {})
    ext_hex = reg.get("wall_hex", "#E5E7EB")
    roof_hex = reg.get("roof_hex", "#374151")
    ext_label = reg.get("ext_wall_mat", "Exterior Walls")
    roof_label = reg.get("roof_mat", "Pitched Gable Roof")

    b_cols = MeshBatch("Structural Columns", "#5B6E82", 1.0)
    b_slabs = MeshBatch("Floor & Balcony Slabs", "#9EA7B3", 1.0)
    b_ext = MeshBatch(ext_label, ext_hex, 0.96)
    b_int = MeshBatch("Internal Partitions", "#CBD5E1", 0.85)
    b_roof = MeshBatch(roof_label, roof_hex, 1.0)
    b_chim = MeshBatch("Masonry Chimney", "#7C4A3B", 1.0)
    b_glass = MeshBatch("Glass Railings & Glazing", "#38BDF8", 0.45)
    b_doors = MeshBatch("Doors & Frames", "#D97706", 0.95)
    b_wood = MeshBatch("Wood Cladding & Pergola", "#B45309", 1.0)
    b_stair = MeshBatch("Staircase Flights", "#A855F7", 1.0)
    b_solar = MeshBatch("Solar PV Array", "#1D4ED8", 1.0)

    # 1. Columns
    for c in spec.get("columns", []):
        z0 = elev_map.get(c["base_level"], 0.0)
        z1 = elev_map.get(c["top_level"], 42.5)
        hw, hd = c["width_ft"] / 2.0, c["depth_ft"] / 2.0
        b_cols.add_axis_box(c["x"] - hw, c["y"] - hd, c["x"] + hw, c["y"] + hd, z0, z1)

    # 2. Slabs
    for s in spec.get("slabs", []):
        if view_mode == "Interior Cutaway" and s["slab_type"] in ["TERRACE_SLAB", "MUMTY_SLAB", "ROOF_SLAB", "ATTIC_FLOOR_SLAB", "CEILING_SLAB"]:
            continue
        pts = s["boundary"]
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        z1 = elev_map.get(s["level"], 0.0)
        t = s.get("thickness_ft", 0.65)
        b_slabs.add_axis_box(min(xs), min(ys), max(xs), max(ys), z1 - t, z1)

    # 3. Walls with Cut Window/Door Openings
    if view_mode != "Structural Frame Only":
        for w in spec.get("walls", []):
            wtype = w.get("wall_type", "EXT_9IN")
            x1, y1 = w["start"]
            x2, y2 = w["end"]
            dx, dy = x2 - x1, y2 - y1
            L = math.hypot(dx, dy)
            if L < 0.1:
                continue
            if view_mode == "Interior Cutaway" and "EXT" in wtype and abs(x1 - x2) < 0.2 and x1 > spec["project"]["plot_w"] * 0.6:
                continue

            ux, uy = dx / L, dy / L
            z0 = elev_map.get(w["base_level"], 0.0)
            h = w.get("height_ft", 10.0)
            t = w.get("thickness_ft", 0.75)
            batch = b_int if "INT" in wtype else (b_cols if "SHEAR" in wtype else b_ext)

            ops = sorted(w.get("openings", []), key=lambda o: o["offset_ft"])
            cur = 0.0
            for op in ops:
                o0 = op["offset_ft"]
                o1 = o0 + op["width_ft"]
                if o1 > L - 0.1 or op["sill_ft"] + op["height_ft"] > h + 0.1:
                    continue
                if o0 > cur + 0.05:
                    batch.add_oriented_box(x1 + ux * cur, y1 + uy * cur, x1 + ux * o0, y1 + uy * o0, t, z0, z0 + h)
                if op["sill_ft"] > 0.05:
                    batch.add_oriented_box(x1 + ux * o0, y1 + uy * o0, x1 + ux * o1, y1 + uy * o1, t, z0, z0 + op["sill_ft"])
                top_op = op["sill_ft"] + op["height_ft"]
                if top_op < h - 0.05:
                    batch.add_oriented_box(x1 + ux * o0, y1 + uy * o0, x1 + ux * o1, y1 + uy * o1, t, z0 + top_op, z0 + h)
                fill_batch = b_glass if op["type"] in ["WINDOW", "SLIDING_DOOR"] else b_doors
                fill_batch.add_oriented_box(x1 + ux * o0, y1 + uy * o0, x1 + ux * o1, y1 + uy * o1, 0.18, z0 + op["sill_ft"], z0 + top_op)
                cur = max(cur, o1)

            if L > cur + 0.05:
                batch.add_oriented_box(x1 + ux * cur, y1 + uy * cur, x2, y2, t, z0, z0 + h)

    # 4. Pitched Gable Roof + Gable End Walls + Chimney (USA / UK / Austria)
    pr = spec.get("pitched_roof")
    if pr and view_mode == "Full Architectural 3D":
        z_plate = pr["z_plate"]
        z_ridge = z_plate + pr["ridge_h"]
        z_eave_out = z_plate - pr["eave_drop"]
        tv = pr.get("roof_thick_ft", 0.75) / max(0.35, math.cos(math.radians(pr["pitch_deg"])))
        b_roof.add_gable_roof_deck(pr["roof_x0"], pr["roof_x1"], pr["roof_y0"], pr["roof_y1"], z_eave_out, z_ridge, tv)
        wt = pr["wall_thick_ft"]
        b_ext.add_gable_triangle_prism(pr["wall_x0"], pr["wall_x1"], pr["wall_y0"], pr["wall_y0"] + wt, z_plate, z_ridge)
        b_ext.add_gable_triangle_prism(pr["wall_x0"], pr["wall_x1"], pr["wall_y1"] - wt, pr["wall_y1"], z_plate, z_ridge)
        ch = pr.get("chimney")
        if ch:
            b_chim.add_axis_box(ch["x0"], ch["y0"], ch["x1"], ch["y1"], ch["z0"], ch["z1"])

    # 5. Glass Railings
    if view_mode == "Full Architectural 3D":
        for r in spec.get("railings", []):
            z0 = elev_map.get(r["level"], 12.0)
            b_glass.add_oriented_box(r["start"][0], r["start"][1], r["end"][0], r["end"][1], 0.15, z0, z0 + r["height_ft"])

    # 6. Staircase Flights
    for st in spec.get("stairs", []):
        z0 = elev_map.get(st["base_level"], 2.0)
        h = st["height_ft"]
        steps = 8
        tread = (st["x1"] - st["x_land"]) / steps
        riser = (h / 2.0) / steps
        for i in range(steps):
            sx1 = st["x1"] - i * tread
            b_stair.add_axis_box(sx1 - tread, st["y0"], sx1, st["y_mid"], z0 + i * riser, z0 + (i + 1) * riser)
        b_stair.add_axis_box(st["x0"], st["y0"], st["x_land"], st["y1"], z0 + h / 2.0 - 0.6, z0 + h / 2.0)
        for i in range(steps):
            sx0 = st["x_land"] + i * tread
            b_stair.add_axis_box(sx0, st["y_mid"], sx0 + tread, st["y1"], z0 + h / 2.0 + i * riser, z0 + h / 2.0 + (i + 1) * riser)

    # 7. Wood Cladding, Pergola, OHT & Solar Panels
    if view_mode == "Full Architectural 3D":
        for wd in spec.get("facade_wood", []):
            b_wood.add_axis_box(wd["x"] - 0.25, wd["y0"], wd["x"] + 0.25, wd["y1"], wd["z0"], wd["z1"])

        for pg in spec.get("pergola", []):
            for px in [pg["x0"], pg["x1"] - 0.6]:
                for py in [pg["y0"], pg["y1"] - 0.6]:
                    b_wood.add_axis_box(px, py, px + 0.6, py + 0.6, pg["z_base"], pg["z_top"])
            for i in range(7):
                ry = pg["y0"] + i * ((pg["y1"] - pg["y0"] - 0.4) / 6.0)
                b_wood.add_axis_box(pg["x0"] - 0.4, ry, pg["x1"] + 0.4, ry + 0.4, pg["z_top"] - 0.6, pg["z_top"])

        for oht in spec.get("oht", []):
            b_cols.add_axis_box(oht["x0"], oht["y0"], oht["x1"], oht["y1"], oht["z0"], oht["z1"])

        for sp in spec.get("solar_panels", []):
            b_solar.add_tilted_panel(sp["x0"], sp["y0"], sp["x1"], sp["y1"], sp["z_base"] + 0.8)

    traces = []
    for batch in [b_cols, b_slabs, b_ext, b_int, b_roof, b_chim, b_glass, b_doors, b_wood, b_stair, b_solar]:
        tr = batch.to_trace()
        if tr is not None:
            traces.append(tr)

    fig = go.Figure(data=traces)
    fig.update_layout(
        scene=dict(
            aspectmode="data",
            xaxis=dict(title="East-West (ft)", backgroundcolor="#0F172A", gridcolor="#334155"),
            yaxis=dict(title="North-South (ft)", backgroundcolor="#0F172A", gridcolor="#334155"),
            zaxis=dict(title="Elevation (ft)", backgroundcolor="#0F172A", gridcolor="#334155"),
            camera=dict(eye=dict(x=1.55, y=-1.35, z=0.85)),
        ),
        paper_bgcolor="#0F172A",
        font=dict(color="#F8FAFC"),
        margin=dict(l=0, r=0, t=10, b=0),
        height=620,
        legend=dict(orientation="h", yanchor="bottom", y=0.01, xanchor="left", x=0.01, bgcolor="rgba(15,23,42,0.75)"),
    )
    return fig