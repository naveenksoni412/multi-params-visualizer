import streamlit as st
import pandas as pd
import threading
import subprocess
import sys
import os
from datetime import datetime
import ipqr
from all_dataframes import *
from all_styles_for_df import *
from streamlit_components import (
    show_summary,
    show_meds_notes,
    show_labs,
    show_health_metrics,
    show_line_charts,
    show_health_metric_charts,
    show_param_comparison,
    show_system_radar,
    show_weekly_cbc,
    show_trend_cards,
    show_high_level_summary, # Added new function import
)
from all_dataframes import save_meds_notes_data, export_latest_labs_to_pdf # Import the save and PDF export functions

# ── Data ───────────────────────────────────────────────────────────────────────
normal_ranges        = get_labs_normal_ranges()
meds_notes_df        = get_meds_notes_df()
labs_df              = get_labs_data_df()
health_metrics_df    = get_health_metrics_df()

# column config for numeric formatting
cc_labs = {
    col: st.column_config.NumberColumn(format="%.1f")
    for col in labs_df.select_dtypes(include="number").columns
}

# styles
styles_labs           = get_styles_for_labs(labs_df, normal_ranges)
styles_health_metrics = get_styles_for_health_metrics(health_metrics_df)

# params currently out of range
params_with_god = get_params_with_god(labs_df, normal_ranges)

# summary slices (last 3 dates)
summary_meds_notes_df = meds_notes_df.loc[:, meds_notes_df.columns[-3:]]

summary_labs_df = labs_df.loc[:, labs_df.columns[-3:]].loc[params_with_god]
summary_labs_df.index = summary_labs_df.index.map(
    lambda ind: f"{ind} ({normal_ranges[ind]['min']},{normal_ranges[ind]['max']})"
)
styles_summary_labs     = get_styles_for_labs(summary_labs_df, normal_ranges)
summary_labs_styled     = summary_labs_df.style.apply(lambda df: styles_summary_labs, axis=None)

summary_hm_df = health_metrics_df.loc[
    :,
    [health_metrics_df.columns[0],
     health_metrics_df.columns[-3],
     health_metrics_df.columns[-2],
     health_metrics_df.columns[-1]],
]
styles_hm_summary     = get_styles_for_health_metrics(summary_hm_df)
summary_hm_styled     = summary_hm_df.style.apply(lambda df: styles_hm_summary, axis=None)

# ── Streamlit config ───────────────────────────────────────────────────────────
pd.options.display.float_format = "{:.1f}".format
st.set_page_config(layout="wide", page_title="Health Tracker ❤️", page_icon="❤️")

st.title("Health Tracker ❤️  Waheguru")

threading.Thread(target=ipqr.showqr).start()

# ── Navigation sidebar ─────────────────────────────────────────────────────────
with st.sidebar:
    st.header("Navigation")
    section = st.radio(
        "Jump to:",
        [
            "📋 Summary",
            "📈 High Level Summary", # Added new navigation item
            "🏥 System Overview",
            "📊 Trend Cards",
            "💊 Medications & Notes",
            "🔬 Lab Parameters",
            "🩸 CBC Recent Trend",
            "📈 Lab Charts",
            "🔍 Parameter Comparison",
            "📏 Health Metrics",
            "📈 Health Metric Charts",
        ],
    )
    st.markdown("---")

    # ── Refresh UI button ──────────────────────────────────────────────────────
    if st.button("🔄 Refresh UI", use_container_width=True, help="Reload all data from the CSV/JSON files"):
        st.cache_data.clear()
        st.rerun()

    # ── Fetch MyChart button ───────────────────────────────────────────────────
    _script_dir = os.path.dirname(os.path.abspath(__file__))
    _fetch_script = os.path.join(_script_dir, "fetch_mychart.py")
    _chrome_profile = os.path.expanduser("~/.config/mychart-automation-profile")

    if st.button("📥 Fetch MyChart", use_container_width=True, help="Open browser to download latest lab results"):
        # Try to launch in a visible terminal so user can interact (login, ENTER, etc.)
        cmd = [
            sys.executable, _fetch_script,
            "--portal", "https://mychart.childrens.com",
            "--document-center",
            "--auto-extract",
            "--use-profile", _chrome_profile,
        ]
        launched = False
        for term in [
            ["gnome-terminal", "--", "bash", "-c", " ".join(f'"{c}"' for c in cmd) + "; exec bash"],
            ["xterm", "-e", " ".join(f'"{c}"' for c in cmd)],
            ["konsole", "-e", " ".join(f'"{c}"' for c in cmd)],
        ]:
            try:
                subprocess.Popen(term, cwd=_script_dir)
                st.sidebar.success("✅ Fetch launched in a new terminal window!")
                launched = True
                break
            except FileNotFoundError:
                continue
        if not launched:
            st.sidebar.error("Could not find a terminal emulator (gnome-terminal / xterm / konsole). Run `fetch_mychart.py` manually from your terminal.")

    # ── Export to PDF button ───────────────────────────────────────────────────
    if st.button("📄 Export to PDF", use_container_width=True, help="Export latest lab parameters to PDF"):
        try:
            # Generate timestamped filename
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            pdf_filename = f"lab_report_{timestamp}.pdf"
            pdf_path = os.path.join(_script_dir, pdf_filename)
            
            # Generate PDF
            export_latest_labs_to_pdf(pdf_path)
            
            st.sidebar.success(f"✅ PDF exported successfully!")
            st.sidebar.info(f"Saved as: {pdf_filename}")
            
            # Provide download button
            with open(pdf_path, "rb") as pdf_file:
                st.sidebar.download_button(
                    label="⬇️ Download PDF",
                    data=pdf_file.read(),
                    file_name=pdf_filename,
                    mime="application/pdf",
                    use_container_width=True
                )
        except Exception as e:
            st.sidebar.error(f"❌ Failed to export PDF: {str(e)}")

# ── Sections ───────────────────────────────────────────────────────────────────
if section == "📋 Summary":
    show_summary(summary_labs_styled, summary_hm_styled, summary_meds_notes_df, cc_labs)

elif section == "📈 High Level Summary": # Added new section handler
    show_high_level_summary(labs_df, normal_ranges)

elif section == "🏥 System Overview":
    show_system_radar(labs_df, normal_ranges)

elif section == "📊 Trend Cards":
    show_trend_cards(labs_df, params_with_god, normal_ranges)

elif section == "💊 Medications & Notes":
    show_meds_notes(meds_notes_df, save_meds_notes_data) # Pass the save function

elif section == "🔬 Lab Parameters":
    show_labs(labs_df, styles_labs, params_with_god, cc_labs)

elif section == "🩸 CBC Recent Trend":
    show_weekly_cbc(labs_df, normal_ranges)

elif section == "📈 Lab Charts":
    show_line_charts(labs_df, params_with_god, normal_ranges)

elif section == "🔍 Parameter Comparison":
    show_param_comparison(labs_df, normal_ranges)

elif section == "📏 Health Metrics":
    show_health_metrics(health_metrics_df, styles_health_metrics)

elif section == "📈 Health Metric Charts":
    show_health_metric_charts(health_metrics_df)