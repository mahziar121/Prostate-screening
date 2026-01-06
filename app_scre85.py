from __future__ import annotations

import streamlit as st
import streamlit.components.v1 as components

# ============================================================
# APP CONFIG
# ============================================================
APP_NAME = "AUA/SUO Prostate Screening Navigator"
APP_VERSION = "1.9.0"
APP_AUTHOR = "Mahziar Khazaali, MD"
COPYRIGHT_YEAR = "2026"

st.set_page_config(page_title=APP_NAME, page_icon="🩺", layout="wide")

# ============================================================
# DEFAULTS / STATE
# ============================================================
DEFAULTS = {
    # Wizard
    "wizard_step": 1,  # 1=Screening, 2=Evaluation, 3=Biopsy result, 4=After negative biopsy, 5=Risk Stratification

    # Patient
    "age": 55,
    "life_expectancy_10y": True,

    # Risk factors
    "black_ancestry": False,
    "germline_mutation": False,
    "strong_fh": False,

    # PSA/DRE
    "psa_done": True,
    "psa_value": 2.5,
    "psa_repeated": False,
    "psa_repeat_value": 2.5,
    "dre_abnormal": False,
    
    # Calculator Inputs
    "psa_free": 0.0,
    "prostate_vol": 40.0,

    # Advanced diagnostics
    "mri_done": False,
    "pirads": "No MRI",
    "psa_density": 0.10,
    "biomarker_done": False,
    "biomarker_positive": False,

    # Biopsy
    "biopsy_result": "Not done",  # Not done / Negative / Positive
    
    # Risk Stratification Inputs
    "clinical_t": "cT1c",
    "grade_group": 1,
    "positive_cores": 20,

    # Calculated Outputs
    "calc_psa_density": 0.0,
    "calc_free_psa_pct": 0.0,
    "risk_group": None
}

PSA_DENSITY_HIGH = 0.15


def init_state() -> None:
    for k, v in DEFAULTS.items():
        if k not in st.session_state:
            st.session_state[k] = v


def reset_all() -> None:
    for k, v in DEFAULTS.items():
        st.session_state[k] = v
    set_qp({})
    st.rerun()


# ============================================================
# QUERY PARAMS (for focus/zoom window)
# ============================================================
def get_qp() -> dict:
    try:
        return dict(st.query_params)
    except Exception:
        return st.experimental_get_query_params()


def set_qp(params: dict) -> None:
    try:
        st.query_params.clear()
        for k, v in params.items():
            st.query_params[k] = v
    except Exception:
        st.experimental_set_query_params(**params)


def qp_first(qp: dict, key: str, default: str = "") -> str:
    v = qp.get(key, default)
    if isinstance(v, list):
        return v[0] if v else default
    return v if v is not None else default


# ============================================================
# CLINICAL HELPERS / CALCULATORS
# ============================================================
def calculate_psa_density(psa, vol):
    if vol <= 0: return 0.0
    return psa / vol

def calculate_free_psa_pct(free, total):
    if total <= 0: return 0.0
    return (free / total) * 100.0

def calculate_nccn_risk(t_stage, grade, psa, cores_pct):
    # Simplified NCCN Logic for Post-Biopsy Stratification
    if "T3b" in t_stage or "T4" in t_stage or grade == 5:
        return "Very High"
    if "T3a" in t_stage or grade == 4 or psa > 20:
        return "High"
    
    is_inter = False
    if "T2b" in t_stage or "T2c" in t_stage or grade in [2,3] or (10 <= psa <= 20):
        is_inter = True
    
    if is_inter:
        factors = 0
        if "T2b" in t_stage or "T2c" in t_stage: factors += 1
        if grade in [2,3]: factors += 1
        if 10 <= psa <= 20: factors += 1
        
        if grade == 3 or cores_pct >= 50 or factors >= 2:
            return "Unfavorable Intermediate"
        return "Favorable Intermediate"
        
    return "Low"

def is_high_risk() -> bool:
    s = st.session_state
    return bool(s.black_ancestry or s.germline_mutation or s.strong_fh)


def psa_threshold(age: int) -> float:
    # Simplified common age-based thresholds (for tool behavior)
    if age < 50:
        return 2.5
    if age < 60:
        return 3.5
    if age < 70:
        return 4.5
    return 6.5


def current_psa() -> float | None:
    s = st.session_state
    if not s.psa_done:
        return None
    return float(s.psa_repeat_value if s.psa_repeated else s.psa_value)


def psa_ge_2() -> bool:
    psa = current_psa()
    return bool(psa is not None and psa >= 2.0)


def psa_is_elevated_by_age_threshold() -> bool:
    psa = current_psa()
    if psa is None:
        return False
    return psa >= psa_threshold(int(st.session_state.age))


def mri_suspicious() -> bool:
    s = st.session_state
    return bool(s.mri_done and s.pirads in ["PI-RADS 3", "PI-RADS 4", "PI-RADS 5"])


def risk_params_high() -> bool:
    s = st.session_state
    density = s.calc_psa_density if s.calc_psa_density > 0 else float(s.psa_density)
    dre_risk = bool(s.dre_abnormal and psa_ge_2())
    return bool(
        is_high_risk()
        or (s.biomarker_done and s.biomarker_positive)
        or density > PSA_DENSITY_HIGH
        or dre_risk
    )


def screening_recommendation() -> tuple[str, str]:
    s = st.session_state
    age = int(s.age)

    if not s.life_expectancy_10y:
        return ("Discontinue routine screening.", "Screening benefit is lower when life expectancy is <10 years; individualize via SDM.")

    if age < 40:
        return ("Routine screening not generally recommended.", "Consider SDM only in unusual high-risk contexts.")
    if 40 <= age <= 45:
        if is_high_risk():
            return ("Offer PSA screening (SDM).", "Higher-risk groups may begin earlier.")
        return ("Routine screening not generally recommended.", "Consider baseline PSA in selected cases (SDM).")
    if 46 <= age <= 50:
        return ("Offer baseline PSA test (SDM).", "Baseline PSA can help future risk stratification.")
    if 51 <= age <= 69:
        return ("Offer regular screening (often every 2–4 years) using SDM.", "This age range has the strongest net benefit.")
    return ("Individualize or discontinue screening (SDM).", "Consider health status, PSA history, and preferences.")


def evaluation_recommendation() -> tuple[str, str]:
    s = st.session_state

    if s.dre_abnormal and not s.psa_done:
        return (
            "Obtain PSA first (DRE is supplementary; not a stand-alone screening test).",
            "Use PSA as the primary screening test, then interpret DRE as a risk-refining feature once PSA is known.",
        )

    if not s.psa_done:
        return ("Enter PSA to proceed.", "PSA is needed to place the patient on the evaluation pathway.")

    psa_elev = psa_is_elevated_by_age_threshold()

    if not psa_elev:
        if s.dre_abnormal:
            if not psa_ge_2():
                return (
                    "Abnormal DRE with PSA <2 → repeat PSA / safety-net follow-up (SDM).",
                    "DRE alone is not a screening test; when PSA is <2, the incremental risk signal is smaller. Confirm PSA and follow clinically.",
                )
            return (
                "PSA not elevated by age-threshold, but PSA ≥2 with abnormal DRE → risk evaluation (consider MRI ± biomarkers selectively).",
                "Abnormal DRE can refine risk during evaluation; use SDM to decide whether MRI/biomarkers would change biopsy decisions.",
            )
        return ("Resume screening / routine follow-up.", "PSA not elevated and DRE not suspicious.")

    if psa_elev and not s.psa_repeated:
        return ("Repeat PSA to confirm elevation.", "A newly elevated PSA should be confirmed before downstream testing.")

    if not s.mri_done:
        return ("Consider prostate MRI (± biomarkers selectively).", "MRI can better target biopsy and reduce unnecessary biopsy.")

    if mri_suspicious():
        return ("Proceed to targeted biopsy (± systematic).", "Suspicious MRI supports targeted sampling.")

    if risk_params_high():
        return ("Consider systematic biopsy (SDM).", "MRI negative, but risk parameters (including DRE when PSA ≥2) suggest residual risk.")
    return ("Forgo biopsy / safety-net follow-up (SDM).", "MRI negative and risk parameters low.")


def neg_biopsy_recommendation() -> tuple[str, str]:
    s = st.session_state
    if s.dre_abnormal and not s.psa_done:
        return (
            "Obtain PSA first (DRE is supplementary).",
            "Confirm PSA first; then use DRE as a risk-refining feature during evaluation.",
        )

    if not s.mri_done:
        return ("Obtain prostate MRI before considering repeat biopsy.", "MRI helps identify targets and stratify risk after a negative biopsy.")

    if mri_suspicious():
        return ("Repeat biopsy with MRI-targeted cores (± systematic).", "Suspicious MRI supports targeted re-biopsy.")

    if risk_params_high():
        return ("Consider repeat systematic biopsy (SDM).", "MRI negative but other risk parameters suggest residual risk.")
    return ("Resume screening / surveillance (SDM).", "MRI negative and low-risk parameters → lower probability of clinically significant cancer.")


# ============================================================
# PATHWAY DOT
# ============================================================
def node_style(nid: str, active: str) -> str:
    if nid == active:
        return 'style="rounded,filled" fillcolor="#dbeafe" color="#2563eb" fontcolor="#1e3a8a" penwidth="2.6"'
    return 'style="rounded,filled" fillcolor="white" color="#9ca3af" fontcolor="#374151" penwidth="1.2"'


def active_node_main() -> str:
    s = st.session_state
    if s.dre_abnormal and not s.psa_done: return "PSA_TEST"
    if not s.psa_done: return "PSA_TEST"
    psa_elev = psa_is_elevated_by_age_threshold()

    if not psa_elev:
        if s.dre_abnormal and psa_ge_2():
            return "GET_MRI" if not s.mri_done else ("TARGET_BIOPSY" if mri_suspicious() else ("SYS_BIOPSY" if risk_params_high() else "SDM_OMIT"))
        return "SCREEN_INTERVAL"

    if psa_elev and not s.psa_repeated: return "REPEAT_PSA"
    if not s.mri_done: return "GET_MRI"
    if mri_suspicious(): return "TARGET_BIOPSY"
    return "SYS_BIOPSY" if risk_params_high() else "SDM_OMIT"


def active_node_nb() -> str:
    s = st.session_state
    if not s.mri_done: return "NB_GET_MRI"
    if mri_suspicious(): return "NB_TARGET_BIOPSY"
    return "NB_SYS_BIOPSY" if risk_params_high() else "NB_RESUME"


def dot_main(active: str) -> str:
    return f"""
digraph MAIN {{
  rankdir=TB;
  bgcolor="transparent";
  graph [fontname="Helvetica" fontsize=22 pad="0.18" nodesep=0.55 ranksep=0.60 splines=ortho concentrate=true];
  node  [shape=box fontname="Helvetica" fontsize=16 margin="0.25,0.18" style="rounded,filled"];
  edge  [fontname="Helvetica" fontsize=12 color="#6b7280" penwidth=1.4 arrowsize=0.95];

  START [label="Start / risk\\nassessment" shape=ellipse {node_style("START", active)}];
  PSA_TEST [label="Obtain PSA\\n(primary test)" {node_style("PSA_TEST", active)}];
  DRE_NOTE [label="If abnormal DRE:\\nobtain/confirm PSA first" {node_style("DRE_NOTE", active)}];
  ELEVATED_Q [label="PSA elevated\\nby age-threshold?" shape=diamond style=filled fillcolor="#f3f4f6" color="#9ca3af"];
  SCREEN_INTERVAL [label="Resume screening\\n(2–4y via SDM)" {node_style("SCREEN_INTERVAL", active)}];
  REPEAT_PSA [label="Repeat PSA\\n(confirm elevation)" {node_style("REPEAT_PSA", active)}];
  GET_MRI [label="Consider / obtain MRI\\n(± biomarkers selective)" {node_style("GET_MRI", active)}];
  MRI_Q [label="MRI suspicious?\\n(PI-RADS ≥3)" shape=diamond style=filled fillcolor="#f3f4f6" color="#9ca3af"];
  TARGET_BIOPSY [label="Targeted biopsy\\n(± systematic)" {node_style("TARGET_BIOPSY", active)}];
  RISK_PARAMS [label="MRI 1–2 → risk params\\n(PSAD, biomarkers, DRE*)" {node_style("RISK_PARAMS", active)}];
  SYS_BIOPSY [label="Systematic biopsy\\n(selected cases)" {node_style("SYS_BIOPSY", active)}];
  SDM_OMIT [label="Forgo biopsy /\\nsafety net (SDM)" {node_style("SDM_OMIT", active)}];

  START -> PSA_TEST;
  START -> DRE_NOTE [style=dashed];
  PSA_TEST -> ELEVATED_Q;
  ELEVATED_Q -> SCREEN_INTERVAL [label="No"];
  ELEVATED_Q -> REPEAT_PSA [label="Yes (new)"];
  REPEAT_PSA -> ELEVATED_Q [label="Re-check"];
  ELEVATED_Q -> GET_MRI [label="Confirmed\\nelevation"];
  GET_MRI -> MRI_Q;
  MRI_Q -> TARGET_BIOPSY [label="Yes"];
  MRI_Q -> RISK_PARAMS [label="No (1–2)"];
  RISK_PARAMS -> SYS_BIOPSY [label="Higher risk"];
  RISK_PARAMS -> SDM_OMIT [label="Lower risk"];
}}
""".strip()


def dot_nb(active: str) -> str:
    return f"""
digraph NB {{
  rankdir=TB;
  bgcolor="transparent";
  graph [fontname="Helvetica" fontsize=22 pad="0.18" nodesep=0.55 ranksep=0.60 splines=ortho concentrate=true];
  node  [shape=box fontname="Helvetica" fontsize=16 margin="0.25,0.18" style="rounded,filled"];
  edge  [fontname="Helvetica" fontsize=12 color="#6b7280" penwidth=1.4 arrowsize=0.95];

  NB_START [label="After negative biopsy\\n(continue screening; re-assess)" shape=ellipse {node_style("NB_START", active)}];
  NB_GET_MRI [label="Obtain MRI\\n(if none) before repeat biopsy" {node_style("NB_GET_MRI", active)}];
  NB_MRI_Q [label="MRI suspicious?\\n(PI-RADS ≥3)" shape=diamond style=filled fillcolor="#f3f4f6" color="#9ca3af"];
  NB_TARGET_BIOPSY [label="Repeat targeted biopsy\\n(± systematic)" {node_style("NB_TARGET_BIOPSY", active)}];
  NB_RISK [label="MRI 1–2 → re-assess\\nrisk params (incl. DRE*)" {node_style("NB_RISK", active)}];
  NB_SYS [label="Consider repeat systematic\\nbiopsy (SDM)" {node_style("NB_SYS", active)}];
  NB_RESUME [label="Resume screening /\\nsurveillance (SDM)" {node_style("NB_RESUME", active)}];

  NB_START -> NB_GET_MRI;
  NB_GET_MRI -> NB_MRI_Q;
  NB_MRI_Q -> NB_TARGET_BIOPSY [label="Yes"];
  NB_MRI_Q -> NB_RISK [label="No (1–2)"];
  NB_RISK -> NB_SYS [label="Higher risk"];
  NB_RISK -> NB_RESUME [label="Lower risk"];
}}
""".strip()


# ============================================================
# ZOOM / FOCUS VIEW
# ============================================================
def render_dot_zoompan(dot: str, height: int, key: str) -> None:
    dot_js = dot.replace("\\", "\\\\").replace("`", "\\`")
    html = f"""
<!doctype html>
<html>
<head>
<meta charset="utf-8"/>
<style>
  body {{ margin:0; padding:0; font-family: Helvetica, Arial, sans-serif; }}
  .toolbar {{ display:flex; gap:8px; align-items:center; padding:10px 12px; border-bottom:1px solid #e5e7eb; background:#fafafa; position: sticky; top: 0; z-index: 5; }}
  .toolbar button {{ padding:7px 11px; border:1px solid #d1d5db; border-radius:10px; background:white; cursor:pointer; font-size:14px; }}
  .viewer {{ height:{height}px; width:100%; overflow:hidden; background:white; }}
  .stage {{ width:100%; height:100%; }}
</style>
</head>
<body>
  <div class="toolbar">
    <button id="zin-{key}">+</button><button id="zout-{key}">-</button><button id="reset-{key}">Reset</button><button id="fit-{key}">Fit</button>
  </div>
  <div class="viewer" id="viewer-{key}"><div class="stage" id="stage-{key}"></div></div>
  <script src="https://cdnjs.cloudflare.com/ajax/libs/viz.js/2.1.2/viz.js"></script>
  <script src="https://cdnjs.cloudflare.com/ajax/libs/viz.js/2.1.2/full.render.js"></script>
  <script src="https://cdn.jsdelivr.net/npm/@panzoom/panzoom@4.5.1/dist/panzoom.min.js"></script>
  <script>
    const DOT = `{dot_js}`;
    const stage = document.getElementById("stage-{key}");
    const viewer = document.getElementById("viewer-{key}");
    function fitToView(pz, svgEl) {{
      const vb = svgEl.viewBox.baseVal;
      const vw = viewer.clientWidth;
      const vh = viewer.clientHeight;
      const scale = Math.min(vw / vb.width, vh / vb.height) * 0.97;
      pz.zoom(scale, {{ animate:false }});
      pz.pan((vw - vb.width * scale) / 2, (vh - vb.height * scale) / 2, {{ animate:false }});
    }}
    async function render() {{
      const viz = new Viz();
      try {{
        const svgEl = await viz.renderSVGElement(DOT);
        svgEl.style.display = "block";
        if (!svgEl.getAttribute("viewBox")) {{
           const w = parseFloat(svgEl.getAttribute("width") || "1200");
           const h = parseFloat(svgEl.getAttribute("height") || "900");
           svgEl.setAttribute("viewBox", `0 0 ${{w}} ${{h}}`);
        }}
        stage.appendChild(svgEl);
        const panzoom = Panzoom(svgEl, {{ maxScale: 8, minScale: 0.2, contain: "outside", cursor: "grab" }});
        viewer.addEventListener("wheel", panzoom.zoomWithWheel);
        document.getElementById("zin-{key}").onclick = () => panzoom.zoomIn();
        document.getElementById("zout-{key}").onclick = () => panzoom.zoomOut();
        document.getElementById("reset-{key}").onclick = () => {{ panzoom.reset({{ animate:false }}); fitToView(panzoom, svgEl); }};
        document.getElementById("fit-{key}").onclick = () => fitToView(panzoom, svgEl);
        setTimeout(() => fitToView(panzoom, svgEl), 40);
      }} catch (err) {{ stage.innerHTML = "Error: " + err; }}
    }}
    render();
  </script>
</body>
</html>
"""
    components.html(html, height=height + 56, scrolling=False)


def focus_mode() -> None:
    qp = get_qp()
    path = qp_first(qp, "path", "main")
    st.markdown(f"## 🗺️ Pathway (Zoom/Pan) — {('Main' if path=='main' else 'After negative biopsy')}")
    if st.button("⬅️ Back to wizard"):
        set_qp({})
        st.rerun()
    if path == "nb":
        render_dot_zoompan(dot_nb(active_node_nb()), 760, "focus-nb")
    else:
        render_dot_zoompan(dot_main(active_node_main()), 760, "focus-main")


# ============================================================
# WIZARD NAV
# ============================================================
def set_step(n: int) -> None:
    st.session_state.wizard_step = n
    st.rerun()

def sidebar_tracker():
    with st.sidebar:
        st.header("Patient Summary")
        
        # 1. Demographics & Risk
        with st.container(border=True):
            st.markdown(f"**Age:** {st.session_state.age}")
            psa = current_psa()
            if psa is not None:
                st.markdown(f"**PSA:** {psa} ng/mL")
            else:
                st.markdown("**PSA:** Not entered")
            
            risks = []
            if st.session_state.black_ancestry: risks.append("Black Race")
            if st.session_state.strong_fh: risks.append("Fam Hx")
            if st.session_state.germline_mutation: risks.append("Germline")
            
            if risks:
                st.markdown(f"**Risks:** {', '.join(risks)}")
            else:
                st.markdown("**Risks:** Avg")

        # 2. Calculated Metrics (Internal)
        if st.session_state.calc_psa_density > 0 or st.session_state.calc_free_psa_pct > 0:
            with st.container(border=True):
                st.markdown("**Internal Metrics**")
                if st.session_state.calc_psa_density > 0:
                    st.write(f"PSAD: **{st.session_state.calc_psa_density:.2f}**")
                if st.session_state.calc_free_psa_pct > 0:
                    st.write(f"%Free PSA: **{st.session_state.calc_free_psa_pct:.1f}%**")

        # 3. Post-Biopsy Diagnosis
        if st.session_state.biopsy_result != "Not done":
            with st.container(border=True):
                st.markdown(f"**Biopsy:** {st.session_state.biopsy_result}")
                if st.session_state.risk_group:
                    color = "green" if "Low" in st.session_state.risk_group else "orange"
                    if "High" in st.session_state.risk_group or "Very" in st.session_state.risk_group: 
                        color = "red"
                    st.markdown(f"**Group:** :{color}[{st.session_state.risk_group}]")

        st.divider()
        
        # 4. EXTERNAL CALCULATORS
        st.markdown("### 🌐 Pre-Biopsy Risk Calcs")
        st.caption("External tools to assess cancer probability:")
        st.link_button("PBCG Risk Calculator", "https://riskcalc.org/PBCG/")
        st.link_button("Rotterdam (ERSPC)", "https://www.prostatecancer-riskcalculator.com/")
        
        st.divider()
        st.button("🔄 Reset Patient", on_click=reset_all, use_container_width=True)
        
        # 5. COPYRIGHT & FOOTER
        st.markdown("---")
        st.caption(f"© {COPYRIGHT_YEAR} {APP_AUTHOR}")
        st.caption(f"Version {APP_VERSION}")

def progress_header() -> None:
    step = int(st.session_state.wizard_step)
    titles = {
        1: "Screening",
        2: "Evaluation",
        3: "Biopsy result",
        4: "After negative biopsy",
        5: "Risk Stratification"
    }
    st.markdown(
        f"""
        <div style="display:flex;align-items:center;gap:12px;">
          <div style="font-size:34px;">🩺</div>
          <div>
            <div style="font-size:34px;font-weight:800;line-height:1.0;">Prostate Screening Navigator</div>
            <div style="color:#6b7280;margin-top:4px;">
              {APP_NAME} • v{APP_VERSION} • {APP_AUTHOR}
            </div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.info(
        "Step-by-step decision-support summary based on AUA/SUO early-detection concepts. "
        "Supports shared decision-making (SDM) and does not replace clinical judgment or local protocols."
    )

    st.markdown(f"### Step {step} of 5 — **{titles.get(step, '')}**")
    st.progress(step / 5.0)


def pathway_option(which: str) -> None:
    with st.expander("🗺️ Pathway (optional)"):
        st.caption("Highlighted node (blue) reflects where the app places the patient based on current inputs.")
        if which == "nb":
            st.graphviz_chart(dot_nb(active_node_nb()), use_container_width=True)
        else:
            st.graphviz_chart(dot_main(active_node_main()), use_container_width=True)
        zoom_url = f"?focus=1&path={which}"
        st.markdown(f"""<div style="margin-top:10px;"><a href="{zoom_url}" target="_blank" style="display:inline-block;padding:10px 12px;border:1px solid #d1d5db;border-radius:12px;text-decoration:none;">🔍 Zoom pathway (opens in new tab)</a></div>""", unsafe_allow_html=True)


# ============================================================
# STEP PAGES
# ============================================================
def page_screening() -> None:
    left, right = st.columns([1.15, 1], gap="large")
    with left:
        st.subheader("Patient & screening inputs")
        st.number_input("Age", min_value=40, max_value=90, step=1, key="age")
        st.checkbox("Life expectancy ≥ 10 years", key="life_expectancy_10y")

        st.markdown("#### Risk factors")
        c1, c2, c3 = st.columns(3)
        c1.checkbox("Black ancestry", key="black_ancestry")
        c2.checkbox("Germline (BRCA)", key="germline_mutation")
        c3.checkbox("Strong Fam Hx", key="strong_fh")

        st.markdown("#### PSA / DRE")
        st.checkbox("PSA performed", key="psa_done")
        if st.session_state.psa_done:
            st.number_input("PSA (ng/mL)", min_value=0.0, max_value=100.0, step=0.1, key="psa_value")
        st.checkbox("Abnormal / suspicious DRE", key="dre_abnormal")

        if st.session_state.dre_abnormal and not st.session_state.psa_done:
            st.warning("Abnormal DRE → **obtain/confirm PSA first**.")

    with right:
        st.subheader("Screening guidance (SDM)")
        rec, why = screening_recommendation()
        st.success(rec)
        st.caption(why)
        
        psa = current_psa()
        st.markdown("#### Quick context")
        st.write(f"- Risk tier: **{'Higher risk' if is_high_risk() else 'Average risk'}**")
        st.write(f"- Age-threshold used: **{psa_threshold(int(st.session_state.age)):.1f} ng/mL**")
        st.write(f"- Current PSA: **{'—' if psa is None else f'{psa:.2f}'}**")
        st.write(f"- Abnormal DRE: **{'Yes' if st.session_state.dre_abnormal else 'No'}**")

    pathway_option("main")
    st.divider()
    cols = st.columns([1, 1, 2])
    cols[0].button("🔄 Reset", on_click=reset_all, use_container_width=True)
    if cols[2].button("Next ➜ Evaluation", use_container_width=True):
        set_step(2)


def page_evaluation() -> None:
    st.subheader("Evaluation (what to do next if PSA/DRE raises concern)")
    left, right = st.columns([1.15, 1], gap="large")

    with left:
        st.markdown("#### Confirm PSA first")
        if not st.session_state.psa_done:
            st.info("PSA is not entered. If DRE is abnormal, obtain PSA first.")
        else:
            st.checkbox("PSA repeated to confirm elevation", key="psa_repeated")
            if st.session_state.psa_repeated:
                st.number_input("Repeat PSA (ng/mL)", min_value=0.0, max_value=100.0, step=0.1, key="psa_repeat_value")

        st.markdown("#### Advanced diagnostics (optional)")
        st.checkbox("MRI performed", key="mri_done")
        if st.session_state.mri_done:
            st.selectbox("PI-RADS", ["PI-RADS 1-2", "PI-RADS 3", "PI-RADS 4", "PI-RADS 5"], key="pirads")
        else:
            st.session_state.pirads = "No MRI"

        st.number_input("PSA density (ng/mL/cc)", min_value=0.0, max_value=2.0, step=0.01, key="psa_density")
        st.checkbox("Adjunct biomarker used", key="biomarker_done")
        if st.session_state.biomarker_done:
            st.checkbox("Biomarker suggests higher risk", key="biomarker_positive")

    with right:
        with st.expander("🧮 Clinical Tools (PSAD, %Free)", expanded=True):
            c1, c2 = st.columns(2)
            with c1:
                st.markdown("**Density Calc**")
                vol = st.number_input("Prostate Vol (cc)", 0.0, 200.0, st.session_state.prostate_vol)
                if st.button("Calculate PSAD"):
                    psa = current_psa() or 0
                    res = calculate_psa_density(psa, vol)
                    st.session_state.calc_psa_density = res
                    st.session_state.psa_density = res
                    st.success(f"Density: {res:.2f}")
            with c2:
                st.markdown("**% Free PSA Calc**")
                f_psa = st.number_input("Free PSA", 0.0, 20.0, st.session_state.psa_free)
                if st.button("Calculate %"):
                    psa = current_psa() or 0
                    res = calculate_free_psa_pct(f_psa, psa)
                    st.session_state.calc_free_psa_pct = res
                    st.success(f"% Free: {res:.1f}%")

        st.markdown("#### Next-step output")
        rec, why = evaluation_recommendation()
        st.success(rec)
        st.caption(why)
        st.markdown("**Note:** Check the Sidebar for External Risk Calculators (PBCG/Rotterdam) if considering biopsy.")

    pathway_option("main")
    st.divider()
    cols = st.columns([1, 1, 2])
    if cols[0].button("⬅️ Back", use_container_width=True): set_step(1)
    if cols[2].button("Next ➜ Biopsy result", use_container_width=True): set_step(3)


def page_biopsy_result() -> None:
    st.subheader("Biopsy result")
    st.markdown("Enter result. **Negative** → Surveillance. **Positive** → Risk Stratification.")
    st.radio("Biopsy result", options=["Not done", "Negative", "Positive"], horizontal=True, key="biopsy_result")

    pathway_option("main")
    st.divider()
    cols = st.columns([1, 1, 2])
    if cols[0].button("⬅️ Back", use_container_width=True): set_step(2)

    if st.session_state.biopsy_result == "Negative":
        if cols[2].button("Next ➜ After negative biopsy", use_container_width=True): set_step(4)
    elif st.session_state.biopsy_result == "Positive":
        if cols[2].button("Next ➜ Risk Stratification", use_container_width=True): set_step(5)
    else:
        cols[2].button("Next (disabled)", disabled=True, use_container_width=True)


def page_after_negative_biopsy() -> None:
    st.subheader("After negative biopsy")
    left, right = st.columns([1.15, 1], gap="large")
    with left:
        st.markdown("#### MRI / risk parameters")
        st.checkbox("MRI performed", key="mri_done")
        if st.session_state.mri_done:
            st.selectbox("PI-RADS", ["PI-RADS 1-2", "PI-RADS 3", "PI-RADS 4", "PI-RADS 5"], key="pirads")
        st.number_input("PSA density", min_value=0.0, max_value=2.0, step=0.01, key="psa_density")
        st.checkbox("Adjunct biomarker", key="biomarker_done")
        if st.session_state.biomarker_done: st.checkbox("Biomarker positive", key="biomarker_positive")

    with right:
        rec, why = neg_biopsy_recommendation()
        st.success(rec)
        st.caption(why)

    pathway_option("nb")
    st.divider()
    cols = st.columns([1, 1, 2])
    if cols[0].button("⬅️ Back", use_container_width=True): set_step(3)
    if cols[2].button("Finish (back to Screening)", use_container_width=True):
        st.session_state.biopsy_result = "Not done"
        set_step(1)

def page_risk_stratification():
    st.subheader("Step 5: NCCN Risk Stratification")
    st.info("Calculate the Post-Biopsy Risk Group.")
    
    c1, c2 = st.columns(2)
    with c1:
        st.selectbox("Clinical T-Stage", ["cT1c", "cT2a", "cT2b", "cT2c", "cT3a", "cT3b"], key="clinical_t")
        st.selectbox("Grade Group", [1, 2, 3, 4, 5], key="grade_group")
        st.slider("% Positive Cores", 0, 100, key="positive_cores")
        
    with c2:
        if st.button("Calculate Risk Group"):
            psa = current_psa() or 0
            risk = calculate_nccn_risk(st.session_state.clinical_t, st.session_state.grade_group, psa, st.session_state.positive_cores)
            st.session_state.risk_group = risk
            st.rerun()
            
        if st.session_state.risk_group:
            st.success(f"**Risk Group: {st.session_state.risk_group}**")
            
    st.divider()
    b_col, n_col = st.columns([1,5])
    if b_col.button("⬅ Back"): set_step(3)

# ============================================================
# MAIN ROUTER
# ============================================================
init_state()
qp = get_qp()
if qp_first(qp, "focus", "0") == "1":
    focus_mode()
    st.stop()

progress_header()
sidebar_tracker()

step = int(st.session_state.wizard_step)
if step == 1: page_screening()
elif step == 2: page_evaluation()
elif step == 3: page_biopsy_result()
elif step == 4: page_after_negative_biopsy()
elif step == 5: page_risk_stratification()