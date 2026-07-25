import streamlit as st
import pandas as pd
import numpy as np
import altair as alt
import json


# ── Parameter groupings ────────────────────────────────────────────────────────
PARAM_GROUPS = {
    "🫀 Muscle / CK": ["Total CK", "High-Sensitivity Troponin I", "BNP"],
    "🩸 Blood Count": ["Hgb", "Hematocrit", "RBC", "WBC", "Platelet", "RDW", "MCV", "MCH", "MCHC", "MPV", "ANC"],
    "🧬 Iron / Anemia": ["Iron", "Ferritin", "TIBC", "Unsaturated Iron Binding Capacity",
                         "Anisocytosis", "Hypochromia", "Microcytes", "Ovalocytes",
                         "Schistocytes", "Target Cells", "Tear Drop Cells", "Polychromasia",
                         "Hgb A %", "Hgb A2 %", "Hgb F %"],
    "🫁 Liver": ["ALT", "AST", "Alkaline Phosphatase", "GGT", "Total Bilirubin",
                 "Bilirubin, Direct", "Albumin", "Total Protein", "GGT"],
    "🫘 Kidney": ["Creatinine", "BUN, Bld", "Cystatin C"],
    "⚡ Electrolytes": ["Sodium", "Potassium", "Chloride", "CO2", "Calcium",
                        "Calcium, Ion", "Magnesium", "Phosphorus", "Anion Gap"],
    "🛡️ Immunity": ["Lymphocytes", "Lymphocytes, Absolute", "Neutrophils", "Neutrophils, Absolute",
                    "Monocytes", "Monocytes, Absolute", "Eosinophils", "Eosinophils, Absolute",
                    "Basophils", "Basophils, Absolute", "Bands", "Auto IG%",
                    "C3 Complement", "C4 Complement", "Reticulocytes"],
    "🦋 Thyroid": ["T4", "TSH, High Sensitivity"],
    "🍬 Metabolic": ["Glucose Random", "Hemoglobin A1C", "Lipase"],
    "🩺 Coagulation": ["Protime", "PTT", "INR"],
    "💊 Vitamins": ["Vit D, 25-Hydroxy"],
}

HEALTH_METRIC_LABELS = {
    "tts": "Toe-To-Seat (sec)",
    "toe_walking_per_day_perc": "Toe Walking %",
    "6mwt_metres": "6-Min Walk (m)",
    "falls_per_week": "Falls/Week",
    "calf_tight_perc": "Calf Tightness %",
    "immunity_in_general_perc": "Immunity %",
    "weight_kg": "Weight (kg)",
    "height_cm": "Height (cm)",
    "illogical_cries_per_day": "Illogical Cries/Day",
    "fresh_perc": "Freshness %",
    "jumps_perc": "Jumps %",
}

BETTER_WHEN_INCREASES = {"6mwt_metres", "immunity_in_general_perc", "fresh_perc", "jumps_perc"}


# ── Helpers ────────────────────────────────────────────────────────────────────

def _sparkline_svg(values, width=80, height=28, color="#4caf50"):
    """Return a tiny inline SVG sparkline string."""
    vals = [v for v in values if v is not None and not (isinstance(v, float) and np.isnan(v))]
    if len(vals) < 2:
        return ""
    mn, mx = min(vals), max(vals)
    rng = mx - mn or 1
    pts = []
    for i, v in enumerate(vals):
        x = i / (len(vals) - 1) * width
        y = height - (v - mn) / rng * height
        pts.append(f"{x:.1f},{y:.1f}")
    return (f'<svg width="{width}" height="{height}" xmlns="http://www.w3.org/2000/svg">'
            f'<polyline points="{" ".join(pts)}" fill="none" stroke="{color}" stroke-width="2"/>'
            f'</svg>')


def _trend_arrow(values):
    vals = [v for v in values if v is not None and not (isinstance(v, float) and np.isnan(v))]
    if len(vals) < 2:
        return "─"
    delta = vals[-1] - vals[-2]
    if delta > 0:
        return "▲"
    elif delta < 0:
        return "▼"
    return "─"


def _pct_change(values):
    vals = [v for v in values if v is not None and not (isinstance(v, float) and np.isnan(v))]
    if len(vals) < 2 or vals[-2] == 0:
        return None
    return (vals[-1] - vals[-2]) / abs(vals[-2]) * 100


def _out_of_range(val, min_v, max_v):
    if val is None or (isinstance(val, float) and np.isnan(val)):
        return False
    return val < min_v or val > max_v

def _is_always_in_range(param_series, param_name, normal_ranges):
    """Checks if a parameter has always been within its normal range."""
    if param_name not in normal_ranges:
        return False # Cannot determine range if not in normal_ranges
    
    mn = normal_ranges[param_name].get("min")
    mx = normal_ranges[param_name].get("max")

    # If min/max are not defined, we can't check range, so consider it not "always in range"
    if mn is None or mx is None:
        return False 

    for val in param_series.dropna():
        if not (mn <= val <= mx):
            return False
    return True

# ── 1. Summary panel ──────────────────────────────────────────────────────────

def show_summary(labs_df, health_metrics_df, meds_df, cc_labs):
    st.subheader("📋 Quick Summary — Last 3 Records")
    col1, col2, col3 = st.columns([1.2, 1.5, 1.3])
    with col1:
        st.markdown("**Notes & Medications**")
        st.dataframe(meds_df, use_container_width=True)
    with col2:
        st.markdown("**⚠️ Out-of-Range Lab Parameters**")
        st.dataframe(labs_df, column_config=cc_labs, use_container_width=True)
    with col3:
        st.markdown("**Health Metrics**")
        st.dataframe(health_metrics_df, use_container_width=True)


# ── 2. Meds & notes ───────────────────────────────────────────────────────────

def show_meds_notes(meds_notes_df, save_callback):
    st.subheader("💊 Medications and Notes")
    st.markdown("Edit the table below. Changes are saved when you click 'Save Changes'.")

    # Use st.data_editor for editable DataFrame
    edited_df = st.data_editor(
        meds_notes_df,
        column_config={
            "Date": st.column_config.DateColumn(
                "Date",
                min_value=pd.to_datetime("2023-01-01"),
                max_value=pd.to_datetime("2030-12-31"), # Increased max_value here
                format="MM/DD/YYYY",
                step=1,
            ),
            "Notes": st.column_config.TextColumn(
                "Notes",
                help="Notes for this date",
                default="",
                max_chars=200,
            ),
            "Medications": st.column_config.TextColumn(
                "Medications",
                help="Comma-separated list of medications",
                default="",
                max_chars=500,
            ),
        },
        num_rows="dynamic", # Allows adding/deleting rows
        use_container_width=True,
        key="meds_notes_editor"
    )

    if st.button("Save Changes"):
        try:
            # Validate dates before saving
            # The 'Date' column is already datetime objects due to all_dataframes.py changes
            # and st.column_config.DateColumn handles input validation.
            # We just need to convert back to string for saving to JSON.
            
            # Create a copy to avoid SettingWithCopyWarning
            df_to_save = edited_df.copy()
            df_to_save['Date'] = df_to_save['Date'].dt.strftime("%m/%d/%Y")
            
            save_callback(df_to_save)
            st.success("Changes saved successfully!")
            st.rerun() # Rerun to reload data and reflect changes
        except Exception as e:
            st.error(f"Error saving changes: {e}")


# ── 3. Labs — grouped ─────────────────────────────────────────────────────────

def show_labs(labs_df, styles_labs, params_with_god, cc_labs):
    st.subheader("🔬 Medical Parameters")

    # Build reverse-lookup: param → group
    param_to_group = {}
    for grp, members in PARAM_GROUPS.items():
        for m in members:
            param_to_group[m] = grp

    all_params = labs_df.index.tolist()
    grouped = {}
    ungrouped = []
    for p in all_params:
        g = param_to_group.get(p, None)
        if g:
            grouped.setdefault(g, []).append(p)
        else:
            ungrouped.append(p)

    def _styled_df(subset, styles_labs):
        """
        Apply pre-computed style strings to a subset DataFrame.
        Ensures the 'Parameter' column is added to the data and
        that styles are correctly aligned.
        """
        # 1. Prepare the data DataFrame with 'Parameter' column
        data_to_display = subset.reset_index()
        data_to_display = data_to_display.rename(columns={'index': 'Parameter'})

        # 2. Extract relevant styles for the original data columns
        #    This DataFrame `subset_styles_data_cols` has parameter names as index
        #    and date columns as columns, with CSS strings as values.
        subset_styles_data_cols = styles_labs.loc[subset.index, subset.columns]

        # 3. Create a new DataFrame for styles that matches the shape and columns of `data_to_display`.
        #    Initialize all cells with empty strings.
        styles_for_styler = pd.DataFrame('', index=data_to_display.index, columns=data_to_display.columns)

        # 4. Assign the actual CSS styles to the corresponding data columns in `styles_for_styler`.
        #    We need to ensure alignment by column name.
        for col in subset_styles_data_cols.columns:
            if col in styles_for_styler.columns:
                styles_for_styler[col] = subset_styles_data_cols[col].values

        # 5. Apply these pre-computed styles to the data_to_display DataFrame.
        #    The `apply` method with `axis=None` expects a function that takes
        #    the data DataFrame and returns a style DataFrame of the same shape.
        return data_to_display.style.apply(lambda x: styles_for_styler, axis=None)

    # Show each group in its own expander; abnormal ones start expanded
    for grp_name, grp_params in PARAM_GROUPS.items():
        present = [p for p in grp_params if p in labs_df.index] # Corrected typo here
        if not present:
            continue
        has_abnormal = any(p in params_with_god for p in present)
        label = f"{grp_name}{'  ⚠️' if has_abnormal else ''}"
        with st.expander(label, expanded=has_abnormal):
            good    = [p for p in present if p not in params_with_god]
            bad     = [p for p in present if p in params_with_god]
            ordered = good + bad
            subset  = labs_df.loc[ordered]
            inp     = _styled_df(subset, styles_labs)
            cc_labs_with_pin = {
                **cc_labs,
                "Parameter": st.column_config.TextColumn("Parameter", pinned=True),
            }
            st.dataframe(inp, column_config=cc_labs_with_pin, use_container_width=True)

    if ungrouped:
        with st.expander("🗂 Other", expanded=False):
            subset = labs_df.loc[ungrouped]
            inp    = _styled_df(subset, styles_labs)
            cc_labs_with_pin = {
                **cc_labs,
                "Parameter": st.column_config.TextColumn("Parameter", pinned=True),
            }
            st.dataframe(inp, column_config=cc_labs_with_pin, use_container_width=True)


# ── 4. Health metrics ─────────────────────────────────────────────────────────

def show_health_metrics(health_metrics_df, styles_health_metrics):
    with st.expander("📏 Other Health Parameters", expanded=True):
        cc = {
            col: st.column_config.NumberColumn(format="%.1f")
            for col in health_metrics_df.select_dtypes(include="number").columns
        }
        st.dataframe(
            health_metrics_df.style.apply(lambda df: styles_health_metrics, axis=None),
            use_container_width=True,
            column_config=cc,
        )


# ── 5. Trend cards ────────────────────────────────────────────────────────────

def show_trend_cards(labs_df, params_with_god, normal_ranges):
    """Mini dashboard cards for out-of-range params."""
    st.subheader("📊 Out-of-Range Parameter Trend Cards")
    if not params_with_god:
        st.success("All tracked parameters are currently within normal range! 🎉")
        return

    cols = st.columns(min(len(params_with_god), 3))
    for i, param in enumerate(params_with_god):
        col = cols[i % 3]
        vals = labs_df.loc[param].tolist()
        dates = labs_df.columns.tolist()
        latest = vals[-1]
        mn = normal_ranges[param]["min"]
        mx = normal_ranges[param]["max"]
        unit = normal_ranges[param].get("unit", "")
        arrow = _trend_arrow(vals)
        pct = _pct_change(vals)
        pct_str = f"{pct:+.1f}%" if pct is not None else ""
        arrow_color = "#e53935" if arrow == "▲" and latest > mx else \
                      "#e53935" if arrow == "▼" and latest < mn else "#43a047"

        with col:
            st.markdown(f"""
<div style="border:1px solid #ddd; border-radius:8px; padding:12px; margin-bottom:10px; background:#fafafa;">
  <div style="font-size:0.8rem; color:#666; font-weight:600;">{param}</div>
  <div style="font-size:1.6rem; font-weight:700; color:#333;">{latest:.1f} <span style="font-size:0.8rem;color:#888;">{unit}</span></div>
  <div style="font-size:1.2rem; color:{arrow_color};">{arrow} <span style="font-size:0.8rem;">{pct_str}</span></div>
  <div style="font-size:0.75rem; color:#999;">Normal: {mn} – {mx}</div>
</div>
""", unsafe_allow_html=True)


# ── 6. Line charts — enhanced ─────────────────────────────────────────────────

def show_line_charts(labs_df, params_with_god, normal_ranges):
    st.subheader("📈 Trend Charts — Out-of-Range Parameters")
    if not params_with_god:
        st.info("No out-of-range parameters to chart.")
        return

    df_plot = labs_df.copy()
    df_plot.columns = pd.to_datetime(df_plot.columns, format="%m/%d/%Y")
    df_plot.columns = df_plot.columns.strftime("%Y-%m-%d")

    col1, col2 = st.columns(2)
    for idx, param in enumerate(params_with_god):
        chart_df = df_plot.loc[param].reset_index()
        chart_df.columns = ["Date", "Value"]
        chart_df["Date"] = pd.to_datetime(chart_df["Date"])
        chart_df = chart_df.dropna(subset=["Value"])

        mn = normal_ranges[param]["min"]
        mx = normal_ranges[param]["max"]
        unit = normal_ranges[param].get("unit", "")
        chart_df["min"] = mn
        chart_df["max"] = mx

        base = alt.Chart(chart_df).encode(x=alt.X("Date:T", title="Date"))

        band = base.mark_area(opacity=0.12, color="#43a047").encode(
            y=alt.Y("min:Q"), y2="max:Q"
        )
        line = base.mark_line(point=True, color="#1565c0").encode(
            y=alt.Y("Value:Q", title=f"{param} ({unit})"),
            tooltip=["Date:T", "Value:Q"]
        )
        min_line = base.mark_rule(strokeDash=[4, 4], color="#43a047", opacity=0.7).encode(y="min:Q")
        max_line = base.mark_rule(strokeDash=[4, 4], color="#e53935", opacity=0.7).encode(y="max:Q")

        chart = (band + min_line + max_line + line).properties(
            title=f"{param}  (normal {mn}–{mx} {unit})",
            height=220,
        ).interactive()

        target_col = col1 if idx % 2 == 0 else col2
        with target_col:
            st.altair_chart(chart, use_container_width=True)


# ── 7. Health metrics line charts ─────────────────────────────────────────────

def show_health_metric_charts(health_metrics_df):
    st.subheader("📈 Health Metrics Over Time")
    df = health_metrics_df.copy()
    metric_col = df.columns[0]
    date_cols = df.columns[1:]

    skip = {"weight_kg", "height_cm"}
    rows = df[~df[metric_col].isin(skip)]

    col1, col2 = st.columns(2)
    for idx, (_, row) in enumerate(rows.iterrows()):
        metric = row[metric_col]
        label = HEALTH_METRIC_LABELS.get(metric, metric)
        vals = pd.to_numeric(row[date_cols], errors="coerce")
        plot_df = pd.DataFrame({"Date": pd.to_datetime(date_cols, format="%m/%d/%Y"), "Value": vals.values})
        plot_df = plot_df.dropna(subset=["Value"])
        if len(plot_df) < 2:
            continue

        better_up = metric in BETTER_WHEN_INCREASES
        color = "#1565c0"
        chart = (
            alt.Chart(plot_df)
            .mark_line(point=True, color=color)
            .encode(
                x=alt.X("Date:T", title="Date"),
                y=alt.Y("Value:Q", title=label),
                tooltip=["Date:T", "Value:Q"],
            )
            .properties(title=label, height=200)
            .interactive()
        )
        target_col = col1 if idx % 2 == 0 else col2
        with target_col:
            st.altair_chart(chart, use_container_width=True)


# ── 8. Multi-param comparison ─────────────────────────────────────────────────

def show_param_comparison(labs_df, normal_ranges):
    st.subheader("🔍 Compare Any Parameters Over Time")
    all_params = sorted(labs_df.index.tolist())
    selected = st.multiselect(
        "Select parameters to overlay (values normalised to % of normal-range midpoint):",
        all_params,
        default=["ALT", "AST", "Total CK"][:min(3, len(all_params))],
        key="comparison_select",
    )
    if not selected:
        return

    df_plot = labs_df.copy()
    df_plot.columns = pd.to_datetime(df_plot.columns, format="%m/%d/%Y")

    melted_frames = []
    for p in selected:
        if p not in df_plot.index:
            continue
        s = df_plot.loc[p].dropna()
        tmp = pd.DataFrame({"Date": s.index, "Value": s.values, "Parameter": p})
        mn = normal_ranges.get(p, {}).get("min", 0)
        mx = normal_ranges.get(p, {}).get("max", 1)
        mid = (mn + mx) / 2 or 1
        tmp["Normalised (% of midpoint)"] = tmp["Value"] / mid * 100
        melted_frames.append(tmp)

    if not melted_frames:
        return

    combined = pd.concat(melted_frames)
    chart = (
        alt.Chart(combined)
        .mark_line(point=True)
        .encode(
            x=alt.X("Date:T", title="Date"),
            y=alt.Y("Normalised (% of midpoint):Q"),
            color=alt.Color("Parameter:N"),
            tooltip=["Date:T", "Parameter:N", "Value:Q", "Normalised (% of midpoint):Q"],
        )
        .properties(height=320)
        .interactive()
    )
    st.altair_chart(chart, use_container_width=True)


# ── 9. System health radar (score-based) ─────────────────────────────────────

def show_system_radar(labs_df, normal_ranges):
    """Gauge-style bar chart showing how many params per system are in range."""
    st.subheader("🏥 System Health Overview")

    latest_col = labs_df.columns[-1]
    scores = {}
    for grp, members in PARAM_GROUPS.items():
        present = [p for p in members if p in labs_df.index]
        if not present:
            continue
        in_range = 0
        measurable = 0
        for p in present:
            mn = normal_ranges.get(p, {}).get("min", 0)
            mx = normal_ranges.get(p, {}).get("max", 0)
            if mn == 0 and mx == 0:
                continue  # qualitative params like Anisocytosis when 0
            val = labs_df.loc[p, latest_col]
            if pd.isna(val):
                continue
            measurable += 1
            if mn <= val <= mx:
                in_range += 1
        if measurable > 0:
            scores[grp] = round(in_range / measurable * 100, 1)

    if not scores:
        return

    score_df = pd.DataFrame(
        {"System": list(scores.keys()), "In Range %": list(scores.values())}
    ).sort_values("In Range %")

    score_df["Color"] = score_df["In Range %"].apply(
        lambda x: "#e53935" if x < 50 else "#fb8c00" if x < 80 else "#43a047"
    )

    bars = (
        alt.Chart(score_df)
        .mark_bar(cornerRadiusTopRight=4, cornerRadiusBottomRight=4)
        .encode(
            x=alt.X("In Range %:Q", scale=alt.Scale(domain=[0, 100])),
            y=alt.Y("System:N", sort="-x"),
            color=alt.Color("Color:N", scale=None, legend=None),
            tooltip=["System:N", "In Range %:Q"],
        )
        .properties(height=max(250, len(scores) * 35))
    )
    rule = alt.Chart(pd.DataFrame({"x": [80]})).mark_rule(
        color="gray", strokeDash=[4, 4]
    ).encode(x="x:Q")

    st.altair_chart((bars + rule).properties(title="% of parameters in normal range (latest visit)"),
                    use_container_width=True)


# ── 10. Weekly CBC mini-dashboard ─────────────────────────────────────────────

def show_weekly_cbc(labs_df, normal_ranges):
    """Compact table showing CBC trend for recent weekly draws."""
    CBC_PARAMS = ["Hgb", "Hematocrit", "WBC", "Platelet", "Neutrophils", "Lymphocytes",
                  "RDW", "MCV", "MCH", "MCHC"]
    present = [p for p in CBC_PARAMS if p in labs_df.index]
    if not present:
        return

    # Only last 10 columns
    subset = labs_df.loc[present, labs_df.columns[-10:]]
    st.subheader("🩸 Recent CBC Trend (Last 10 Draws)")

    def _style(val, row_name):
        if pd.isna(val):
            return ""
        mn = normal_ranges.get(row_name, {}).get("min", 0)
        mx = normal_ranges.get(row_name, {}).get("max", 0)
        if mn == mx == 0:
            return ""
        if val < mn or val > mx:
            return "background-color: #ffcdd2; color: #b71c1c; font-weight:600;"
        return "background-color: #c8e6c9; color: #1b5e20;"

    styled = subset.style.apply(
        lambda col: [_style(val, row) for row, val in col.items()], axis=0
    ).format("{:.1f}", na_rep="—")
    st.dataframe(styled, use_container_width=True)


# ── 11. High Level Summary ────────────────────────────────────────────────────

def show_high_level_summary(labs_df, normal_ranges):
    st.subheader("📈 High Level Summary — All Parameters Trend")

    # Identify parameters that have always been in normal range
    always_in_range_params = []
    for param in labs_df.index:
        if _is_always_in_range(labs_df.loc[param], param, normal_ranges):
            always_in_range_params.append(param)

    # Filter option
    hide_always_normal = st.checkbox("Hide parameters always within normal range", value=True)

    params_to_plot = labs_df.index.tolist()
    if hide_always_normal:
        params_to_plot = [p for p in params_to_plot if p not in always_in_range_params]

    if not params_to_plot:
        st.info("No parameters to display based on current filters.")
        return

    # Allow user to select specific parameters
    selected_params = st.multiselect(
        "Select parameters to display:",
        sorted(params_to_plot),
        default=sorted(params_to_plot)[:min(10, len(params_to_plot))], # Default to first 10 or all
        key="high_level_summary_select"
    )

    if not selected_params:
        st.info("Please select at least one parameter to display.")
        return

    # Prepare data for plotting
    df_plot = labs_df.loc[selected_params].copy()
    df_plot.columns = pd.to_datetime(df_plot.columns, format="%m/%d/%Y")
    df_plot = df_plot.T.reset_index()
    df_plot = df_plot.rename(columns={"index": "Date"})

    # Melt the DataFrame to long format
    melted_df = df_plot.melt(id_vars=["Date"], var_name="Parameter", value_name="Value")
    melted_df["Date"] = pd.to_datetime(melted_df["Date"])

    # Add normal range min/max to the melted DataFrame
    melted_df["min"] = melted_df["Parameter"].apply(lambda p: normal_ranges.get(p, {}).get("min"))
    melted_df["max"] = melted_df["Parameter"].apply(lambda p: normal_ranges.get(p, {}).get("max"))

    # Create the Altair chart
    base = alt.Chart(melted_df).encode(
        x=alt.X("Date:T", title="Date"),
        tooltip=[
            alt.Tooltip("Date:T", format="%Y-%m-%d"),
            alt.Tooltip("Parameter:N"),
            alt.Tooltip("Value:Q", format=".1f"),
            alt.Tooltip("min:Q", title="Normal Min", format=".1f"),
            alt.Tooltip("max:Q", title="Normal Max", format=".1f"),
        ]
    )

    # Normal range band
    band = base.mark_area(opacity=0.1, color="#43a047").encode(
        y=alt.Y("min:Q", title="Value"),
        y2="max:Q",
        color=alt.Color("Parameter:N", legend=None) # Color band by parameter
    )

    # Line for the actual values
    line = base.mark_line(point=True).encode(
        y=alt.Y("Value:Q", title="Value"),
        color=alt.Color("Parameter:N"),
    )

    chart = (band + line).properties(
        title="All Parameters Trend Over Time",
        height=400
    ).interactive()

    st.altair_chart(chart, use_container_width=True)
