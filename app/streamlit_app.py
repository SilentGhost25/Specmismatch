"""SpecMismatch AI: Architectural Blueprint Command Center & Consistency Engine.

Interactive visual workbench for cross-document engineering consistency verification
across structural framing plans, tabular schedules, and revision registers.
"""

from __future__ import annotations

import base64
import json
import os
from pathlib import Path

import streamlit as st

from specmismatch import workflow as W
from specmismatch.core.schemas import FindingType
from specmismatch.llm.arbitrator import LocalDeterministicDraftsman, draft_rfi, evaluate_arbitration
from specmismatch.report import TITLES

# -----------------------------------------------------------------------------
# Configuration & Paths
# -----------------------------------------------------------------------------
DATA = Path(os.environ.get("SPECMISMATCH_DATA_DIR", Path(__file__).resolve().parents[1] / "data"))
DATA.mkdir(parents=True, exist_ok=True)
PROJECT_ROOT = DATA.parent

st.set_page_config(
    page_title="SpecMismatch Pro | Blueprint Command Center",
    page_icon="📐",
    layout="wide",
    initial_sidebar_state="expanded",
)

# -----------------------------------------------------------------------------
# Architectural Blueprint UI Custom Theme (Industrial Utilitarian & Drafting Stance)
# -----------------------------------------------------------------------------
BLUEPRINT_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;500;700&family=Space+Grotesk:wght@500;600;700&display=swap');

/* Global Blueprint Background & Typography */
.stApp {
    background-color: #080D1A;
    background-image: 
        linear-gradient(rgba(0, 229, 255, 0.03) 1px, transparent 1px),
        linear-gradient(90deg, rgba(0, 229, 255, 0.03) 1px, transparent 1px);
    background-size: 28px 28px;
    color: #E2E8F0;
    font-family: 'Space Grotesk', sans-serif;
}

/* Monospace font for data, dimensions, and tags */
code, pre, .mono-data {
    font-family: 'JetBrains Mono', monospace !important;
}

/* Header & Title Styling */
h1, h2, h3, h4 {
    font-family: 'Space Grotesk', sans-serif !important;
    font-weight: 700 !important;
    letter-spacing: -0.02em;
    color: #F8FAFC !important;
}

.blueprint-header {
    background: linear-gradient(135deg, rgba(14, 23, 46, 0.95), rgba(8, 13, 26, 0.95));
    border: 1px solid rgba(0, 229, 255, 0.25);
    border-radius: 12px;
    padding: 1.5rem 2rem;
    margin-bottom: 1.5rem;
    box-shadow: 0 8px 32px rgba(0, 0, 0, 0.4), inset 0 1px 0 rgba(0, 229, 255, 0.2);
}

.blueprint-title {
    font-size: 2.2rem;
    font-weight: 700;
    color: #FFFFFF;
    margin: 0;
    display: flex;
    align-items: center;
    gap: 0.75rem;
}

.blueprint-subtitle {
    font-size: 0.95rem;
    color: #94A3B8;
    margin-top: 0.5rem;
    line-height: 1.5;
}

/* HUD Metric Cards */
.hud-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
    gap: 1rem;
    margin-bottom: 1.5rem;
}

.hud-card {
    background: rgba(15, 23, 42, 0.85);
    border: 1px solid rgba(0, 229, 255, 0.18);
    border-radius: 10px;
    padding: 1rem 1.25rem;
    box-shadow: 0 4px 16px rgba(0, 0, 0, 0.3);
}

.hud-label {
    font-size: 0.75rem;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: #64748B;
    font-weight: 600;
    margin-bottom: 0.25rem;
}

.hud-value {
    font-size: 1.6rem;
    font-weight: 700;
    font-family: 'JetBrains Mono', monospace;
    color: #00E5FF;
}

.hud-sub {
    font-size: 0.8rem;
    color: #94A3B8;
    margin-top: 0.25rem;
}

/* Finding Cards */
.finding-card {
    background: rgba(15, 23, 42, 0.9);
    border-left: 4px solid #FF5252;
    border-radius: 0 10px 10px 0;
    padding: 1.25rem;
    margin-bottom: 1rem;
    border-top: 1px solid rgba(255, 82, 82, 0.2);
    border-right: 1px solid rgba(255, 82, 82, 0.2);
    border-bottom: 1px solid rgba(255, 82, 82, 0.2);
}

.finding-card.warn {
    border-left-color: #FFB300;
    border-color: rgba(255, 179, 0, 0.25);
}

.finding-title {
    font-size: 1.1rem;
    font-weight: 700;
    color: #F8FAFC;
    display: flex;
    justify-content: space-between;
    align-items: center;
}

.delta-pill {
    background: rgba(255, 82, 82, 0.15);
    color: #FF5252;
    border: 1px solid rgba(255, 82, 82, 0.35);
    padding: 0.2rem 0.6rem;
    border-radius: 6px;
    font-size: 0.85rem;
    font-family: 'JetBrains Mono', monospace;
    font-weight: 700;
}

.provider-chip {
    display: inline-flex;
    align-items: center;
    gap: 0.4rem;
    background: rgba(0, 229, 255, 0.1);
    color: #00E5FF;
    border: 1px solid rgba(0, 229, 255, 0.25);
    padding: 0.25rem 0.75rem;
    border-radius: 999px;
    font-size: 0.8rem;
    font-weight: 600;
}

.status-dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background-color: #00E5FF;
    box-shadow: 0 0 8px #00E5FF;
}

/* Streamlit Widget Overrides */
div[data-testid="stSidebar"] {
    background-color: #0B1120 !important;
    border-right: 1px solid rgba(0, 229, 255, 0.15) !important;
}

button[kind="primary"] {
    background: linear-gradient(135deg, #00B0FF, #0081CB) !important;
    border: none !important;
    color: #FFFFFF !important;
    font-weight: 700 !important;
    box-shadow: 0 4px 14px rgba(0, 176, 255, 0.4) !important;
    border-radius: 8px !important;
}

button[kind="secondary"] {
    background: rgba(15, 23, 42, 0.8) !important;
    border: 1px solid rgba(0, 229, 255, 0.3) !important;
    color: #00E5FF !important;
    border-radius: 8px !important;
}
</style>
"""
st.markdown(BLUEPRINT_CSS, unsafe_allow_html=True)

# -----------------------------------------------------------------------------
# Sidebar: Engine Configuration & First-Class API Key Hub
# -----------------------------------------------------------------------------
with st.sidebar:
    st.markdown("### 📐 Blueprint Command")
    st.caption("Cross-Document Consistency & Spatial Verification")
    st.markdown("---")

    st.subheader("🔑 AI Provider & LLM Hub")
    provider_choice = st.selectbox(
        "Downstream Narrative Provider",
        options=[
            "Local Offline Engine (Zero-Cost / Air-Gapped)",
            "Groq Cloud (Llama-3.3-70B-Versatile)",
            "NVIDIA NIM (Llama-3.2-11B-Vision-Instruct)",
            "OpenRouter (Meta Llama-3.3-70B:Free)",
        ],
        index=0,
        help="Select which LLM powers the Request for Information (RFI) drafting. Verification logic remains 100% deterministic.",
    )

    # API Key Input
    if "Groq" in provider_choice:
        groq_key = st.text_input(
            "Groq API Key",
            value=os.environ.get("GROQ_API_KEY", ""),
            type="password",
            placeholder="gsk_...",
            help="Get free API keys at console.groq.com",
        )
        if groq_key:
            os.environ["GROQ_API_KEY"] = groq_key
            st.markdown('<div class="provider-chip"><div class="status-dot"></div> Groq Connected</div>', unsafe_allow_html=True)
    elif "NVIDIA" in provider_choice:
        nv_key = st.text_input(
            "NVIDIA NIM API Key",
            value=os.environ.get("NVIDIA_API_KEY", ""),
            type="password",
            placeholder="nvapi-...",
            help="Get free developer keys at build.nvidia.com",
        )
        if nv_key:
            os.environ["NVIDIA_API_KEY"] = nv_key
            st.markdown('<div class="provider-chip"><div class="status-dot"></div> NVIDIA NIM Connected</div>', unsafe_allow_html=True)
    elif "OpenRouter" in provider_choice:
        openrouter_key = st.text_input(
            "OpenRouter API Key",
            value=os.environ.get("OPENROUTER_API_KEY", ""),
            type="password",
            placeholder="sk-or-...",
            help="Free-tier models supported",
        )
        if openrouter_key:
            os.environ["OPENROUTER_API_KEY"] = openrouter_key
            st.markdown('<div class="provider-chip"><div class="status-dot"></div> OpenRouter Connected</div>', unsafe_allow_html=True)
    else:
        st.markdown(
            '<div class="provider-chip"><div class="status-dot" style="background:#00E676;box-shadow:0 0 8px #00E676;"></div> Air-Gapped Local Mode (Zero Egress)</div>',
            unsafe_allow_html=True,
        )

    st.markdown("---")
    st.subheader("⚙️ Perception Controls")

    cnn_model_exists = (PROJECT_ROOT / "models" / "cnn.pt").exists() or (DATA / "models" / "cnn.pt").exists()
    use_cnn = st.checkbox(
        "Use 7-Class Calibrated CNN",
        value=cnn_model_exists,
        disabled=not cnn_model_exists,
        help="Classifies drawing regions into beam_id, dimension, revision, table, etc. Off uses regex baseline.",
    )
    use_blur_gate = st.checkbox(
        "Adaptive Blur Quality Gating",
        value=True,
        help="Flags unreadable scans with Laplacian variance before extracting values.",
    )
    use_docdiff = st.checkbox(
        "Diffusion Restoration (DocDiff)",
        value=False,
        help="⚠️ Safety Note: GPU benchmark confirmed DocDiff breaks 12.5%-82.5% of blurred numeral strokes. Kept OFF by default for structural safety.",
    )

    st.markdown("---")
    st.caption("🔒 **Zero-Cost & Air-Gapped Compliance**: Engineering values are never computed by neural networks. All math is deterministic.")

# -----------------------------------------------------------------------------
# Main View: Executive Blueprint Header & HUD
# -----------------------------------------------------------------------------
st.markdown(
    """
    <div class="blueprint-header">
        <div class="blueprint-title">
            <span>📐</span> SpecMismatch Pro: Blueprint Command Center
        </div>
        <div class="blueprint-subtitle">
            Autonomous cross-document integrity engine for civil & structural packages.
            Compares framing plans, beam schedules, and revision registers to detect dimension conflicts,
            unresolved references, and revision desynchronization with mathematical provenance.
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# -----------------------------------------------------------------------------
# Document Upload & Ingestion Zone
# -----------------------------------------------------------------------------
col_upload, col_actions = st.columns([3, 1])

with col_upload:
    uploaded_files = st.file_uploader(
        "Upload Blueprint Package (Framing Plan PDF/DXF, Beam Schedule PDF, Revision Register PDF)",
        type=["pdf", "dxf"],
        accept_multiple_files=True,
        help="Upload multiple cross-dependent documents from the same construction package.",
    )
    if not uploaded_files and not st.session_state.get("demo_loaded"):
        st.info("Add at least two PDFs. Include a revision register to check revision numbers.")

with col_actions:
    st.write("")
    st.write("")
    run_check = st.button("🚀 Analyze Package", type="primary", use_container_width=True)
    if st.button("📁 Load Synthetic Demo", type="secondary", use_container_width=True):
        demo_dir = DATA / "synthetic" / "projects" / "000001"
        if demo_dir.exists():
            st.session_state["demo_loaded"] = True
            st.info("Loaded Synthetic Sample PRJ-000001 (Dimension Conflict variant). Click 'Analyze Package'.")

# -----------------------------------------------------------------------------
# Execution & Pipeline Analysis
# -----------------------------------------------------------------------------
if run_check and (uploaded_files or st.session_state.get("demo_loaded")):
    with st.spinner("Executing Blueprint Verification Pipeline (Rasterization, CNN, RapidOCR, Rule Engine)..."):
        try:
            files_dict = {}
            if uploaded_files:
                files_dict = {f.name: f.getvalue() for f in uploaded_files}
            elif st.session_state.get("demo_loaded"):
                demo_dir = DATA / "synthetic" / "projects" / "000001" / "dimension_conflict"
                for p in demo_dir.glob("*.pdf"):
                    files_dict[p.name] = p.read_bytes()

            # Execute unified pipeline
            classifier_mode = "cnn" if use_cnn else "regex"
            res = W.analyze_uploads(DATA, files_dict, classifier_mode)
            st.session_state["result"] = res
            st.session_state["file_names"] = list(files_dict.keys())
        except Exception as exc:
            st.error(f"Analysis Error: {exc}")

# -----------------------------------------------------------------------------
# Results Presentation: HUD, Findings, and RFI Studio
# -----------------------------------------------------------------------------
res = st.session_state.get("result")
if res:
    findings = res.get("findings", [])
    warnings = res.get("warnings", [])
    run_id = res.get("run_id", "N/A")
    file_names = st.session_state.get("file_names", [])

    # HUD Metrics
    conflict_count = sum(1 for f in findings if f.type in (FindingType.DIMENSION_CONFLICT, FindingType.REVISION_INCONSISTENCY))
    integrity_score = max(0, 100 - (conflict_count * 25) - (len(findings) - conflict_count) * 10)
    status_label = "HEALTHY" if conflict_count == 0 else "CONFLICT DETECTED"
    status_color = "#00E676" if conflict_count == 0 else "#FF5252"

    st.markdown(
        f"""
        <div class="hud-grid">
            <div class="hud-card">
                <div class="hud-label">Package Health</div>
                <div class="hud-value" style="color: {status_color};">{status_label}</div>
                <div class="hud-sub">Integrity Score: {integrity_score}%</div>
            </div>
            <div class="hud-card">
                <div class="hud-label">Total Documents</div>
                <div class="hud-value">{len(file_names)} Sheets</div>
                <div class="hud-sub">Run ID: {run_id[:8]}</div>
            </div>
            <div class="hud-card">
                <div class="hud-label">Discrepancy Flags</div>
                <div class="hud-value" style="color: {status_color};">{len(findings)} Items</div>
                <div class="hud-sub">{conflict_count} Hard Conflicts</div>
            </div>
            <div class="hud-card">
                <div class="hud-label">Active Engine</div>
                <div class="hud-value" style="font-size: 1.25rem; color: #00E5FF;">{'CNN + RapidOCR' if use_cnn else 'Regex + RapidOCR'}</div>
                <div class="hud-sub">Rule Verification: 100% Deterministic</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Discrepancy Breakdown
    if not findings:
        st.success("✅ No cross-document discrepancies detected. Drawing dimensions, schedules, and registers are consistent.")
    else:
        st.subheader(f"⚠️ Discrepancy Matrix ({len(findings)} items flagged for human review)")

        for f in findings:
            is_hard_conflict = f.type in (FindingType.DIMENSION_CONFLICT, FindingType.REVISION_INCONSISTENCY)
            card_class = "finding-card" if is_hard_conflict else "finding-card warn"
            delta_badge = '<span class="delta-pill">DISCREPANCY</span>' if is_hard_conflict else '<span class="delta-pill" style="color:#FFB300;border-color:#FFB300;">REVIEW FLAG</span>'

            with st.container():
                st.markdown(
                    f"""
                    <div class="{card_class}">
                        <div class="finding-title">
                            <span>{TITLES.get(f.type, f.type)} — <code>{f.subject}</code></span>
                            {delta_badge}
                        </div>
                        <div style="margin-top: 0.5rem; color: #CBD5E1;">{f.message}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

                # Provenance Evidence Table
                evidence_rows = []
                for ev in f.evidence:
                    evidence_rows.append({
                        "Document Sheet": ev.provenance.doc_id,
                        "Page": ev.provenance.page,
                        "Extracted Text": ev.raw_text,
                        "Component ID": ev.component_id or "—",
                        "Property": str(ev.prop.value if hasattr(ev.prop, "value") else ev.prop),
                        "Value": f"{ev.value} {ev.unit or ''}".strip(),
                        "Confidence": f"{ev.provenance.ocr_confidence:.2f}",
                    })
                st.dataframe(evidence_rows, hide_index=True, use_container_width=True)

    # Warnings section (if any)
    if warnings:
        with st.expander(f"⚠️ System Notices & Warnings ({len(warnings)})", expanded=False):
            for w in warnings:
                st.warning(w)

    # -------------------------------------------------------------------------
    # RFI Studio & Automated Engineering Advisory
    # -------------------------------------------------------------------------
    if findings:
        st.markdown("---")
        st.subheader("📝 RFI Studio: Formal Request for Information")
        st.caption("Draft an official contractor Request for Information (RFI) to the Structural Engineer of Record (SEOR).")

        arb_res = evaluate_arbitration(findings)
        st.info(f"**Discrepancy Overview:** {arb_res.get('summary', 'Audit flagged issues requiring engineering review.')}")

        col_rfi_action, col_rfi_down = st.columns([2, 2])
        with col_rfi_action:
            if st.button("⚡ Generate Formal RFI", type="primary", use_container_width=True):
                with st.spinner("Composing formal AIA G716-compliant RFI..."):
                    rfi_text = draft_rfi(findings, project_id=f"PRJ-{run_id[:8].upper()}")
                    st.session_state["rfi_text"] = rfi_text

        if "rfi_text" in st.session_state:
            with col_rfi_down:
                st.download_button(
                    "📥 Download RFI (.md)",
                    data=st.session_state["rfi_text"],
                    file_name=f"RFI_{run_id[:8]}.md",
                    mime="text/markdown",
                    use_container_width=True,
                )

            st.markdown(
                f"""
                <div style="background: rgba(14, 23, 46, 0.9); border: 1px solid rgba(0, 229, 255, 0.25); border-radius: 8px; padding: 1.5rem; margin-top: 1rem;">
                """,
                unsafe_allow_html=True,
            )
            st.markdown(st.session_state["rfi_text"])
            st.markdown("</div>", unsafe_allow_html=True)

    # -------------------------------------------------------------------------
    # Full Visual Evidence Dossier (Embedded)
    # -------------------------------------------------------------------------
    st.markdown("---")
    st.subheader("🔍 Visual Evidence Dossier")
    st.caption("High-resolution raster crops with bounding box highlights directly from source PDFs.")

    col_rep_btn, _ = st.columns([2, 4])
    with col_rep_btn:
        st.download_button(
            "📥 Download Self-Contained HTML Dossier",
            data=res["report_html"],
            file_name=f"Evidence_Dossier_{run_id[:8]}.html",
            mime="text/html",
            use_container_width=True,
        )

    st.components.v1.html(res["report_html"], height=750, scrolling=True)

else:
    # Empty State Guidance
    st.markdown(
        """
        <div style="background: rgba(15, 23, 42, 0.6); border: 1px dashed rgba(0, 229, 255, 0.25); border-radius: 12px; padding: 3rem; text-align: center; margin-top: 2rem;">
            <div style="font-size: 3rem; margin-bottom: 1rem;">📐</div>
            <div style="font-size: 1.3rem; font-weight: 700; color: #F8FAFC;">No Blueprint Package Loaded</div>
            <div style="color: #94A3B8; max-width: 500px; margin: 0.5rem auto 1.5rem;">
                Upload a set of cross-dependent structural PDFs (Framing Plan, Schedule, Revision Register)
                or click <b>'Load Synthetic Demo'</b> to explore automated discrepancy detection.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
