"""
Revit-Certified Global ISO 10303-21 IFC2X3 (CoordinationView 2.0) Exporter:
- Multi-Country Materials: India Brick/Plaster, USA Timber Siding & Asphalt Shingles,
  UK Red Brick Cavity & Slate Roof, Austria Passive White Stucco & Alpine Terracotta Tile
- 3D Pitched Gable IfcRoof + Triangular Gable End Walls + Chimney
- Native Named Rooms (IfcSpace), Structural Grids (IfcGrid), Flush Wall Joins & 2D Door Swings
"""
import math
import os
import uuid
from datetime import datetime

FT_TO_M = 0.3048
IFC_B64 = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz_$"


def make_guid():
    n = uuid.uuid4().int
    chars = []
    for _ in range(22):
        chars.append(IFC_B64[n & 63])
        n >>= 6
    return "".join(reversed(chars))


def fnum(val):
    v = 0.0 if abs(float(val)) < 1e-7 else float(val)
    s = f"{v:.4f}".rstrip("0")
    return s if not s.endswith(".") else s + "0"


class IFC2X3Writer:
    def __init__(self, project_name="Saurabh BIM Studio Project", ext_wall_mat="Brickwork Wall 230mm"):
        self.lines = []
        self.idx = 0
        self.ext_wall_mat = ext_wall_mat

        person = self.add("IFCPERSON($,'Kapurwar','Saurabh',$,$,$,$,$)")
        org = self.add("IFCORGANIZATION($,'Saurabh BIM Studio','Global AI BEP-to-BIM Engine',$,$)")
        p_org = self.add(f"IFCPERSONANDORGANIZATION({person},{org},$)")
        app = self.add(f"IFCAPPLICATION({org},'3.0','Global AI BEP-to-BIM Engine','SAURABH_BIM')")
        ts = int(datetime.now().timestamp())
        self.oh = self.add(f"IFCOWNERHISTORY({p_org},{app},$,.ADDED.,$,$,$,{ts})")

        u_len = self.add("IFCSIUNIT(*,.LENGTHUNIT.,$,.METRE.)")
        u_area = self.add("IFCSIUNIT(*,.AREAUNIT.,$,.SQUARE_METRE.)")
        u_vol = self.add("IFCSIUNIT(*,.VOLUMEUNIT.,$,.CUBIC_METRE.)")
        u_ang = self.add("IFCSIUNIT(*,.PLANEANGLEUNIT.,$,.RADIAN.)")
        units = self.add(f"IFCUNITASSIGNMENT(({u_len},{u_area},{u_vol},{u_ang}))")

        self.pt0 = self.add("IFCCARTESIANPOINT((0.0,0.0,0.0))")
        self.dir_z = self.add("IFCDIRECTION((0.0,0.0,1.0))")
        self.dir_x = self.add("IFCDIRECTION((1.0,0.0,0.0))")
        self.dir_x2d = self.add("IFCDIRECTION((1.0,0.0))")
        self.wcs = self.add(f"IFCAXIS2PLACEMENT3D({self.pt0},{self.dir_z},{self.dir_x})")
        self.ctx = self.add(f"IFCGEOMETRICREPRESENTATIONCONTEXT($,'Model',3,1.E-05,{self.wcs},$)")
        self.body_ctx = self.add(
            f"IFCGEOMETRICREPRESENTATIONSUBCONTEXT('Body','Model',*,*,*,*,{self.ctx},$,.MODEL_VIEW.,$)"
        )
        self.axis_ctx = self.add(
            f"IFCGEOMETRICREPRESENTATIONSUBCONTEXT('Axis','Model',*,*,*,*,{self.ctx},$,.GRAPH_VIEW.,$)"
        )
        self.plan_ctx = self.add(
            f"IFCGEOMETRICREPRESENTATIONSUBCONTEXT('FootPrint','Model',*,*,*,*,{self.ctx},$,.PLAN_VIEW.,$)"
        )

        self.project = self.add(
            f"IFCPROJECT('{make_guid()}',{self.oh},'{project_name}','Global AI BEP-to-BIM 3D Model',$,$,$,({self.ctx}),{units})"
        )
        self.site_pl = self.add(f"IFCLOCALPLACEMENT($,{self.wcs})")
        self.site = self.add(
            f"IFCSITE('{make_guid()}',{self.oh},'Project Site',$,$,{self.site_pl},$,$,.ELEMENT.,$,$,0.0,$,$)"
        )
        self.bldg_pl = self.add(f"IFCLOCALPLACEMENT({self.site_pl},{self.wcs})")
        self.bldg = self.add(
            f"IFCBUILDING('{make_guid()}',{self.oh},'{project_name}',$,$,{self.bldg_pl},$,$,.ELEMENT.,0.0,0.0,$)"
        )
        self.add(f"IFCRELAGGREGATES('{make_guid()}',{self.oh},'ProjectToSite',$,{self.project},({self.site}))")
        self.add(f"IFCRELAGGREGATES('{make_guid()}',{self.oh},'SiteToBuilding',$,{self.site},({self.bldg}))")

        # Global Architectural Materials + RGB + Glass Transparency
        material_palette = {
            "RCC Concrete M25":       (0.62, 0.65, 0.69, 0.00, ".MATT."),
            "Slab Concrete Grey":     (0.54, 0.58, 0.63, 0.00, ".MATT."),
            "Brickwork Wall 230mm":   (0.93, 0.92, 0.89, 0.00, ".MATT."),
            "Partition Wall 115mm":   (0.88, 0.88, 0.86, 0.00, ".MATT."),
            "Timber Stud Siding":     (0.94, 0.91, 0.85, 0.00, ".MATT."),
            "UK Red Brick Cavity":    (0.71, 0.39, 0.29, 0.00, ".MATT."),
            "Alpine White Stucco":    (0.97, 0.97, 0.96, 0.00, ".MATT."),
            "Asphalt Roof Shingles":  (0.24, 0.27, 0.31, 0.00, ".MATT."),
            "UK Slate Roof":          (0.31, 0.36, 0.42, 0.00, ".MATT."),
            "Alpine Terracotta Tile": (0.71, 0.25, 0.15, 0.00, ".MATT."),
            "Chimney Brick":          (0.45, 0.32, 0.27, 0.00, ".MATT."),
            "Tempered Glass":         (0.28, 0.72, 0.92, 0.68, ".GLASS."),
            "Teak Wood Cladding":     (0.64, 0.35, 0.16, 0.00, ".MATT."),
            "Aluminum Door Frame":    (0.46, 0.29, 0.17, 0.00, ".PLASTIC."),
            "Solar PV Silicon":       (0.10, 0.22, 0.56, 0.00, ".METAL."),
        }

        self.materials = {}
        self.mat_elements = {}
        self.mat_psa = {}
        for mname, (r, g, b, trans, refl) in material_palette.items():
            mid = self.add(f"IFCMATERIAL('{mname}')")
            self.materials[mname] = mid
            self.mat_elements[mname] = []

            rgb = self.add(f"IFCCOLOURRGB($,{fnum(r)},{fnum(g)},{fnum(b)})")
            ssr = self.add(f"IFCSURFACESTYLERENDERING({rgb},{fnum(trans)},$,$,$,$,$,$,{refl})")
            ss = self.add(f"IFCSURFACESTYLE('{mname}',.BOTH.,({ssr}))")
            psa = self.add(f"IFCPRESENTATIONSTYLEASSIGNMENT(({ss}))")
            self.mat_psa[mname] = psa

            si_mat = self.add(f"IFCSTYLEDITEM($,({psa}),$)")
            sr_mat = self.add(f"IFCSTYLEDREPRESENTATION({self.ctx},'Style','Material',({si_mat}))")
            self.add(f"IFCMATERIALDEFINITIONREPRESENTATION($,$,({sr_mat}),{mid})")

        self.style_swing_door = self.add(
            f"IFCDOORSTYLE('{make_guid()}',{self.oh},'Flush Single Swing Door',$,$,$,$,$,.SINGLE_SWING_LEFT.,.WOOD.,.F.,.F.)"
        )
        self.style_sliding_door = self.add(
            f"IFCDOORSTYLE('{make_guid()}',{self.oh},'Balcony Sliding Glass Door',$,$,$,$,$,.SLIDING_TO_RIGHT.,.ALUMINIUM.,.F.,.F.)"
        )
        self.style_window = self.add(
            f"IFCWINDOWSTYLE('{make_guid()}',{self.oh},'Glazed Window',$,$,$,$,$,.ALUMINIUM.,.DOUBLE_PANEL_VERTICAL.,.F.,.F.)"
        )
        self.style_members = {
            self.style_swing_door: [],
            self.style_sliding_door: [],
            self.style_window: [],
        }

        self.wall_layer_usages = {}
        self.wall_usage_elements = {}
        self.wall_id_by_idx = {}
        self.storeys = {}
        self.storey_elements = {}
        self.storey_spaces = {}

    def add(self, entity_str):
        self.idx += 1
        ref = f"#{self.idx}"
        self.lines.append(f"{ref}={entity_str};")
        return ref

    def bind_material(self, elem_id, mat_name):
        if mat_name in self.mat_elements:
            self.mat_elements[mat_name].append(elem_id)

    def bind_wall_layer_usage(self, wall_id, mat_name, thickness_m):
        key = (mat_name, round(thickness_m, 4))
        if key not in self.wall_layer_usages:
            mat_id = self.materials[mat_name]
            lyr = self.add(f"IFCMATERIALLAYER({mat_id},{fnum(thickness_m)},$)")
            lset = self.add(f"IFCMATERIALLAYERSET(({lyr}),'{mat_name}')")
            usage = self.add(f"IFCMATERIALLAYERSETUSAGE({lset},.AXIS2.,.POSITIVE.,{fnum(-thickness_m / 2.0)})")
            self.wall_layer_usages[key] = usage
            self.wall_usage_elements[key] = []
        self.wall_usage_elements[key].append(wall_id)

    def add_storey(self, name, elev_ft):
        elev_m = elev_ft * FT_TO_M
        pt = self.add(f"IFCCARTESIANPOINT((0.0,0.0,{fnum(elev_m)}))")
        ax = self.add(f"IFCAXIS2PLACEMENT3D({pt},{self.dir_z},{self.dir_x})")
        pl = self.add(f"IFCLOCALPLACEMENT({self.bldg_pl},{ax})")
        st_id = self.add(
            f"IFCBUILDINGSTOREY('{make_guid()}',{self.oh},'{name}',$,$,{pl},$,$,.ELEMENT.,{fnum(elev_m)})"
        )
        self.storeys[name] = (st_id, pl, elev_m)
        self.storey_elements[name] = []
        self.storey_spaces[name] = []
        return st_id

    def _make_rect_solid(self, x_dim, y_dim, depth, cx=0.0, cy=0.0, z_off=0.0):
        pt2 = self.add(f"IFCCARTESIANPOINT(({fnum(cx)},{fnum(cy)}))")
        ax2 = self.add(f"IFCAXIS2PLACEMENT2D({pt2},{self.dir_x2d})")
        prof = self.add(f"IFCRECTANGLEPROFILEDEF(.AREA.,$,{ax2},{fnum(x_dim)},{fnum(y_dim)})")
        pt3 = self.add(f"IFCCARTESIANPOINT((0.0,0.0,{fnum(z_off)}))")
        ax3 = self.add(f"IFCAXIS2PLACEMENT3D({pt3},{self.dir_z},{self.dir_x})")
        return self.add(f"IFCEXTRUDEDAREASOLID({prof},{ax3},{self.dir_z},{fnum(depth)})")

    def _make_poly_solid(self, pts_2d, depth, z_off=0.0):
        pt_refs = [self.add(f"IFCCARTESIANPOINT(({fnum(px)},{fnum(py)}))") for px, py in pts_2d]
        pt_refs.append(pt_refs[0])
        poly = self.add(f"IFCPOLYLINE(({','.join(pt_refs)}))")
        prof = self.add(f"IFCARBITRARYCLOSEDPROFILEDEF(.AREA.,$,{poly})")
        pt3 = self.add(f"IFCCARTESIANPOINT((0.0,0.0,{fnum(z_off)}))")
        ax3 = self.add(f"IFCAXIS2PLACEMENT3D({pt3},{self.dir_z},{self.dir_x})")
        return self.add(f"IFCEXTRUDEDAREASOLID({prof},{ax3},{self.dir_z},{fnum(depth)})")

    def _make_2d_polyline(self, pts_xy):
        refs = [self.add(f"IFCCARTESIANPOINT(({fnum(px)},{fnum(py)}))") for px, py in pts_xy]
        return self.add(f"IFCPOLYLINE(({','.join(refs)}))")

    def _make_opening_plan_rep(self, otype, ow_m, wall_t_m):
        curves = []
        if otype == "DOOR":
            leaf_t = 0.045
            curves.append(self._make_2d_polyline([
                (0.0, 0.0), (0.0, ow_m), (leaf_t, ow_m), (leaf_t, 0.0), (0.0, 0.0)
            ]))
            arc_pts = []
            segs = 16
            for k in range(segs + 1):
                ang = (math.pi / 2.0) * (k / float(segs))
                arc_pts.append((ow_m * math.cos(ang), ow_m * math.sin(ang)))
            curves.append(self._make_2d_polyline(arc_pts))
        elif otype == "SLIDING_DOOR":
            curves.append(self._make_2d_polyline([
                (0.0, -0.03), (ow_m * 0.55, -0.03), (ow_m * 0.55, 0.005), (0.0, 0.005), (0.0, -0.03)
            ]))
            curves.append(self._make_2d_polyline([
                (ow_m * 0.45, 0.005), (ow_m, 0.005), (ow_m, 0.04), (ow_m * 0.45, 0.04), (ow_m * 0.45, 0.005)
            ]))
        else:
            ht = wall_t_m * 0.35
            curves.append(self._make_2d_polyline([
                (0.0, -ht), (ow_m, -ht), (ow_m, ht), (0.0, ht), (0.0, -ht)
            ]))
            curves.append(self._make_2d_polyline([(0.0, 0.0), (ow_m, 0.0)]))

        cset = self.add(f"IFCGEOMETRICCURVESET(({','.join(curves)}))")
        return self.add(f"IFCSHAPEREPRESENTATION({self.plan_ctx},'FootPrint','GeometricCurveSet',({cset}))")

    def _wrap_solids(self, solids, extra_reps=None, mat_name=None):
        if mat_name and mat_name in self.mat_psa:
            psa = self.mat_psa[mat_name]
            for s_ref in solids:
                self.add(f"IFCSTYLEDITEM({s_ref},({psa}),$)")
        s_list = ",".join(solids)
        body_rep = self.add(f"IFCSHAPEREPRESENTATION({self.body_ctx},'Body','SweptSolid',({s_list}))")
        reps = (extra_reps or []) + [body_rep]
        return self.add(f"IFCPRODUCTDEFINITIONSHAPE($,$,({','.join(reps)}))")

    def _make_placement(self, rel_to, x, y, z, ux=1.0, uy=0.0, uz=0.0, zx=0.0, zy=0.0, zz=1.0):
        pt = self.add(f"IFCCARTESIANPOINT(({fnum(x)},{fnum(y)},{fnum(z)}))")
        dz = self.add(f"IFCDIRECTION(({fnum(zx)},{fnum(zy)},{fnum(zz)}))")
        dx = self.add(f"IFCDIRECTION(({fnum(ux)},{fnum(uy)},{fnum(uz)}))")
        ax = self.add(f"IFCAXIS2PLACEMENT3D({pt},{dz},{dx})")
        return self.add(f"IFCLOCALPLACEMENT({rel_to},{ax})")

    def add_grids(self, grids_data):
        u_list = grids_data.get("u_axes", [])
        v_list = grids_data.get("v_axes", [])
        if not u_list or not v_list or not self.storeys:
            return
        first_storey = next(iter(self.storeys.keys()))
        _, st_pl, _ = self.storeys[first_storey]
        grid_pl = self._make_placement(st_pl, 0.0, 0.0, 0.0)

        u_refs, v_refs, all_curves = [], [], []
        for g in u_list:
            poly = self._make_2d_polyline([
                (g["start"][0] * FT_TO_M, g["start"][1] * FT_TO_M),
                (g["end"][0] * FT_TO_M, g["end"][1] * FT_TO_M),
            ])
            all_curves.append(poly)
            u_refs.append(self.add(f"IFCGRIDAXIS('{g['tag']}',{poly},.T.)"))

        for g in v_list:
            poly = self._make_2d_polyline([
                (g["start"][0] * FT_TO_M, g["start"][1] * FT_TO_M),
                (g["end"][0] * FT_TO_M, g["end"][1] * FT_TO_M),
            ])
            all_curves.append(poly)
            v_refs.append(self.add(f"IFCGRIDAXIS('{g['tag']}',{poly},.T.)"))

        cset = self.add(f"IFCGEOMETRICCURVESET(({','.join(all_curves)}))")
        rep = self.add(f"IFCSHAPEREPRESENTATION({self.plan_ctx},'FootPrint','GeometricCurveSet',({cset}))")
        shape = self.add(f"IFCPRODUCTDEFINITIONSHAPE($,$,({rep}))")
        gid = self.add(
            f"IFCGRID('{make_guid()}',{self.oh},'Structural Grid',$,$,{grid_pl},{shape},({','.join(u_refs)}),({','.join(v_refs)}),$)"
        )
        self.storey_elements[first_storey].append(gid)

    def add_space(self, r_data):
        lvl = r_data["level"]
        if lvl not in self.storeys:
            return
        _, st_pl, _ = self.storeys[lvl]
        w_m = max(0.3, (r_data["x1"] - r_data["x0"]) * FT_TO_M)
        d_m = max(0.3, (r_data["y1"] - r_data["y0"]) * FT_TO_M)
        h_m = max(1.0, r_data.get("height_ft", 9.0) * FT_TO_M)
        cx_m = ((r_data["x0"] + r_data["x1"]) / 2.0) * FT_TO_M
        cy_m = ((r_data["y0"] + r_data["y1"]) / 2.0) * FT_TO_M

        pl = self._make_placement(st_pl, cx_m, cy_m, 0.0)
        solid = self._make_rect_solid(w_m, d_m, h_m)
        shape = self._wrap_solids([solid], mat_name=None)
        num = str(r_data["number"]).replace("'", "")
        name = str(r_data["name"]).replace("'", "")
        sp_id = self.add(
            f"IFCSPACE('{make_guid()}',{self.oh},'{num}',$,$,{pl},{shape},'{name}',.ELEMENT.,.INTERNAL.,0.0)"
        )
        self.storey_spaces[lvl].append(sp_id)

    def add_pitched_roof(self, roof_data):
        """
        Exports a true 3D Pitched Gable Roof (IfcRoof), South & North Triangular Gable End Walls,
        and Masonry Chimney for USA, UK & Austria models!
        """
        lvl = roof_data["level"]
        if lvl not in self.storeys:
            return
        _, st_pl, _ = self.storeys[lvl]

        cx_m = ((roof_data["roof_x0"] + roof_data["roof_x1"]) / 2.0) * FT_TO_M
        ry0_m = roof_data["roof_y0"] * FT_TO_M
        ry1_m = roof_data["roof_y1"] * FT_TO_M
        wy0_m = roof_data["wall_y0"] * FT_TO_M
        wy1_m = roof_data["wall_y1"] * FT_TO_M
        hw_m = ((roof_data["roof_x1"] - roof_data["roof_x0"]) / 2.0) * FT_TO_M
        whw_m = ((roof_data["wall_x1"] - roof_data["wall_x0"]) / 2.0) * FT_TO_M
        rh_m = roof_data["ridge_h"] * FT_TO_M
        eave_drop_m = roof_data["eave_drop"] * FT_TO_M
        wt_m = roof_data["wall_thick_ft"] * FT_TO_M
        pitch_rad = math.radians(roof_data["pitch_deg"])
        tv_m = (roof_data.get("roof_thick_ft", 0.75) * FT_TO_M) / max(0.35, math.cos(pitch_rad))

        roof_mat = roof_data.get("roof_mat", "Asphalt Roof Shingles")
        wall_mat = roof_data.get("wall_mat", self.ext_wall_mat)

        # Local frame: local_Z = (0,1,0) [along +Y], local_X = (-1,0,0) => local_Y = (0,0,1) [World +Z]
        # 1. Pitched Gable Roof Deck (Extruded Chevron Profile along Y)
        roof_pl = self._make_placement(st_pl, cx_m, ry0_m, 0.0, ux=-1.0, uy=0.0, uz=0.0, zx=0.0, zy=1.0, zz=0.0)
        chevron_pts = [
            (-hw_m, -eave_drop_m),
            (0.0, rh_m),
            (hw_m, -eave_drop_m),
            (hw_m, -eave_drop_m + tv_m),
            (0.0, rh_m + tv_m),
            (-hw_m, -eave_drop_m + tv_m),
        ]
        roof_solid = self._make_poly_solid(chevron_pts, ry1_m - ry0_m, z_off=0.0)
        roof_shape = self._wrap_solids([roof_solid], mat_name=roof_mat)
        rid = self.add(
            f"IFCROOF('{make_guid()}',{self.oh},'Pitched Gable Roof ({roof_data['pitch_deg']} deg)',$,'{roof_mat}',{roof_pl},{roof_shape},$,.GABLE_ROOF.)"
        )
        self.storey_elements[lvl].append(rid)
        self.bind_material(rid, roof_mat)

        # 2. South & North Triangular Gable End Walls (Flush under roof slopes)
        tri_pts = [(-whw_m, 0.0), (whw_m, 0.0), (0.0, rh_m)]
        for g_label, gy_start in [("South Gable End Wall", wy0_m), ("North Gable End Wall", wy1_m - wt_m)]:
            g_pl = self._make_placement(st_pl, cx_m, gy_start, 0.0, ux=-1.0, uy=0.0, uz=0.0, zx=0.0, zy=1.0, zz=0.0)
            g_solid = self._make_poly_solid(tri_pts, wt_m, z_off=0.0)
            g_shape = self._wrap_solids([g_solid], mat_name=wall_mat)
            gwid = self.add(
                f"IFCWALL('{make_guid()}',{self.oh},'{g_label}',$,'{wall_mat}',{g_pl},{g_shape},$)"
            )
            self.storey_elements[lvl].append(gwid)
            self.bind_material(gwid, wall_mat)

        # 3. Architectural Masonry Chimney
        ch = roof_data.get("chimney")
        if ch:
            self.add_box_element(
                lvl, "IFCBUILDINGELEMENTPROXY", "Masonry Chimney",
                ch["x0"], ch["y0"], ch["x1"], ch["y1"], 0.0, ch["z1"] - ch["z0"],
                "Chimney Brick",
            )

    def add_column(self, col_data, elev_map):
        b_lvl = col_data["base_level"]
        t_lvl = col_data["top_level"]
        if b_lvl not in self.storeys:
            return
        _, st_pl, z0_m = self.storeys[b_lvl]
        z1_m = elev_map.get(t_lvl, 42.5) * FT_TO_M
        h_m = max(0.5, z1_m - z0_m)
        x_m, y_m = col_data["x"] * FT_TO_M, col_data["y"] * FT_TO_M
        w_m, d_m = col_data["width_ft"] * FT_TO_M, col_data["depth_ft"] * FT_TO_M

        pl = self._make_placement(st_pl, x_m, y_m, 0.0)
        solid = self._make_rect_solid(w_m, d_m, h_m)
        shape = self._wrap_solids([solid], mat_name="RCC Concrete M25")
        cid = self.add(
            f"IFCCOLUMN('{make_guid()}',{self.oh},'Structural Column',$,'Concrete-Rectangular',{pl},{shape},$)"
        )
        self.storey_elements[b_lvl].append(cid)
        self.bind_material(cid, "RCC Concrete M25")

    def add_slab(self, slab_data):
        lvl = slab_data["level"]
        if lvl not in self.storeys:
            return
        _, st_pl, _ = self.storeys[lvl]
        pts = slab_data["boundary"]
        if len(pts) < 3:
            return
        t_m = slab_data.get("thickness_ft", 0.6) * FT_TO_M

        pt_refs = [self.add(f"IFCCARTESIANPOINT(({fnum(p[0]*FT_TO_M)},{fnum(p[1]*FT_TO_M)}))") for p in pts]
        pt_refs.append(pt_refs[0])
        poly = self.add(f"IFCPOLYLINE(({','.join(pt_refs)}))")
        prof = self.add(f"IFCARBITRARYCLOSEDPROFILEDEF(.AREA.,$,{poly})")
        pt3 = self.add(f"IFCCARTESIANPOINT((0.0,0.0,{fnum(-t_m)}))")
        ax3 = self.add(f"IFCAXIS2PLACEMENT3D({pt3},{self.dir_z},{self.dir_x})")
        solid = self.add(f"IFCEXTRUDEDAREASOLID({prof},{ax3},{self.dir_z},{fnum(t_m)})")
        shape = self._wrap_solids([solid], mat_name="Slab Concrete Grey")
        pl = self._make_placement(st_pl, 0.0, 0.0, 0.0)

        stype = ".ROOF." if "TERRACE" in slab_data["slab_type"] or "MUMTY" in slab_data["slab_type"] or "ROOF" in slab_data["slab_type"] else ".FLOOR."
        sid = self.add(
            f"IFCSLAB('{make_guid()}',{self.oh},'{slab_data['slab_type']}',$,'Floor/Roof Slab',{pl},{shape},$,{stype})"
        )
        self.storey_elements[lvl].append(sid)
        self.bind_material(sid, "Slab Concrete Grey")

    def add_wall_with_openings(self, w_idx, w_data):
        lvl = w_data["base_level"]
        if lvl not in self.storeys:
            return
        _, st_pl, _ = self.storeys[lvl]
        x1, y1 = w_data["start"][0] * FT_TO_M, w_data["start"][1] * FT_TO_M
        x2, y2 = w_data["end"][0] * FT_TO_M, w_data["end"][1] * FT_TO_M
        dx, dy = x2 - x1, y2 - y1
        length_m = math.hypot(dx, dy)
        if length_m < 0.05:
            return
        ux, uy = dx / length_m, dy / length_m
        t_m = w_data.get("thickness_ft", 0.75) * FT_TO_M
        h_m = w_data.get("height_ft", 10.0) * FT_TO_M

        wtype = w_data.get("wall_type", "EXT_9IN")
        mat = "RCC Concrete M25" if "SHEAR" in wtype else ("Partition Wall 115mm" if "INT" in wtype else self.ext_wall_mat)

        w_pl = self._make_placement(st_pl, x1, y1, 0.0, ux=ux, uy=uy)

        ap0 = self.add("IFCCARTESIANPOINT((0.0,0.0))")
        ap1 = self.add(f"IFCCARTESIANPOINT(({fnum(length_m)},0.0))")
        axis_poly = self.add(f"IFCPOLYLINE(({ap0},{ap1}))")
        axis_rep = self.add(f"IFCSHAPEREPRESENTATION({self.axis_ctx},'Axis','Curve2D',({axis_poly}))")

        solid = self._make_rect_solid(length_m, t_m, h_m, cx=length_m / 2.0, cy=0.0)
        shape = self._wrap_solids([solid], extra_reps=[axis_rep], mat_name=mat)

        wid = self.add(
            f"IFCWALLSTANDARDCASE('{make_guid()}',{self.oh},'Wall-{mat}',$,'{wtype}',{w_pl},{shape},$)"
        )
        self.wall_id_by_idx[w_idx] = wid
        self.storey_elements[lvl].append(wid)
        self.bind_wall_layer_usage(wid, mat, t_m)

        for op in w_data.get("openings", []):
            off_m = op["offset_ft"] * FT_TO_M
            ow_m = op["width_ft"] * FT_TO_M
            sill_m = op["sill_ft"] * FT_TO_M
            oh_m = op["height_ft"] * FT_TO_M
            if off_m + ow_m > length_m - 0.05 or sill_m + oh_m > h_m + 0.05:
                continue

            op_pl = self._make_placement(w_pl, off_m, 0.0, sill_m)
            op_solid = self._make_rect_solid(ow_m, t_m + 0.16, oh_m, cx=ow_m / 2.0, cy=0.0)
            op_shape = self._wrap_solids([op_solid], mat_name=None)
            op_id = self.add(
                f"IFCOPENINGELEMENT('{make_guid()}',{self.oh},'Opening',$,$,{op_pl},{op_shape},$)"
            )
            self.add(f"IFCRELVOIDSELEMENT('{make_guid()}',{self.oh},$,$,{wid},{op_id})")

            otype = op.get("type", "WINDOW")
            fill_mat = "Tempered Glass" if otype in ("WINDOW", "SLIDING_DOOR") else "Aluminum Door Frame"
            fill_pl = self._make_placement(op_pl, 0.0, 0.0, 0.0)
            fill_solid = self._make_rect_solid(ow_m, 0.05, oh_m, cx=ow_m / 2.0, cy=0.0)
            plan_rep = self._make_opening_plan_rep(otype, ow_m, t_m)
            fill_shape = self._wrap_solids([fill_solid], extra_reps=[plan_rep], mat_name=fill_mat)

            if otype == "WINDOW":
                fid = self.add(
                    f"IFCWINDOW('{make_guid()}',{self.oh},'Glazed Window',$,'Window',{fill_pl},{fill_shape},$,{fnum(oh_m)},{fnum(ow_m)})"
                )
                self.style_members[self.style_window].append(fid)
            else:
                is_slide = "SLIDING" in otype
                d_label = "Sliding Glass Door" if is_slide else "Flush Door"
                fid = self.add(
                    f"IFCDOOR('{make_guid()}',{self.oh},'{d_label}',$,'{otype}',{fill_pl},{fill_shape},$,{fnum(oh_m)},{fnum(ow_m)})"
                )
                self.style_members[self.style_sliding_door if is_slide else self.style_swing_door].append(fid)

            self.bind_material(fid, fill_mat)
            self.add(f"IFCRELFILLSELEMENT('{make_guid()}',{self.oh},$,$,{op_id},{fid})")
            self.storey_elements[lvl].append(fid)

    def add_wall_connections(self, connections):
        for conn in connections:
            wid1 = self.wall_id_by_idx.get(conn["w1"])
            wid2 = self.wall_id_by_idx.get(conn["w2"])
            if not wid1 or not wid2:
                continue
            self.add(
                f"IFCRELCONNECTSPATHELEMENTS('{make_guid()}',{self.oh},'WallJoin',$,$,{wid1},{wid2},(),(),{conn['t2']},{conn['t1']})"
            )

    def add_railing(self, r_data):
        lvl = r_data["level"]
        if lvl not in self.storeys:
            return
        _, st_pl, _ = self.storeys[lvl]
        x1, y1 = r_data["start"][0] * FT_TO_M, r_data["start"][1] * FT_TO_M
        x2, y2 = r_data["end"][0] * FT_TO_M, r_data["end"][1] * FT_TO_M
        dx, dy = x2 - x1, y2 - y1
        length_m = math.hypot(dx, dy)
        if length_m < 0.05:
            return
        ux, uy = dx / length_m, dy / length_m
        h_m = r_data.get("height_ft", 3.5) * FT_TO_M

        pl = self._make_placement(st_pl, x1, y1, 0.0, ux=ux, uy=uy)
        solid = self._make_rect_solid(length_m, 0.05, h_m, cx=length_m / 2.0, cy=0.0)
        shape = self._wrap_solids([solid], mat_name="Tempered Glass")
        rid = self.add(
            f"IFCRAILING('{make_guid()}',{self.oh},'Glass Balcony Railing',$,'Glass Guardrail',{pl},{shape},$,.GUARDRAIL.)"
        )
        self.storey_elements[lvl].append(rid)
        self.bind_material(rid, "Tempered Glass")

    def add_stair_flight(self, st_data):
        lvl = st_data["base_level"]
        if lvl not in self.storeys:
            return
        _, st_pl, _ = self.storeys[lvl]
        x0, xl, x1 = st_data["x0"] * FT_TO_M, st_data["x_land"] * FT_TO_M, st_data["x1"] * FT_TO_M
        y0, ym, y1 = st_data["y0"] * FT_TO_M, st_data["y_mid"] * FT_TO_M, st_data["y1"] * FT_TO_M
        h_m = st_data["height_ft"] * FT_TO_M

        steps = 8
        tread_m = (x1 - xl) / steps
        riser_m = (h_m / 2.0) / steps
        fl_w1 = ym - y0
        fl_w2 = y1 - ym
        solids = []

        for i in range(steps):
            cx = x1 - (i + 0.5) * tread_m
            cy = y0 + fl_w1 / 2.0
            solids.append(self._make_rect_solid(tread_m, fl_w1, riser_m * 1.4, cx=cx, cy=cy, z_off=i * riser_m))

        solids.append(
            self._make_rect_solid(xl - x0, y1 - y0, 0.18, cx=(x0 + xl) / 2.0, cy=(y0 + y1) / 2.0, z_off=h_m / 2.0 - 0.18)
        )

        for i in range(steps):
            cx = xl + (i + 0.5) * tread_m
            cy = ym + fl_w2 / 2.0
            solids.append(
                self._make_rect_solid(tread_m, fl_w2, riser_m * 1.4, cx=cx, cy=cy, z_off=h_m / 2.0 + i * riser_m)
            )

        pl = self._make_placement(st_pl, 0.0, 0.0, 0.0)
        shape = self._wrap_solids(solids, mat_name="RCC Concrete M25")
        sf_id = self.add(
            f"IFCSTAIRFLIGHT('{make_guid()}',{self.oh},'RCC Dog-Legged Staircase',$,'Staircase',{pl},{shape},$,{steps*2},{steps*2},{fnum(riser_m)},{fnum(tread_m)})"
        )
        self.storey_elements[lvl].append(sf_id)
        self.bind_material(sf_id, "RCC Concrete M25")

    def add_box_element(self, lvl, entity_cls, name, x0_ft, y0_ft, x1_ft, y1_ft, z0_rel_ft, h_ft, mat_name):
        if lvl not in self.storeys:
            return
        _, st_pl, _ = self.storeys[lvl]
        w_m = max(0.05, (x1_ft - x0_ft) * FT_TO_M)
        d_m = max(0.05, (y1_ft - y0_ft) * FT_TO_M)
        h_m = max(0.05, h_ft * FT_TO_M)
        cx_m = ((x0_ft + x1_ft) / 2.0) * FT_TO_M
        cy_m = ((y0_ft + y1_ft) / 2.0) * FT_TO_M
        z_m = z0_rel_ft * FT_TO_M

        pl = self._make_placement(st_pl, cx_m, cy_m, z_m)
        solid = self._make_rect_solid(w_m, d_m, h_m)
        shape = self._wrap_solids([solid], mat_name=mat_name)

        if entity_cls == "IFCBUILDINGELEMENTPROXY":
            eid = self.add(
                f"IFCBUILDINGELEMENTPROXY('{make_guid()}',{self.oh},'{name}',$,'{name}',{pl},{shape},$,.ELEMENT.)"
            )
        else:
            eid = self.add(
                f"{entity_cls}('{make_guid()}',{self.oh},'{name}',$,'{name}',{pl},{shape},$)"
            )
        self.storey_elements[lvl].append(eid)
        self.bind_material(eid, mat_name)

    def add_solar_panel(self, lvl, sp, base_elev_ft):
        if lvl not in self.storeys:
            return
        _, st_pl, _ = self.storeys[lvl]
        w_m = (sp["x1"] - sp["x0"]) * FT_TO_M
        d_m = (sp["y1"] - sp["y0"]) * FT_TO_M
        cx_m = ((sp["x0"] + sp["x1"]) / 2.0) * FT_TO_M
        cy_m = ((sp["y0"] + sp["y1"]) / 2.0) * FT_TO_M
        z_rel_m = (sp["z_base"] - base_elev_ft) * FT_TO_M

        ang = math.radians(20.0)
        pl = self._make_placement(
            st_pl, cx_m, cy_m, z_rel_m + 0.35,
            ux=1.0, uy=0.0, uz=0.0, zx=0.0, zy=-math.sin(ang), zz=math.cos(ang),
        )
        solid = self._make_rect_solid(w_m, d_m, 0.06)
        shape = self._wrap_solids([solid], mat_name="Solar PV Silicon")
        eid = self.add(
            f"IFCBUILDINGELEMENTPROXY('{make_guid()}',{self.oh},'Solar PV Panel',$,'Solar PV',{pl},{shape},$,.ELEMENT.)"
        )
        self.storey_elements[lvl].append(eid)
        self.bind_material(eid, "Solar PV Silicon")

    def finalize_and_write(self, output_path):
        if self.storeys:
            st_refs = ",".join(v[0] for v in self.storeys.values())
            self.add(f"IFCRELAGGREGATES('{make_guid()}',{self.oh},'BuildingToStoreys',$,{self.bldg},({st_refs}))")

        for st_name, sp_ids in self.storey_spaces.items():
            if sp_ids:
                st_id = self.storeys[st_name][0]
                self.add(
                    f"IFCRELAGGREGATES('{make_guid()}',{self.oh},'StoreyToSpaces',$,{st_id},({','.join(sp_ids)}))"
                )

        for st_name, elems in self.storey_elements.items():
            if elems:
                st_id = self.storeys[st_name][0]
                self.add(
                    f"IFCRELCONTAINEDINSPATIALSTRUCTURE('{make_guid()}',{self.oh},'StoreyElements',$,({','.join(elems)}),{st_id})"
                )

        for style_id, members in self.style_members.items():
            if members:
                self.add(
                    f"IFCRELDEFINESBYTYPE('{make_guid()}',{self.oh},$,$,({','.join(members)}),{style_id})"
                )

        for mname, elems in self.mat_elements.items():
            if elems:
                self.add(
                    f"IFCRELASSOCIATESMATERIAL('{make_guid()}',{self.oh},'MatAssoc',$,({','.join(elems)}),{self.materials[mname]})"
                )

        for key, elems in self.wall_usage_elements.items():
            if elems:
                self.add(
                    f"IFCRELASSOCIATESMATERIAL('{make_guid()}',{self.oh},'WallLayerAssoc',$,({','.join(elems)}),{self.wall_layer_usages[key]})"
                )

        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        ts_iso = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
        header = (
            "ISO-10303-21;\n"
            "HEADER;\n"
            "FILE_DESCRIPTION(('ViewDefinition [CoordinationView_V2.0]'),'2;1');\n"
            f"FILE_NAME('{os.path.basename(output_path)}','{ts_iso}',('Saurabh Kapurwar'),('Saurabh BIM Studio'),'IFC2X3-GlobalBIM-v3','AI BEP-to-BIM Engine','');\n"
            "FILE_SCHEMA(('IFC2X3'));\n"
            "ENDSEC;\n"
            "DATA;\n"
        )
        footer = "ENDSEC;\nEND-ISO-10303-21;\n"
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(header)
            f.write("\n".join(self.lines) + "\n")
            f.write(footer)
        return output_path


def export_bim_to_ifc(spec: dict, output_path="outputs/SaurabhBIM_Editable_3D.ifc"):
    """Converts Global QC-healed 3D BIM spec into a Revit-certified IFC2X3 file."""
    proj = spec.get("project", {})
    reg = spec.get("region", {})
    ext_mat = reg.get("ext_wall_mat", "Brickwork Wall 230mm")
    reg_code = reg.get("code", "NBC 2016")

    w = IFC2X3Writer(
        project_name=f"{reg_code} - {proj.get('type', 'BIM')} {proj.get('plot_w', 33):.0f}x{proj.get('plot_l', 67):.0f}",
        ext_wall_mat=ext_mat,
    )

    elev_map = {}
    for lv in spec.get("levels", []):
        w.add_storey(lv["name"], lv["elevation_ft"])
        elev_map[lv["name"]] = lv["elevation_ft"]

    w.add_grids(spec.get("grids", {}))

    for rm in spec.get("rooms", []):
        w.add_space(rm)

    for col in spec.get("columns", []):
        w.add_column(col, elev_map)

    for slab in spec.get("slabs", []):
        w.add_slab(slab)

    for w_idx, wall in enumerate(spec.get("walls", [])):
        w.add_wall_with_openings(w_idx, wall)

    w.add_wall_connections(spec.get("wall_connections", []))

    for rail in spec.get("railings", []):
        w.add_railing(rail)

    for st in spec.get("stairs", []):
        w.add_stair_flight(st)

    # 3D Pitched Gable Roof + Gable End Walls + Chimney (USA / UK / Austria)
    if spec.get("pitched_roof"):
        w.add_pitched_roof(spec["pitched_roof"])

    first_lvl = "02_First_Floor_PlaySchool" if "02_First_Floor_PlaySchool" in elev_map else spec["levels"][0]["name"]
    for wd in spec.get("facade_wood", []):
        z_rel = wd["z0"] - elev_map.get(first_lvl, 0.0)
        w.add_box_element(
            first_lvl, "IFCBUILDINGELEMENTPROXY", "Vertical Wood Facade Panel",
            wd["x"] - 0.15, wd["y0"], wd["x"] + 0.15, wd["y1"], z_rel, wd["z1"] - wd["z0"],
            "Teak Wood Cladding",
        )

    ter_lvl = "05_Terrace_Floor" if "05_Terrace_Floor" in elev_map else spec["levels"][-1]["name"]
    ter_z = elev_map.get(ter_lvl, 42.5)
    for pg in spec.get("pergola", []):
        h_p = pg["z_top"] - pg["z_base"]
        for px in [pg["x0"], pg["x1"] - 0.6]:
            for py in [pg["y0"], pg["y1"] - 0.6]:
                w.add_box_element(ter_lvl, "IFCCOLUMN", "Pergola Post", px, py, px + 0.6, py + 0.6, 0.0, h_p, "Teak Wood Cladding")
        num_r = 7
        for i in range(num_r):
            ry = pg["y0"] + i * ((pg["y1"] - pg["y0"] - 0.4) / (num_r - 1))
            w.add_box_element(ter_lvl, "IFCBEAM", "Pergola Rafter", pg["x0"] - 0.5, ry, pg["x1"] + 0.5, ry + 0.4, h_p - 0.6, 0.6, "Teak Wood Cladding")

    mum_lvl = "07_Mumty_Roof" if "07_Mumty_Roof" in elev_map else ter_lvl
    mum_z = elev_map.get(mum_lvl, 53.5)
    for oht in spec.get("oht", []):
        w.add_box_element(
            mum_lvl, "IFCBUILDINGELEMENTPROXY", "Overhead Water Tank (OHT)",
            oht["x0"], oht["y0"], oht["x1"], oht["y1"], oht["z0"] - mum_z, oht["z1"] - oht["z0"],
            "RCC Concrete M25",
        )

    for sp in spec.get("solar_panels", []):
        w.add_solar_panel(ter_lvl, sp, ter_z)

    return w.finalize_and_write(output_path)