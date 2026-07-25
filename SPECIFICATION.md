# Health Parameter Tracker — Full Project Specification

> **Waheguru ❤️**
> A personal, offline-first health dashboard for tracking lab results and functional health metrics over time, built with Python and Streamlit.

---

## Table of Contents

1. [Project Overview](#1-project-overview)
2. [Repository Structure](#2-repository-structure)
3. [Data Model](#3-data-model)
4. [Module Specifications](#4-module-specifications)
   - 4.1 [config.py](#41-configpy)
   - 4.2 [parameters_to_track.py](#42-parameters_to_trackpy)
   - 4.3 [meds_and_other_health_params.py](#43-meds_and_other_health_paramspy)
   - 4.4 [extractdata.py](#44-extractdatapy)
   - 4.5 [fetch_mychart.py](#45-fetch_mychartpy)
   - 4.6 [all_dataframes.py](#46-all_dataframespy)
   - 4.7 [all_styles_for_df.py](#47-all_styles_for_dfpy)
   - 4.8 [streamlit_components.py](#48-streamlit_componentspy)
   - 4.9 [App.py](#49-apppy)
   - 4.10 [ipqr.py](#410-ipqrpy)
5. [Dashboard Sections](#5-dashboard-sections)
6. [Colour-Coding Logic](#6-colour-coding-logic)
7. [Data Ingestion Pipeline](#7-data-ingestion-pipeline)
8. [MyChart Downloader](#8-mychart-downloader)
9. [Configuration Reference](#9-configuration-reference)
10. [Dependencies](#10-dependencies)
11. [Installation & Running](#11-installation--running)
12. [Known Constraints & Design Decisions](#12-known-constraints--design-decisions)
13. [Future Enhancements](#13-future-enhancements)

---

## 1. Project Overview

### Purpose

Track a child's (or any patient's) health over time across three dimensions:

| Dimension | Source | Storage |
|---|---|---|
| Lab results (blood, urine, etc.) | MyChart XML export | `data/stored_data.csv` + `data/parameters.json` |
| Functional health metrics | Manual entry | `data/meds_and_other_health_params.py` |
| Medications & clinical notes | Manual entry | `data/meds_and_other_health_params.py` |

### Design Philosophy

- **Offline-first.** No cloud dependency; all data lives in flat files on the local machine.
- **Zero-friction updates.** One command fetches new labs from MyChart and updates all files.
- **At-a-glance clarity.** Every number is colour-coded by direction of travel toward or away from the normal range, not just whether it is currently in range.
- **Caregiver-centric UX.** Sidebar navigation, grouped parameters, and system-level health scores let a non-clinical reader quickly understand what matters most.

### Scale (current dataset)

- **23 lab dates** spanning January 2023 – June 2025
- **73 distinct lab parameters** tracked
- **744 data rows** in `stored_data.csv`
- **74 parameters** defined in `parameters.json` with units, min/max, and descriptions
- **19 health-metric snapshots** in `meds_and_other_health_params.py`

---

## 2. Repository Structure

```
multi-params-visualizer/
│
├── App.py                          # Streamlit entry point
├── config.py                       # File-path constants
├── ipqr.py                         # QR-code generator for LAN access
├── fetch_mychart.py                # MyChart XML auto-downloader (Selenium)
│
├── all_dataframes.py               # DataFrame builders
├── all_styles_for_df.py            # Pandas Styler logic
├── streamlit_components.py         # All UI rendering functions
│
├── data/
│   ├── stored_data.csv             # Primary lab results store
│   ├── stored_data.csv.bak         # Auto-backup before each update
│   ├── parameters.json             # Normal ranges + metadata per parameter
│   ├── parameters.json.bak         # Auto-backup before each update
│   ├── manual_historical_stored_data.csv   # Bootstrap historical records
│   ├── parameters_to_track.json    # Canonical list of parameters + descriptions (JSON)
│   └── meds_and_health_params.json # Medications + functional metrics (JSON)
│
├── extractdata.py                  # XML → CSV pipeline
├── dataframes_notebook.ipynb       # Ad-hoc exploration notebook
└── README.md                       # End-user documentation
```

---

## 3. Data Model

### 3.1 `stored_data.csv`

Long-format CSV. Every row is one measurement.

| Column | Type | Format | Example |
|---|---|---|---|
| `Date` | string | `MM/DD/YYYY` | `03/25/2025` |
| `Value` | float | decimal | `14.2` |
| `Parameter` | string | free text | `Hgb` |

**Invariants:**
- Rows are sorted by `Date` ascending after each ingestion (chronological sort using `datetime.strptime`).
- Only parameters listed in `parameters_to_track.json` are retained.
- Duplicate (Date, Parameter) pairs are resolved by `pivot_table` mean in the DataFrame builder.

### 3.2 `parameters.json`

Keyed by parameter name. Each entry:

```json
"ALT": {
  "unit": "U/L",
  "min": 10.0,
  "max": 50.0,
  "description": "Enzyme that indicates liver function or damage."
}
```

**Special cases:**
- `min: 0, max: 0` — qualitative/morphological params (Anisocytosis, Hypochromia, etc.). Normal = 0 (absent). Any non-zero value is abnormal.
- `min: -1, max: X` — one-sided upper bound (e.g. Hemoglobin A1C, High-Sensitivity Troponin I).
- `min: X, max: 10000` — one-sided lower bound (rare).

### 3.3 `manual_historical_stored_data.csv`

Same schema as `stored_data.csv` but with a skip-row header. Used to prepend records that predate the first MyChart XML export. Merged in during first-time setup via `extractdata.py --prepend-manual`.

### 3.4 `meds_and_health_params.json`

**Location:** `data/meds_and_health_params.json`

JSON object keyed by date strings (`MM/DD/YYYY`). Each value is a dict with any subset of:

| Key | Type | Description |
|---|---|---|
| `meds` | list[str] | Medication names active at this snapshot |
| `notes` | str | Free-text clinical note |
| `tts` | float | Toe-to-seat time in seconds (lower = better) |
| `toe_walking_per_day_perc` | float | % of walking time on toes (lower = better) |
| `6mwt_metres` | float | 6-minute walk test distance in metres (higher = better) |
| `falls_per_week` | float | Falls per week (lower = better) |
| `calf_tight_perc` | float | Calf tightness estimate % (lower = better) |
| `immunity_in_general_perc` | float | Subjective immunity assessment % (higher = better) |
| `weight_kg` | float | Weight in kg (neutral — no colour coding) |
| `height_cm` | float | Height in cm (neutral — no colour coding) |
| `illogical_cries_per_day` | float | Episodes per day (lower = better) |
| `fresh_perc` | float | Freshness/energy estimate % (higher = better) |
| `jumps_perc` | float | Jump ability estimate % (higher = better) |

Values are forward-filled across dates when building the DataFrame (last known value carries forward until a new one is recorded).

### 3.5 `parameters_to_track.py`

Dict `params_to_track` mapping parameter name → description string. Acts as the canonical filter: only parameters present here are retained from XML extracts.

---

## 4. Module Specifications

### 4.1 `config.py`

Pure constants. No logic.

```python
data_file                  = 'data/stored_data.csv'
param_file                 = 'data/parameters.json'
data_file_backup           = 'data/stored_data.csv.bak'
param_file_backup          = 'data/parameters.json.bak'
parameters_to_track_file   = 'data/parameters_to_track.json'
manual_prepend_stored_csv  = 'data/manual_historical_stored_data.csv'
```

All other modules import paths from here. Never hardcode paths elsewhere.

---

### 4.2 `parameters_to_track.py`

**Location:** `data/parameters_to_track.py`

Exports: `params_to_track: dict[str, str]`

Role: single source of truth for which parameters are watched. `extractdata.py` filters the XML extract against this dict's keys. `parameters.json` is seeded/updated from this dict's values (descriptions) plus the ref-range data in the XML.

To add a new parameter: add it here, then re-run `extractdata.py` on any XML that contains it.

---

### 4.3 `meds_and_other_health_params.py`

**Location:** `data/meds_and_other_health_params.py`

Exports: `meds_and_health_params: dict[str, dict]`

Manually maintained. New entries are appended chronologically. Keys must be `MM/DD/YYYY` strings. The dict does **not** need to be exhaustive per date — missing keys are forward-filled in `get_health_metrics_df()`.

---

### 4.4 `extractdata.py`

#### Purpose
Convert a MyChart XML export into rows in `stored_data.csv` and update normal ranges in `parameters.json`.

#### Entry Point
```bash
python extractdata.py <path_to_input.xml> [--prepend-manual]
```
`--prepend-manual` is only used once during initial setup to fold in `manual_historical_stored_data.csv`.

#### Pipeline

```
XML file
  │
  ▼
convert_xml_to_json()          xmltodict → nested Python dict
  │
  ▼
process_json_to_csv()          walk thead/tbody, filter dates after
  │                            last_recorded_date, write temp.csv
  ▼
populate_params_json()         read temp.csv, extract ref ranges,
  │                            update parameters.json (backup first)
  ▼
[optional] prepend_csv()       prepend manual_historical_stored_data.csv
  │                            to temp.csv
  ▼
populate_stored_csv()          merge temp.csv into stored_data.csv
  │                            (backup first), sort by date
  ▼
delete temp.csv
```

#### Key Functions

**`convert_xml_to_json(xml_file_path) → dict`**
Wraps `xmltodict.parse`. Raises on parse failure.

**`process_json_to_csv(data, last_recorded_date) → str`**
- Walks all `thead`/`tbody` nodes recursively.
- Identifies result tables by presence of "Component" in `<th>`.
- Extracts columns: Component, Value, (flags), Analysis Time, Ref Range.
- Strips `<`, `>`, `+`, `,` from values.
- Filters rows: only dates strictly after `last_recorded_date`.
- Raises if no new rows found (prevents redundant updates).
- Returns path to `temp.csv`.

**`prepend_csv(cur_csv, csv_to_prepend, params_to_track) → DataFrame`**
- Reads `cur_csv`, converts `Analysis Time` to `datetime` for proper chronological sorting, filters to `params_to_track` keys, renames columns to `Date/Value/Parameter`.
- Strips special characters from Value.
- Handles dict-encoded values (`{'content': X}`).
- Reads `csv_to_prepend` (skip first row, assign same columns).
- Concatenates prepend first, then new data.
- **Final merge is sorted chronologically by `Date` using `datetime` parsing** to guarantee correct order regardless of string format.

**`populate_stored_csv(op_csv, params_to_track, stored_csv_file, stored_csv_bak_file)`**
- Copies stored_csv → backup.
- Calls `prepend_csv` to merge.
- Writes result to `stored_csv_file`.

**`populate_params_json(op_csv, params_to_track, params_json_file, params_json_bak_file)`**
- Reads `op_csv`, filters to tracked params, takes first row per Component for ref-range extraction.
- Parses ref-range strings:
  - `"X - Y unit"` → min=X, max=Y, unit from string
  - `"X - Y"` → min=X, max=Y, unit=""
  - `"<N"` → min=-1, max=N
  - `">N"` → min=N, max=10000
  - `"(none)"` / `"N/A"` / None → min=0, max=0
- Copies `params_json_file` → backup before writing.
- Only updates entries already in `params_to_track`; never removes existing entries.

---

### 4.5 `fetch_mychart.py`

#### Purpose
Open a Chrome browser, authenticate with MyChart (manually, using a dedicated Chrome profile with saved passwords), navigate to the Document Center, trigger a ZIP/XML download, extract the XML, and optionally call `extractdata.py`.

#### Modes

| Mode | Flag | When to use |
|---|---|---|
| Manual login | `--manual` or omit credentials | MFA, SSO, OTP, passkeys, institutional portals |
| Automated login | `--username` + `--password` | Simple username/password portals only |
| Document Center | `--document-center` | Use specific date-range URL instead of navigating labs page |

#### CLI

```bash
python fetch_mychart.py \
  --portal https://mychart.HOSPITAL.org \
  [--username U] [--password P] \
  [--manual] \
  [--document-center] \
  [--start-date YYYY-MM-DD]    # default: auto-calculated from last row of stored_data.csv + 1 day
  [--end-date YYYY-MM-DD]      # default: today
  [--auto-extract] \
  [--prepend-manual] \
  [--output-dir PATH] \
  [--login-timeout 300] \
  [--use-profile PATH]         # e.g. ~/.config/mychart-automation-profile
```

#### Date Auto-Calculation

When `--document-center` is used without an explicit `--start-date`, the script reads `stored_data.csv`, parses the most recent `Date` field as `datetime`, and adds 1 day. The `--end-date` defaults to today. This means running the script with no date flags always fetches only the new data since the last download.

#### Chrome Profile (`--use-profile`)

Passes `--user-data-dir=<path>` to Chrome options. This allows the browser to use a persistent profile with saved passwords, bypassing the need to re-enter credentials on each run. The automation profile should be **separate from the default Chrome profile** (e.g. `~/.config/mychart-automation-profile`) so the two profiles do not conflict — you do not need to close your regular browser.

#### Key Functions

**`build_driver(download_dir, log_path, profile_path=None) → webdriver.Chrome`**
- Sets Chrome download directory to `download_dir`.
- Disables download prompts.
- If `profile_path` is given, adds `--user-data-dir` to Chrome options.
- Masks `navigator.webdriver` via CDP to reduce bot-detection.
- Uses `webdriver-manager` if installed; falls back to PATH `chromedriver`.

**`wait_for_login(driver, portal_url, timeout=300) → bool`**
- Opens `portal_url`.
- Polls `driver.current_url` every 2 seconds.
- Returns True when URL no longer contains login/signin/auth keywords.

**`navigate_to_document_center(driver, portal_url, start_date, end_date) → bool`**
- Navigates directly to:
  `<portal>/MyChart/app/record-download/document-preview?selectionType=dateRange&startDate=<start>&endDate=<end>`
- Waits 5 seconds for the page to render.

**`get_latest_date_from_csv(csv_path) → str | None`**
- Reads all `Date` values from `stored_data.csv`.
- Finds the maximum date (parsed as `datetime`).
- Returns `(max_date + 1 day).strftime('%Y-%m-%d')`, or None if the file cannot be read.

**`click_download(driver, download_dir, wait_sec=240) → str | None`**
- Records `.xml` and `.zip` files present in `download_dir` before clicking.
- Tries multiple XPath selectors for download/export buttons, using JS click to bypass invisible overlays.
- If none clickable: pauses for the user to click manually.
- Polls for a new `.xml` or `.zip` file for `wait_sec` seconds (default 240).
- Falls back to `~/Downloads/` if nothing appears in `download_dir`.
- Returns the file path or None.

**`run_extract(xml_path, prepend_manual=False)`**
- Spawns `extractdata.py <xml_path>` as a subprocess.
- Reports exit code.

#### ZIP Handling

MyChart's Document Center downloads a **ZIP** file (`HealthSummary_*.zip`) rather than a bare XML. After download, the script:
1. Detects the `.zip` extension.
2. Extracts contents to a temporary subfolder.
3. Walks the extracted tree looking for `*.xml` files, **skipping `METADATA.XML`**.
4. Sorts matches and picks the first (typically `IHE_XDM/<patient>/DOC0001.XML`).
5. Proceeds with that file as `xml_path`.

#### Output
Downloaded and extracted XML is saved as `mychart_labs_YYYYMMDD_HHMMSS.xml` in `--output-dir` (defaults to the project root). Temporary download directory is cleaned up.

---

### 4.6 `all_dataframes.py`

All functions return DataFrames ready for display or styling. No UI code here.

**`get_labs_data_df() → DataFrame`**
- Reads `stored_data.csv`.
- Pivots: rows = Parameter, columns = Date, values = Value (mean for duplicates).
- **Converts columns to `datetime` and sorts chronologically FIRST**, then applies `ffill(axis=1)`, then converts back to `MM/DD/YYYY` strings.
- This ordering is critical: running `ffill` before the sort would propagate values in alphabetical string order (e.g. `"08/14/2025"` sorts after `"06/24/2026"` alphabetically), causing stale values from earlier dates to incorrectly appear in later columns.

**`get_labs_normal_ranges() → dict`**
- Reads `parameters.json`.
- Returns `data['parameters']` dict.

**`get_health_metrics_dates() → list[str]`**
- Returns sorted list of date keys from `meds_and_health_params`.
- Sort key: `datetime.strptime(x, "%m/%d/%Y")`.

**`get_health_metrics_df() → DataFrame`**
- Tracked metrics: `tts`, `toe_walking_per_day_perc`, `6mwt_metres`, `falls_per_week`, `calf_tight_perc`, `immunity_in_general_perc`, `weight_kg`, `height_cm`, `illogical_cries_per_day`, `fresh_perc`, `jumps_perc`.
- For each metric, forward-fills from last known value across all dates.
- Result: rows = metrics, columns = dates, plus a `Metric` column at position 0.

**`get_meds_notes_df() → DataFrame`**
- Collects dates that have a `meds` key.
- Per date: row 0 = notes, rows 1..N = sorted medication names.
- Pads shorter lists with `' '` to the max list length.
- Result: rows = row index, columns = `['#'] + dates`.

---

### 4.7 `all_styles_for_df.py`

Pure styling logic. Returns DataFrames of CSS strings with the same shape as the input.

**`dist_to_range(x, min_v, max_v) → float`**
Returns 0 if `x` is within `[min_v, max_v]`, else the distance to the nearer boundary.

**`get_params_with_god(df, normal_ranges) → list[str]`**
- Iterates all columns except the first.
- For the **latest** column only: collects parameters where `dist_to_range != 0`.
- Returns deduplicated list in order of first occurrence.

**`get_styles_for_labs(df, normal_ranges) → DataFrame`**
For each cell, compares current value to previous column's value:

| Condition | CSS |
|---|---|
| Moving toward normal | `background: rgb(118,202,124); color: #4f4d4d` (light green) |
| Moving away from normal | `background: tomato` |
| No change, still out of range | `color: tomato` |
| In normal range | `background: rgb(12,119,19); color: white` (dark green) |
| First column (no previous) | Compared to itself → always in-range or out-of-range static |

For summary views where parameter names have `(min,max)` appended, strips the suffix before lookup.

**`get_styles_for_health_metrics(df) → DataFrame`**
- Skips `weight_kg` and `height_cm` (neutral, no directional judgment).
- `better_when_increases`: `6mwt_metres`, `immunity_in_general_perc`, `fresh_perc`, `jumps_perc` → green if val > prev.
- All others → green if val < prev.
- Red in the opposite direction; no colour if equal or either value is null.

---

### 4.8 `streamlit_components.py`

All Streamlit rendering functions. Imports `altair` for interactive charts.

#### Constants

**`PARAM_GROUPS`** — ordered dict mapping display group names (with emoji) to lists of parameter names:

| Group | Key Parameters |
|---|---|
| 🫀 Muscle / CK | Total CK, High-Sensitivity Troponin I, BNP |
| 🩸 Blood Count | Hgb, Hematocrit, RBC, WBC, Platelet, RDW, MCV, MCH, MCHC, MPV, ANC |
| 🧬 Iron / Anemia | Iron, Ferritin, TIBC, UIBC, morphology flags, Hgb variants |
| 🫁 Liver | ALT, AST, Alkaline Phosphatase, GGT, bilirubins, Albumin, Total Protein |
| 🫘 Kidney | Creatinine, BUN, Cystatin C |
| ⚡ Electrolytes | Sodium, Potassium, Chloride, CO2, Calcium (total + ionised), Magnesium, Phosphorus, Anion Gap |
| 🛡️ Immunity | Lymphocytes, Neutrophils, Monocytes, Eosinophils, Basophils (% and absolute), Bands, Auto IG%, C3/C4, Reticulocytes |
| 🦋 Thyroid | T4, TSH |
| 🍬 Metabolic | Glucose Random, Hemoglobin A1C, Lipase |
| 🩺 Coagulation | Protime, PTT, INR |
| 💊 Vitamins | Vit D, 25-Hydroxy |

Parameters not in any group appear under **🗂 Other**.

**`HEALTH_METRIC_LABELS`** — display names for metric keys.

**`BETTER_WHEN_INCREASES`** — set of metric keys where higher = better.

#### Private Helpers

**`_sparkline_svg(values, width, height, color) → str`**
Generates an inline SVG polyline from a list of numeric values. Used for potential future embedding in HTML tables.

**`_trend_arrow(values) → str`**
Returns `▲`, `▼`, or `─` based on last two non-null values.

**`_pct_change(values) → float | None`**
Returns percentage change from second-to-last to last non-null value.

**`_out_of_range(val, min_v, max_v) → bool`**
Simple range check with null guard.

#### Rendering Functions

**`show_summary(labs_df, health_metrics_df, meds_df, cc_labs)`**
Three-column layout:
- Col 1: meds/notes last 3 dates
- Col 2: out-of-range labs last 3 dates (with normal-range appended to param name)
- Col 3: health metrics last 3 dates

**`show_meds_notes(meds_notes_df)`**
Full medication history in a collapsed `st.expander`.

**`show_labs(labs_df, styles_labs, params_with_god, cc_labs)`**
- Builds `_styled_df()` inner function to safely apply styles to subsets.
- Iterates `PARAM_GROUPS` in order; skips groups with no present parameters.
- Each group rendered in `st.expander`; abnormal groups start expanded.
- Within each group: normal params first, abnormal params appended.
- Ungrouped params collected in "🗂 Other" expander.
- **Parameter column is pinned** via `st.column_config.TextColumn(pinned=True)` so it stays visible during horizontal scrolling.

**`show_health_metrics(health_metrics_df, styles_health_metrics)`**
Full health metrics table in an expander, with float formatting.

**`show_trend_cards(labs_df, params_with_god, normal_ranges)`**
- 3-column grid of HTML cards (via `st.markdown(unsafe_allow_html=True)`).
- Each card shows: param name, latest value + unit, trend arrow + % change, normal range.
- Arrow colour: red if moving wrong direction, green if moving right direction.
- Shows a success message if no out-of-range params.

**`show_line_charts(labs_df, params_with_god, normal_ranges)`**
- 2-column grid of Altair charts, one per out-of-range parameter.
- Each chart layers: shaded green band (normal range), dashed min line, dashed max line, blue line+points.
- Interactive (zoom/pan via `.interactive()`).
- Tooltip: Date, Value.

**`show_health_metric_charts(health_metrics_df)`**
- 2-column grid of Altair line charts, one per health metric (excluding weight/height).
- x-axis: Date (parsed from `MM/DD/YYYY`), y-axis: metric value.
- Interactive with tooltip.

**`show_param_comparison(labs_df, normal_ranges)`**
- `st.multiselect` for any parameters.
- Normalises each to `(value / midpoint) × 100` so different-scale params can be overlaid.
- Single Altair multi-line chart coloured by parameter name.

**`show_system_radar(labs_df, normal_ranges)`**
- For each group in `PARAM_GROUPS`: counts parameters present in latest column, counts those within normal range (skips `min==max==0` qualitative params and nulls).
- Computes % in range per system.
- Horizontal bar chart via Altair, colour-coded: red < 50%, amber < 80%, green ≥ 80%.
- Vertical dashed rule at 80%.

**`show_weekly_cbc(labs_df, normal_ranges)`**
- Fixed CBC parameter list: Hgb, Hematocrit, WBC, Platelet, Neutrophils, Lymphocytes, RDW, MCV, MCH, MCHC.
- Shows last 10 columns only.
- Cell-level styling via `.style.apply(..., axis=0)`: red background for out-of-range, green for in-range.
- Values formatted to 1 decimal place; missing shown as `—`.

---

### 4.9 `App.py`

#### Startup

1. Loads all DataFrames and styles (blocking, at module level).
2. Computes `params_with_god`.
3. Builds summary slices (last 3 columns, out-of-range rows only for labs).
4. Applies styles to summary DataFrames.
5. Sets Streamlit page config: `layout="wide"`, title `"Health Tracker ❤️"`.
6. Spawns `ipqr.showqr()` in a background thread.

#### Sidebar

- `st.radio` with 11 navigation sections.
- **🔄 Refresh UI** button: calls `st.cache_data.clear()` then `st.rerun()` to reload all data from files without restarting Streamlit.
- **📥 Fetch MyChart** button: launches `fetch_mychart.py --document-center --auto-extract --use-profile ~/.config/mychart-automation-profile` in a new terminal window (tries `gnome-terminal` → `xterm` → `konsole`). The terminal must be visible so the user can interact (log in, switch patient profile, press ENTER).

#### Section Rendering

Each sidebar selection renders exactly one section. Sections are mutually exclusive. All section functions are imported from `streamlit_components`.

---

### 4.10 `ipqr.py`

Generates and prints a QR code in the terminal pointing to `http://<local_ip>:8501`. Used to open the dashboard on a phone or tablet on the same network.

**`get_ip() → str`**
Opens a UDP socket to `10.255.255.255:1` to discover the machine's outbound IP without sending any data. Falls back to `127.0.0.1`.

**`showqr()`**
Builds a `qrcode.QRCode`, encodes the local URL, and prints ASCII art to stdout.

Called from `App.py` in a `threading.Thread` to avoid blocking Streamlit startup.

---

## 5. Dashboard Sections

| # | Sidebar Label | Function | Default State |
|---|---|---|---|
| 1 | 📋 Summary | `show_summary` | Active on load |
| 2 | 🏥 System Overview | `show_system_radar` | — |
| 3 | 📊 Trend Cards | `show_trend_cards` | — |
| 4 | 💊 Medications & Notes | `show_meds_notes` | — |
| 5 | 🔬 Lab Parameters | `show_labs` | — |
| 6 | 🩸 CBC Recent Trend | `show_weekly_cbc` | — |
| 7 | 📈 Lab Charts | `show_line_charts` | — |
| 8 | 🔍 Parameter Comparison | `show_param_comparison` | — |
| 9 | 📏 Health Metrics | `show_health_metrics` | — |
| 10 | 📈 Health Metric Charts | `show_health_metric_charts` | — |

---

## 6. Colour-Coding Logic

### Lab Results (grid cells)

Colour is assigned per-cell based on the direction of travel relative to the normal range, not purely on whether the value is in range. This means a value improving toward normal is highlighted differently from one getting worse, even if both are still out of range.

```
dist_to_range(x, min, max):
  if x < min  → min - x        (positive = below normal)
  if x > max  → x - max        (positive = above normal)
  else        → 0              (in range)

compare dist_new vs dist_old:
  new < old  → moving toward normal  → light green bg
  new > old  → moving away from normal → tomato bg
  new == old, != 0 → static, out of range → tomato text
  new == 0   → in normal range → dark green bg
```

**First column** has no prior column; it is compared to itself, so `dist_new == dist_old`. Out-of-range first-column cells appear with tomato text; in-range with dark green bg.

### Health Metrics (grid cells)

Direction of improvement is metric-specific:

| Metric | Better direction | Green if |
|---|---|---|
| `6mwt_metres` | Higher | val > prev |
| `immunity_in_general_perc` | Higher | val > prev |
| `fresh_perc` | Higher | val > prev |
| `jumps_perc` | Higher | val > prev |
| All others | Lower | val < prev |
| `weight_kg`, `height_cm` | Neutral | Never coloured |

### System Health Bar Chart

| Score | Colour |
|---|---|
| ≥ 80% | Green `#43a047` |
| 50–79% | Amber `#fb8c00` |
| < 50% | Red `#e53935` |

---

## 7. Data Ingestion Pipeline

### Full Flow

```
MyChart portal (browser)
        │
        ▼
 fetch_mychart.py           Selenium: login → navigate → download
        │
        ▼  mychart_labs_YYYYMMDD_HHMMSS.xml
        │
        ▼
 extractdata.py
   ├── convert_xml_to_json()
   ├── process_json_to_csv()       → temp.csv  (filtered, new dates only)
   ├── populate_params_json()      → parameters.json  (updated in-place)
   ├── [optional] prepend_csv()    → temp.csv  (prepend historical)
   ├── populate_stored_csv()       → stored_data.csv  (appended, sorted)
   └── delete temp.csv
        │
        ▼
 App.py / all_dataframes.py     reads stored_data.csv + parameters.json
```

### Incremental Update Guard

`process_json_to_csv` reads `stored_data.csv`'s last row to get `last_recorded_date`. Only XML rows with `Analysis Time > last_recorded_date` are written to `temp.csv`. If none qualify, the script raises and exits without modifying any file.

### Backup Strategy

Both `stored_data.csv` and `parameters.json` are copied to `.bak` files immediately before any write. Recovery:

```bash
cp data/stored_data.csv.bak data/stored_data.csv
cp data/parameters.json.bak data/parameters.json
```

---

## 8. MyChart Downloader

### Browser Detection Flow

```
build_driver()
  │
  ▼
Manual or automated login
  │
  ▼
navigate_to_labs()
  ├── Try suffix 1: /MyChart/inside.asp?mode=labs
  ├── Try suffix 2: /mychart/inside.asp?mode=labs
  ├── Try suffix 3: /MyChart/Labs
  ├── Try suffix 4: /mychart/Labs
  ├── Try suffix 5: /MyChart/TestResults
  ├── Try suffix 6: /mychart/TestResults
  └── Fallback: pause for manual navigation
  │
  ▼
click_download()
  ├── Try 7 XPath/CSS selectors for download/export button
  ├── Fallback: pause for manual click
  └── Poll download_dir for new .xml (30s timeout)
      └── Fallback: check ~/Downloads for newest .xml
  │
  ▼
Move to output_dir as timestamped .xml
  │
  ▼
[--auto-extract] → run extractdata.py
```

### Anti-Bot Mitigations

- `navigator.webdriver` masked via Chrome DevTools Protocol.
- `AutomationControlled` excluded from Chrome switches.
- `useAutomationExtension` disabled.
- Window starts maximised (looks like a normal user session).

---

## 9. Configuration Reference

### `config.py` — Path Constants

| Constant | Default Value | Purpose |
|---|---|---|
| `data_file` | `data/stored_data.csv` | Primary lab data |
| `param_file` | `data/parameters.json` | Normal ranges |
| `data_file_backup` | `data/stored_data.csv.bak` | Auto-backup |
| `param_file_backup` | `data/parameters.json.bak` | Auto-backup |
| `parameters_to_track_file` | `data/parameters_to_track.json` | (legacy reference) |
| `manual_prepend_stored_csv` | `data/manual_historical_stored_data.csv` | Historical bootstrap |

All paths are relative to the project root. Scripts use `os.path.dirname(os.path.abspath(__file__))` to resolve absolute paths at runtime.

### `meds_and_health_params.py` — Health Metric Directionality

| Metric key | Direction | Colour logic |
|---|---|---|
| `6mwt_metres` | ↑ better | green if increased |
| `immunity_in_general_perc` | ↑ better | green if increased |
| `fresh_perc` | ↑ better | green if increased |
| `jumps_perc` | ↑ better | green if increased |
| `tts` | ↓ better | green if decreased |
| `toe_walking_per_day_perc` | ↓ better | green if decreased |
| `falls_per_week` | ↓ better | green if decreased |
| `calf_tight_perc` | ↓ better | green if decreased |
| `illogical_cries_per_day` | ↓ better | green if decreased |
| `weight_kg` | neutral | no colour |
| `height_cm` | neutral | no colour |

---

## 10. Dependencies

### Runtime (all modes)

| Package | Version constraint | Purpose |
|---|---|---|
| `pandas` | ≥ 1.5 | All DataFrame operations |
| `numpy` | ≥ 1.23 | Numeric helpers |
| `streamlit` | ≥ 1.30 | Web UI |
| `altair` | ≥ 5.0 | Interactive charts |
| `xmltodict` | any | XML → dict parsing |
| `qrcode` | any | Terminal QR code |

### Data Ingestion Only

| Package | Purpose |
|---|---|
| `xmltodict` | XML parse |

### MyChart Downloader Only

| Package | Purpose |
|---|---|
| `selenium` | Browser automation |
| `webdriver-manager` | Auto-install ChromeDriver (optional but recommended) |
| Chrome browser | Must be system-installed |

### Install

```bash
pip install pandas numpy streamlit altair xmltodict qrcode selenium webdriver-manager
```

---

## 11. Installation & Running

### First-Time Setup

```bash
git clone <repo>
cd multi-params-visualizer

python3 -m venv ~/.venvs/hailthealmighty
~/.venvs/hailthealmighty/bin/pip install \
    pandas numpy streamlit altair xmltodict qrcode selenium webdriver-manager
```

### Running the Dashboard

```bash
~/.venvs/hailthealmighty/bin/streamlit run App.py
```

Opens at `http://localhost:8501`. A QR code is printed in the terminal for LAN access.

### Updating Lab Data (Manual XML)

```bash
# Download XML from MyChart manually, then:
~/.venvs/hailthealmighty/bin/python extractdata.py path/to/labs.xml
```

### Updating Lab Data (Automated)

```bash
~/.venvs/hailthealmighty/bin/python fetch_mychart.py \
  --portal https://mychart.YOURHOSPITAL.org \
  --auto-extract
```

### Adding a New Lab Parameter

1. Add to `data/parameters_to_track.py`: `"New Param": "Description."`
2. Re-run `extractdata.py` on any XML file that contains it — ref ranges are extracted automatically.
3. Optionally add manually to `parameters.json` if you have the normal range already.

### Adding a Health Metric Snapshot

Edit `data/meds_and_other_health_params.py`. Add a new date entry:

```python
"06/20/2025": {
    "meds": ["Med A", "Med B"],
    "notes": "Free text note",
    "tts": 4.0,
    "6mwt_metres": 310,
    # ... add only the metrics that changed
}
```

---

## 12. Known Constraints & Design Decisions

### Pandas Styler + Non-Unique Index

When slicing a styled DataFrame (`labs_df`) to a subset and applying pre-computed styles from the full `styles_labs` frame, pandas Styler raises `KeyError: Styler.apply and .map are not compatible with non-unique index or columns` if index positions differ.

**Resolution in `show_labs`:** The inner `_styled_df()` function:
1. Slices `styles_labs` to the exact rows/columns of the subset.
2. Calls `.reset_index(drop=True)` on both data and styles.
3. Re-assigns `styles_r.columns = data_r.columns` to ensure object identity.

This strips the parameter-name index from display, which is a cosmetic trade-off accepted for stability.

### Forward-Fill in Labs DataFrame

`get_labs_data_df()` uses `ffill(axis=1)` to carry last known values forward across dates. This means a parameter not measured on a given lab date shows the last recorded value. Styling still works correctly because the colour is assigned relative to the previous column — unchanged values produce `dist_new == dist_old` and are coloured appropriately (dark green if in range, tomato text if out of range).

### Qualitative Parameters (min == max == 0)

Parameters like Anisocytosis, Hypochromia, Microcytes are graded as absent (0) or present (any positive integer). The normal range is `min: 0, max: 0`. The System Health radar skips these parameters (would always score 0 unless the value is exactly 0) — they are counted in the labs grid and charts but excluded from the % score calculation.

### MyChart Portal Variability

MyChart is an Epic product but each health system customises the URL structure and UI. The downloader tries 6 URL patterns and 7 button selectors; it always falls back to a manual pause + ENTER continuation so a human can take over for the specific step that doesn't auto-detect. This means the tool works everywhere even if full automation isn't possible for a given portal.

### No Authentication Storage

`fetch_mychart.py` never stores credentials. Credentials passed on the CLI exist only in the process environment for the duration of the script. The recommended mode is `--manual` which requires no credential arguments at all.

### Single-User, Local Only

There is no multi-user model, no authentication layer on the Streamlit app, and no remote data storage. The app is intended to run on a personal machine or home server and accessed via LAN (the QR code points to the local IP). Do not expose port 8501 to the internet without adding authentication.

---

## 13. Future Enhancements

| Priority | Enhancement | Notes |
|---|---|---|
| High | PDF/HTML export of the Summary section | One-click report for doctor appointments |
| High | Alert thresholds — notify when a param crosses from green to red | Email or desktop notification |
| High | Gene therapy milestone markers on lab charts | Vertical annotation lines at key dates (e.g. Elevidys date) |
| Medium | Add `Vit B12`, `Folate`, `CRP`, `ESR` to tracked parameters | Clinically relevant additions |
| Medium | Manual data entry UI in Streamlit | Edit `meds_and_health_params` without touching Python |
| Medium | MyChart downloader: headless Chrome option | For server/cron use; requires portal not needing interactive MFA |
| Medium | Parameter correlation view | Scatter plot of any two parameters across dates |
| Low | Dark mode support | Override Streamlit theme |
| Low | Multi-patient support | Separate data directories per patient, selector in sidebar |
| Low | Export to Excel | `openpyxl`-based export with colour formatting preserved |
