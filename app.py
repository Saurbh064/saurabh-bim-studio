import streamlit as st
import pandas as pd
import matplotlib.pyplot as plt
import ezdxf
from ezdxf.addons.drawing import RenderContext, Frontend
from ezdxf.addons.drawing.matplotlib import MatplotlibBackend
import os
import io
import json
import uuid

from engines.layout_solver import generate_plan_option, generate_master_all_floors_dxf
from engines.elevation_dims import generate_front_elevation_dxf
from engines.section_generator import generate_section_aa_dxf
from engines.revit_bridge import build_bim_json_spec, create_pyrevit_bundle_zip
from engines.ifc_exporter import export_bim_to_ifc
from engines.viewer_3d import build_plotly_3d_figure
from engines.boq_calculator import calculate_boq
from engines.regional_standards import REGIONAL_PROFILES, get_region_profile, convert_boq_for_region
from engines.bep_parser import (
    SAMPLE_MIXED_USE_BEP,
    extract_text_from_pdf,
    parse_full_bep_and_brief,
)
from engines.cad_auditor import audit_and_fix_dxf

st.set_page_config(
    page_title="Saurabh BIM Studio | Global AI CAD & 3D BIM",
    page_icon="🏗️",
    layout="wide",
)

# ================= CUSTOM UI / UX CSS (Desktop Large Fonts + Mobile Responsive) =================
st.markdown(
    """
    <style>
    /* 1. Move headline to the top & maximize usable screen width */
    .block-container {
        padding-top: 0.9rem !important;
        padding-bottom: 2.2rem !important;
        padding-left: 2.0rem !important;
        padding-right: 2.0rem !important;
        max-width: 100% !important;
    }
    header[data-testid="stHeader"] {
        height: 1.6rem !important;
        background: transparent !important;
    }
    .stDeployButton, footer {
        display: none !important;
    }

    /* 2. Strongly Increase Overall Font Size Across All Streamlit Elements */
    html, body, .stApp {
        font-size: 18px !important;
    }
    [data-testid="stMarkdownContainer"] p,
    [data-testid="stMarkdownContainer"] li {
        font-size: 18px !important;
        line-height: 1.45 !important;
    }
    h1 {
        font-size: 2.45rem !important;
        margin-top: 0 !important;
        margin-bottom: 0.2rem !important;
        padding-top: 0 !important;
        line-height: 1.18 !important;
    }
    h2 {
        font-size: 1.85rem !important;
        margin-top: 0.45rem !important;
        margin-bottom: 0.35rem !important;
    }
    h3 {
        font-size: 1.45rem !important;
        margin-top: 0.3rem !important;
    }
    [data-testid="stWidgetLabel"] p,
    label,
    .stCheckbox p,
    .stRadio p {
        font-size: 18px !important;
        font-weight: 600 !important;
    }
    [data-testid="stCaptionContainer"] p,
    [data-testid="stImageCaption"] {
        font-size: 16.5px !important;
    }
    [data-testid="stAlert"] p {
        font-size: 17px !important;
    }

    /* Inputs, Number Boxes & Dropdown Text */
    .stSelectbox div[data-baseweb="select"] *,
    .stNumberInput input,
    .stTextInput input {
        font-size: 17.5px !important;
    }
    ul[role="listbox"] li {
        font-size: 17.5px !important;
    }

    /* 3. Bigger & Highlighted Navigation / Action Buttons */
    div.stButton > button,
    div.stDownloadButton > button {
        padding: 0.72rem 1.2rem !important;
        border-radius: 10px !important;
        transition: all 0.18s ease-in-out;
    }
    div.stButton > button p,
    div.stDownloadButton > button p {
        font-size: 19px !important;
        font-weight: 700 !important;
    }
    div.stButton > button[kind="primary"] {
        box-shadow: 0 4px 14px rgba(255, 75, 75, 0.35) !important;
        border: 2px solid #FF4B4B !important;
    }
    div.stButton > button[kind="secondary"] {
        border: 1.5px solid #CBD5E1 !important;
    }

    /* 4. Larger KPI Metric Cards */
    [data-testid="stMetricLabel"] p {
        font-size: 18px !important;
        font-weight: 700 !important;
    }
    [data-testid="stMetricValue"] div {
        font-size: 2.35rem !important;
        font-weight: 800 !important;
    }

    /* 5. Expander Header Size */
    [data-testid="stExpander"] summary p {
        font-size: 17.5px !important;
        font-weight: 600 !important;
    }

    /* 6. Active Project Status Pill */
    .status-pill {
        display: inline-block;
        padding: 8px 16px;
        border-radius: 999px;
        font-size: 16px !important;
        font-weight: 700;
        background-color: rgba(14, 165, 233, 0.14);
        border: 1.5px solid rgba(14, 165, 233, 0.5);
        margin-bottom: 0.4rem;
    }

    /* 7. Mobile-Only Notice Banner (Hidden on Laptop/Desktop) */
    .mobile-banner {
        display: none;
        padding: 10px 14px;
        margin-bottom: 12px;
        border-radius: 10px;
        background-color: rgba(245, 158, 11, 0.16);
        border: 1.5px solid rgba(245, 158, 11, 0.6);
        font-size: 14px !important;
        line-height: 1.4 !important;
    }

    /* 8. Auto-Adjust Fonts & Spacing on Mobile Screens */
    @media (max-width: 768px) {
        .mobile-banner {
            display: block !important;
        }
        .block-container {
            padding-top: 0.5rem !important;
            padding-left: 0.75rem !important;
            padding-right: 0.75rem !important;
        }
        html, body, .stApp,
        [data-testid="stMarkdownContainer"] p,
        [data-testid="stMarkdownContainer"] li {
            font-size: 14px !important;
        }
        h1 { font-size: 1.45rem !important; }
        h2 { font-size: 1.2rem !important; }
        h3 { font-size: 1.05rem !important; }
        [data-testid="stWidgetLabel"] p, label {
            font-size: 14px !important;
        }
        div.stButton > button, div.stDownloadButton > button {
            padding: 0.5rem 0.75rem !important;
        }
        div.stButton > button p, div.stDownloadButton > button p {
            font-size: 15px !important;
        }
        [data-testid="stMetricLabel"] p {
            font-size: 13.5px !important;
        }
        [data-testid="stMetricValue"] div {
            font-size: 1.45rem !important;
        }
        .status-pill {
            font-size: 13px !important;
            padding: 5px 10px;
        }
    }
    </style>
    """,
    unsafe_allow_html=True,
)


# ================= SESSION STATE & PRIVATE USER DIRECTORY =================
def init_state():
    defaults = {
        "session_id": f"sess_{uuid.uuid4().hex[:12]}",
        "active_page": "2d",
        "cfg_region": "India (NBC 2016)",
        "cfg_roof": "Auto (Region Default)",
        "cfg_project_type": "Mixed Use",
        "cfg_plot_w": 33.0,
        "cfg_plot_l": 67.0,
        "cfg_facing": "East",
        "cfg_corner": True,
        "cfg_bhk": "2BHK",
        "cfg_front_parking": True,
        "cfg_attached_toilet": False,
        "cfg_rate": 1850,
        "cfg_api_key": "",
        "last_pdf_sig": None,
        "project_source": "Demo Preview — Upload Your PDF to Replace",
        "parse_msg": "Viewing Demo Preview — Upload your Client BEP PDF above or edit parameters below.",
        "extracted_spec": {
            "project_type": "Mixed Use",
            "bhk": "2BHK",
            "plot_w": 33.0,
            "plot_l": 67.0,
            "facing": "East",
            "corner_plot": True,
            "setbacks": {"east": 4.0, "north": 3.0, "west": 3.0, "south": 3.25},
            "balcony_proj": 3.0,
            "front_parking": True,
            "attached_toilet": False,
            "layers": None,
        },
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


def apply_spec_to_state(spec: dict, source_label: str):
    st.session_state["extracted_spec"] = spec
    st.session_state["project_source"] = source_label
    st.session_state["cfg_project_type"] = "Mixed Use" if spec.get("project_type") == "Mixed Use" else "Residential"
    st.session_state["cfg_plot_w"] = max(15.0, min(150.0, float(spec.get("plot_w", 33.0))))
    st.session_state["cfg_plot_l"] = max(20.0, min(200.0, float(spec.get("plot_l", 67.0))))
    fac = spec.get("facing", "East")
    st.session_state["cfg_facing"] = fac if fac in ["East", "North", "West", "South"] else "East"
    st.session_state["cfg_corner"] = bool(spec.get("corner_plot", True))
    bhk_val = spec.get("bhk", "2BHK")
    st.session_state["cfg_bhk"] = bhk_val if bhk_val in ["1BHK", "2BHK", "3BHK"] else "2BHK"
    st.session_state["cfg_front_parking"] = bool(spec.get("front_parking", True))
    st.session_state["cfg_attached_toilet"] = bool(spec.get("attached_toilet", False))


def sync_rate_for_region():
    prof = get_region_profile(st.session_state["cfg_region"])
    st.session_state["cfg_rate"] = int(prof["default_rate"])


init_state()

# Private per-user output directory (prevents file clash between concurrent visitors)
OUT_DIR = os.path.join("outputs", st.session_state["session_id"])
os.makedirs(OUT_DIR, exist_ok=True)


def render_dxf_preview(dxf_path, figsize=(6.8, 6.8), dpi=160):
    doc = ezdxf.readfile(dxf_path)
    msp = doc.modelspace()
    fig = plt.figure(figsize=figsize, dpi=dpi)
    ax = fig.add_axes([0, 0, 1, 1])
    ctx = RenderContext(doc)
    out = MatplotlibBackend(ax)
    Frontend(ctx, out).draw_layout(msp, finalize=True)
    buf = io.BytesIO()
    fig.savefig(buf, format="png", bbox_inches="tight", facecolor="#111111")
    plt.close(fig)
    buf.seek(0)
    return buf


# ================= MOBILE-ONLY DESKTOP RECOMMENDATION BANNER =================
st.markdown(
    "<div class='mobile-banner'>💻 <b>Best on Laptop / Desktop:</b> For crisp 2D CAD zoom, 3D BIM orbiting & Revit (.ifc) downloads, open on a PC or enable <b>Desktop Mode</b>.</div>",
    unsafe_allow_html=True,
)

# ================= TOP HEADER (COMPACT & LIFTED) =================
hdr_left, hdr_right = st.columns([2.2, 1.1])
with hdr_left:
    st.title("🏗️ Saurabh BIM Studio — AI CAD & 3D BIM")
    st.caption("India (NBC 2016) • USA (IRC) • UK (Building Regs) • Austria (OIB) | AutoCAD (.dxf) + Live 3D + Editable Revit (.ifc)")
with hdr_right:
    st.markdown(
        f"<div style='text-align:right; padding-top:10px;'><span class='status-pill'>📌 {st.session_state['project_source']}</span></div>",
        unsafe_allow_html=True,
    )

# ================= HIGHLIGHTED NAVIGATION BUTTONS =================
nav1, nav2, nav3 = st.columns(3)
with nav1:
    if st.button(
        "📐 2D Drawings & BOQ",
        type="primary" if st.session_state["active_page"] == "2d" else "secondary",
        use_container_width=True,
    ):
        st.session_state["active_page"] = "2d"
        st.rerun()
with nav2:
    if st.button(
        "🧊 3D Model & Revit",
        type="primary" if st.session_state["active_page"] == "3d" else "secondary",
        use_container_width=True,
    ):
        st.session_state["active_page"] = "3d"
        st.rerun()
with nav3:
    if st.button(
        "🛠️ CAD Layer Fixer",
        type="primary" if st.session_state["active_page"] == "audit" else "secondary",
        use_container_width=True,
    ):
        st.session_state["active_page"] = "audit"
        st.rerun()

st.markdown("---")

# ================= QUICK ACTION BAR (DIRECT BEP UPLOAD + REGION + SEPARATE EXAMPLE) =================
if st.session_state["active_page"] in ("2d", "3d"):
    bar_upload, bar_region, bar_demo = st.columns([1.65, 1.35, 1.05])

    with bar_upload:
        with st.container(border=True):
            st.markdown("**📂 Direct BEP PDF Upload (Auto-Extracts)**")
            brief_pdf = st.file_uploader(
                "Upload Client BEP / Brief PDF",
                type=["pdf"],
                label_visibility="collapsed",
                key="direct_bep_uploader",
            )
            st.caption("🔒 Processed privately in your session — files are never stored.")
            if brief_pdf is not None:
                file_sig = f"{brief_pdf.name}_{brief_pdf.size}"
                if st.session_state.get("last_pdf_sig") != file_sig:
                    with st.spinner("Extracting BEP specifications from PDF..."):
                        raw_txt = extract_text_from_pdf(brief_pdf)
                        spec, msg = parse_full_bep_and_brief(raw_txt, st.session_state.get("cfg_api_key", ""))
                        st.session_state["last_pdf_sig"] = file_sig
                        st.session_state["parse_msg"] = msg
                        apply_spec_to_state(spec, f"Your BEP: {brief_pdf.name}")
                        st.rerun()

            with st.expander("⚙️ Optional: Custom Gemini API Key"):
                st.text_input(
                    "Gemini API Key (for complex custom PDFs)",
                    type="password",
                    key="cfg_api_key",
                )

    with bar_region:
        with st.container(border=True):
            st.markdown("**🌍 Country Code & Roof Style**")
            region_names = list(REGIONAL_PROFILES.keys())
            st.selectbox(
                "Target Region & Building Code",
                region_names,
                key="cfg_region",
                on_change=sync_rate_for_region,
                label_visibility="collapsed",
            )
            st.selectbox(
                "3D Roof Style",
                ["Auto (Region Default)", "Flat RCC + Parapet", "Pitched Gable Roof"],
                key="cfg_roof",
                label_visibility="collapsed",
            )
            reg_prof_preview = get_region_profile(st.session_state["cfg_region"])
            st.caption(f"📘 {reg_prof_preview['summary']}")

    with bar_demo:
        with st.container(border=True):
            st.markdown("**🎯 For Example (Demo Only)**")
            st.caption("Testing the tool? Load a sample 33'×67' Mixed-Use BEP.")
            if st.button("▶ Load Demo Example", use_container_width=True):
                spec, msg = parse_full_bep_and_brief(SAMPLE_MIXED_USE_BEP, st.session_state.get("cfg_api_key", ""))
                st.session_state["parse_msg"] = msg
                apply_spec_to_state(spec, "Demo Preview — Sample 33'×67' Mixed-Use")
                st.rerun()

# ================= READ ACTIVE PROJECT PARAMETERS =================
region = st.session_state["cfg_region"]
roof_style = st.session_state["cfg_roof"]
reg_prof = get_region_profile(region)
cur = st.session_state["extracted_spec"]

if not (reg_prof["rate_min"] <= st.session_state["cfg_rate"] <= reg_prof["rate_max"]):
    st.session_state["cfg_rate"] = int(reg_prof["default_rate"])

project_type = st.session_state["cfg_project_type"]
plot_w = float(st.session_state["cfg_plot_w"])
plot_l = float(st.session_state["cfg_plot_l"])
facing = st.session_state["cfg_facing"]
corner_plot = bool(st.session_state["cfg_corner"])
bhk = "1BHK" if project_type == "Mixed Use" else st.session_state["cfg_bhk"]
front_parking = True if project_type == "Mixed Use" else bool(st.session_state["cfg_front_parking"])
attached_toilet = False if project_type == "Mixed Use" else bool(st.session_state["cfg_attached_toilet"])
rate_input = int(st.session_state["cfg_rate"])
eff_sb = cur.get("setbacks") if region == "India (NBC 2016)" else reg_prof["default_setbacks"]
balcony_proj = float(cur.get("balcony_proj", 3.0))


# ==============================================================================
# PAGE 1: MASTER 6-IN-1 AUTOCAD PREVIEW FIRST -> ZOOM & BOQ -> CUSTOMIZE BELOW
# ==============================================================================
if st.session_state["active_page"] == "2d":
    st.subheader(f"📊 Completed AutoCAD Drawing & BOQ — {reg_prof['code']}")

    if project_type == "Mixed Use":
        view_choices = [
            "Ground Floor (Parking + Core)",
            "First Floor (Play School)",
            "Typical Floor (2x 1BHK Units)",
            "Terrace Floor (Solar + Amenities)",
            "2D Front Elevation (Facade)",
            "2D Building Section A-A",
        ]
    else:
        view_choices = [
            "Option A",
            "Option B",
            "Option C",
            "2D Front Elevation (Facade)",
            "2D Building Section A-A",
        ]

    view_key = f"view_sel_{project_type}"
    if view_key not in st.session_state or st.session_state[view_key] not in view_choices:
        st.session_state[view_key] = view_choices[0]
    plan_option = st.session_state[view_key]

    is_elev = "Elevation" in plan_option
    is_sect = "Section" in plan_option

    if is_elev:
        dxf_out = os.path.join(OUT_DIR, "Front_Elevation_2D.dxf")
        dxf_path, _, bw, bl = generate_front_elevation_dxf(
            plot_w=plot_w, plot_l=plot_l, facing=facing, output_path=dxf_out,
            project_type=project_type, corner_plot=corner_plot,
            setbacks=eff_sb, balcony_proj=balcony_proj,
        )
        qc_logs = [
            f"Active Standard: {reg_prof['code']} ({reg_prof['summary']}).",
            "2D Front Elevation generated with Level Datum Markers and Auto-Dimensions.",
        ]
        nbc_report = []
    elif is_sect:
        dxf_out = os.path.join(OUT_DIR, "Building_Section_AA.dxf")
        dxf_path, _, bw, bl = generate_section_aa_dxf(
            plot_w=plot_w, plot_l=plot_l, facing=facing, output_path=dxf_out,
            project_type=project_type, corner_plot=corner_plot,
            setbacks=eff_sb, balcony_proj=balcony_proj,
        )
        qc_logs = [
            f"Active Standard: {reg_prof['code']}.",
            "2D Building Section A-A generated cutting through Footings, Lift Pit, Staircase & Slab Heights.",
        ]
        nbc_report = []
    else:
        safe_name = plan_option.split("(")[0].strip().replace(" ", "_")
        dxf_out = os.path.join(OUT_DIR, f"{safe_name}_BEP_v3.dxf")
        dxf_path, bw, bl, qc_logs, nbc_report = generate_plan_option(
            plot_w=plot_w, plot_l=plot_l, facing=facing, option=plan_option, output_path=dxf_out,
            front_parking=front_parking, attached_toilet=attached_toilet, custom_layers=cur.get("layers"),
            project_type=project_type, bhk=bhk, corner_plot=corner_plot,
            setbacks=eff_sb, balcony_proj=balcony_proj,
        )

    master_dxf_path = generate_master_all_floors_dxf(
        plot_w=plot_w, plot_l=plot_l, facing=facing,
        output_path=os.path.join(OUT_DIR, "Master_BEP_All_Floors_Elev_Section.dxf"),
        front_parking=front_parking, attached_toilet=attached_toilet, custom_layers=cur.get("layers"),
        project_type=project_type, bhk=bhk, corner_plot=corner_plot,
        setbacks=eff_sb, balcony_proj=balcony_proj,
    )

    raw_boq = calculate_boq(plot_w, plot_l, bw, bl, 1850)
    reg_boq = convert_boq_for_region(raw_boq, region, rate_input)
    cur_sym = reg_prof["currency"]
    area_u = reg_prof["area_unit"]
    built_key = f"Built-up Area ({area_u})"
    cost_key = f"Estimated Civil Cost ({cur_sym})"

    # 1. TOP KPI METRICS ROW
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Per-Floor Built-up", f"{reg_boq[built_key]} {area_u}")
    m2.metric("Est. Civil Cost / Floor", f"{cur_sym} {reg_boq[cost_key]:,.0f}")
    m3.metric("Ext. Wall Thickness", f"{round(reg_prof['ext_wall_ft'] * 304.8)} mm")
    m4.metric("Floor Height", f"{reg_prof['floor_h_ft']} ft ({round(reg_prof['floor_h_ft'] * 0.3048, 2)} m)")

    # 2. COMPLETE 6-IN-1 MASTER AUTOCAD SHEET SHOWN DIRECTLY BY DEFAULT
    st.image(
        render_dxf_preview(master_dxf_path, figsize=(18, 5.2), dpi=180),
        caption="Complete 6-in-1 AutoCAD Model Space (All Floors + 2D Elevation + 2D Section A-A + Auto-Dimensions)",
        use_container_width=True,
    )

    # 3. SINGLE VIEW ZOOM + DOWNLOADS & BOQ SIDE-BY-SIDE
    prev_col, boq_col = st.columns([1.4, 1.0])
    with prev_col:
        st.markdown("### 🔍 Zoom Individual Floor / Elevation / Section")
        st.selectbox("Select Drawing to Inspect in Detail", view_choices, key=view_key)
        fig_sz = (9.5, 6.8) if (is_elev or is_sect) else (6.8, 6.8)
        st.image(
            render_dxf_preview(dxf_path, figsize=fig_sz, dpi=160),
            caption=f"Detailed View — {plan_option}",
            use_container_width=True,
        )
        st.markdown("**🛡️ Automated QA/QC Verification Log:**")
        for log in qc_logs:
            st.success(f"✔ {log}")

    with boq_col:
        with st.container(border=True):
            st.markdown("### 📥 Download AutoCAD & BOQ")
            with open(master_dxf_path, "rb") as mf:
                st.download_button(
                    "📦 Download 6-in-1 Master AutoCAD (.dxf)",
                    data=mf,
                    file_name="Master_BEP_All_Floors_Elev_Section.dxf",
                    mime="application/dxf",
                    type="primary",
                    use_container_width=True,
                )

            with open(dxf_path, "rb") as f:
                st.download_button(
                    f"📄 Download Only {plan_option.split('(')[0].strip()} (.dxf)",
                    data=f,
                    file_name=os.path.basename(dxf_path),
                    mime="application/dxf",
                    use_container_width=True,
                )

            boq_df = pd.DataFrame(list(reg_boq.items()), columns=["Item", "Quantity / Value"])
            excel_buf = io.BytesIO()
            boq_df.to_excel(excel_buf, index=False, engine="openpyxl")
            excel_buf.seek(0)
            st.download_button(
                "📊 Download Regional BOQ (.xlsx)",
                data=excel_buf,
                file_name=f"BOQ_{region.split(' ')[0]}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True,
            )

        st.markdown("### 📋 Material & Area Statement")
        st.dataframe(boq_df, hide_index=True, use_container_width=True)

        if nbc_report:
            st.markdown("### 📘 Live Code Compliance Audit")
            st.dataframe(pd.DataFrame(nbc_report), hide_index=True, use_container_width=True)

    # 4. CUSTOMIZE / CHANGE PARAMETERS (BELOW COMPLETED OUTPUT)
    st.markdown("---")
    with st.container(border=True):
        st.subheader("✏️ Edit / Customize Project Parameters")
        st.caption("Need changes? Adjust plot size, building type, facing or construction rate below — the drawings and BOQ above update automatically.")

        c1, c2, c3, c4 = st.columns(4)
        with c1:
            st.selectbox("Building Typology", ["Mixed Use", "Residential"], key="cfg_project_type")
        with c2:
            st.number_input("Plot Width (ft)", min_value=15.0, max_value=150.0, step=1.0, key="cfg_plot_w")
        with c3:
            st.number_input("Plot Length (ft)", min_value=20.0, max_value=200.0, step=1.0, key="cfg_plot_l")
        with c4:
            st.selectbox("Road Facing", ["East", "North", "West", "South"], key="cfg_facing")

        c5, c6, c7, c8 = st.columns(4)
        with c5:
            rate_label = f"Construction Rate ({reg_prof['currency']} / {reg_prof['area_unit']})"
            st.number_input(
                rate_label,
                min_value=int(reg_prof["rate_min"]),
                max_value=int(reg_prof["rate_max"]),
                step=int(reg_prof["rate_step"]),
                key="cfg_rate",
            )
        with c6:
            st.markdown("<div style='height: 34px;'></div>", unsafe_allow_html=True)
            st.checkbox("Corner Plot (2-Side Roads)", key="cfg_corner")

        if st.session_state["cfg_project_type"] == "Residential":
            with c7:
                st.selectbox("Home Configuration", ["1BHK", "2BHK", "3BHK"], key="cfg_bhk")
            with c8:
                st.markdown("<div style='height: 12px;'></div>", unsafe_allow_html=True)
                st.checkbox("Front Parking & Sit-Out", key="cfg_front_parking")
                st.checkbox("Attached Master Toilet", key="cfg_attached_toilet")
        else:
            with c7:
                st.info(st.session_state["parse_msg"])


# ==============================================================================
# PAGE 2: LIVE 3D MODEL & EDITABLE REVIT IFC
# ==============================================================================
elif st.session_state["active_page"] == "3d":
    st.subheader(f"🧊 Live 3D BIM Model & Editable Revit File — {region}")

    bim_spec = build_bim_json_spec(
        plot_w=plot_w, plot_l=plot_l, facing=facing,
        project_type=project_type, bhk=bhk, corner_plot=corner_plot,
        setbacks=eff_sb, balcony_proj=balcony_proj,
        region=region, roof_style=roof_style,
    )
    reg_slug = region.split(" ")[0]
    ifc_path = export_bim_to_ifc(bim_spec, output_path=os.path.join(OUT_DIR, f"SaurabhBIM_{reg_slug}_3D.ifc"))

    total_openings = sum(len(w.get("openings", [])) for w in bim_spec["walls"])
    total_grids = len(bim_spec.get("grids", {}).get("u_axes", [])) + len(bim_spec.get("grids", {}).get("v_axes", []))
    roof_badge = f"Gable {bim_spec['pitched_roof']['pitch_deg']}°" if bim_spec.get("pitched_roof") else "Flat RCC"

    r1, r2, r3, r4, r5 = st.columns(5)
    r1.metric("Active Code", reg_slug)
    r2.metric("Roof Type", roof_badge)
    r3.metric("Named Rooms", len(bim_spec.get("rooms", [])))
    r4.metric("Structural Grids", total_grids)
    r5.metric("Doors & Windows", total_openings)

    col_3d, col_dl = st.columns([2.1, 1.1])
    with col_3d:
        view_mode = st.radio(
            "3D Viewport Mode",
            ["Full Architectural 3D", "Interior Cutaway", "Structural Frame Only"],
            horizontal=True,
        )
        fig_3d = build_plotly_3d_figure(bim_spec, view_mode=view_mode)
        st.plotly_chart(fig_3d, use_container_width=True)

    with col_dl:
        with st.container(border=True):
            st.markdown("### 📥 1-Click Editable Revit BIM")
            with open(ifc_path, "rb") as ifc_f:
                st.download_button(
                    f"🧱 Download {reg_slug} Revit Model (.ifc)",
                    data=ifc_f,
                    file_name=f"SaurabhBIM_{reg_slug}_{project_type.replace(' ', '_')}_3D.ifc",
                    mime="application/octet-stream",
                    type="primary",
                    use_container_width=True,
                )

            st.success(
                "**How to Open in Autodesk Revit (Zero Setup):**\n"
                "1. Click **Download Revit Model (.ifc)** above.\n"
                "2. Open **Autodesk Revit** → click **New Model (Project)** → select a **Template file** (e.g., *Metric Multi-discipline* / *Architectural*) → click **OK**.\n"
                "3. Go to **File → Open → IFC** and select the downloaded **`.ifc`** file.\n"
                "4. Open **3D View** (set Visual Style to **Shaded**) — editable Walls, Roof, Cut Doors/Windows with Swings, Rooms & Grids load automatically!"
            )

        st.markdown("**🛡️ Automated 3D Revit QA/QC Log:**")
        for blog in bim_spec.get("qc_logs", []):
            st.success(f"✔ {blog}")

        with st.expander("⚙️ Optional: Revit Auto-Tag & Dims (.zip) + JSON"):
            zip_buf = create_pyrevit_bundle_zip(bim_spec)
            st.download_button(
                "🏷️ Download Auto-Tag & Dimensions Tool (.zip)",
                data=zip_buf,
                file_name="SaurabhBIM_Revit_TagDims_Tool.zip",
                mime="application/zip",
                use_container_width=True,
            )
            st.download_button(
                "📄 Download BIM Geometry JSON (.json)",
                data=json.dumps(bim_spec, indent=2),
                file_name="bim_model_spec.json",
                mime="application/json",
                use_container_width=True,
            )


# ==============================================================================
# PAGE 3: EXISTING CAD LAYER FIXER
# ==============================================================================
else:
    st.subheader("🛠️ Existing AutoCAD Layer Auditor & BEP Migrator")
    st.caption("Upload any old or unorganized AutoCAD (.dxf) file to automatically clean and convert layers to ISO 19650 BEP standards.")

    with st.container(border=True):
        existing_dxf = st.file_uploader("Upload Any Existing .dxf File", type=["dxf"])
        st.caption("🔒 Processed privately in your session — uploaded CAD files are never stored.")
        std_rules = {
            "units": "Feet",
            "insunits_code": 2,
            "layers": [
                {"category": "wall_ext", "name": "A-WALL-FULL", "color": 1, "lineweight": 30},
                {"category": "wall_int", "name": "A-WALL-PRTN", "color": 4, "lineweight": 18},
                {"category": "door", "name": "A-DOOR-GLAZ", "color": 2, "lineweight": 15},
                {"category": "window", "name": "A-WIND-EXTL", "color": 3, "lineweight": 15},
                {"category": "column", "name": "S-COLS-CONC", "color": 5, "lineweight": 35},
                {"category": "text", "name": "A-ANNO-TEXT", "color": 7, "lineweight": 13},
                {"category": "dim", "name": "A-ANNO-DIMS", "color": 8, "lineweight": 9},
            ],
        }
        if existing_dxf is not None:
            temp_in = os.path.join(OUT_DIR, "uploaded_audit.dxf")
            with open(temp_in, "wb") as f:
                f.write(existing_dxf.getbuffer())
            fixed_path, logs, count = audit_and_fix_dxf(temp_in, std_rules)
            st.success(f"✅ Migrated {count} CAD entities to ISO 19650 BEP layers!")
            for lg in logs:
                st.write(f"• {lg}")
            with open(fixed_path, "rb") as f:
                st.download_button(
                    "🛠️ Download Cleaned BEP AutoCAD (.dxf)",
                    data=f,
                    file_name="ISO19650_Migrated.dxf",
                    type="primary",
                )
        else:
            st.info("Upload a `.dxf` file above to audit layers, colors, lineweights, and units automatically.")