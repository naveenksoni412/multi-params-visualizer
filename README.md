# Health Parameter Tracker ❤️  Waheguru

A Python/Streamlit dashboard for tracking a patient's lab results and health metrics over time.  
Color-coded trends, system-level health scoring, automated MyChart data fetching.

---

## Features

### Dashboard (App.py)
- **Sidebar navigation** — jump directly to any of 11 sections
- **🔄 Refresh UI button** — reloads all data from CSV/JSON without restarting Streamlit
- **📥 Fetch MyChart button** — launches the downloader in a new terminal window from the UI
- **📋 Summary** — out-of-range labs, health metrics, and recent medications for the last 3 dates
- **📈 High Level Summary** — concise overview with key trends
- **🏥 System Overview** — horizontal bar chart showing % of parameters in-range per body system
- **📊 Trend Cards** — at-a-glance cards for out-of-range params (latest value, trend arrow, % change)
- **💊 Medications & Notes** — editable medication/notes history
- **🔬 Lab Parameters** — all labs grouped by body system; abnormal groups auto-expand; **Parameter column is frozen** (pinned) for horizontal scrolling
- **🩸 CBC Recent Trend** — last 10 CBC draws in a compact colour-coded table
- **📈 Lab Charts** — interactive Altair line charts with shaded normal range band
- **🔍 Parameter Comparison** — overlay any parameters normalised to % of midpoint
- **📏 Health Metrics** — all health metrics over time
- **📈 Health Metric Charts** — time-series charts for each health metric

### MyChart Auto-Downloader (`fetch_mychart.py`)
- Opens Chrome with a **dedicated automation profile** (`~/.config/mychart-automation-profile`) so saved passwords work without conflicting with your regular browser
- Waits for you to log in (MFA/OTP, passkey — whatever the portal requires)
- After login, pauses for you to **switch the patient profile** in the browser, then press ENTER
- Navigates directly to the Document Center with the correct date range
- **Start date is auto-calculated** from the last recorded date in `stored_data.csv` + 1 day
- **End date defaults to today**
- Detects `.zip` or `.xml` downloads; if a `.zip` is received, automatically extracts `DOC0001.XML` from the nested `IHE_XDM/<patient>/` folder
- Waits up to **240 seconds** for the download to complete
- Moves the XML to the project root with a timestamped filename
- With `--auto-extract`: runs `extractdata.py` automatically to update `stored_data.csv` and `parameters.json`

---

## Requirements

- Python 3.9+
```

---
- Google Chrome installed

```bash
pip install pandas numpy streamlit xmltodict altair selenium webdriver-manager qrcode

## Installation

```bash
git clone https://github.com/yourusername/multi-params-visualizer.git
cd multi-params-visualizer

mkdir -p ~/.venvs
python3 -m venv ~/.venvs/hailthealmighty
~/.venvs/hailthealmighty/bin/pip install \
    pandas numpy streamlit xmltodict altair selenium webdriver-manager qrcode
```

---

## Running the Dashboard

```bash
~/.venvs/hailthealmighty/bin/streamlit run App.py
```

The sidebar has two action buttons:

| Button | What it does |
|---|---|
| 🔄 Refresh UI | Clears the data cache and reruns the app — instant reload from updated files |
| 📥 Fetch MyChart | Launches `fetch_mychart.py` in a new terminal window (gnome-terminal / xterm / konsole) |

---

## Fetching New Lab Results

### Recommended: via the UI button
Click **📥 Fetch MyChart** in the sidebar. A terminal window opens automatically.

### Via the command line

```bash
# Standard usage (dates are auto-calculated)
~/.venvs/hailthealmighty/bin/python fetch_mychart.py \
    --portal https://mychart.childrens.com \
    --document-center \
    --auto-extract \
    --use-profile ~/.config/mychart-automation-profile

# Override date range manually
~/.venvs/hailthealmighty/bin/python fetch_mychart.py \
    --portal https://mychart.childrens.com \
    --document-center \
    --start-date 2025-01-01 \
    --end-date 2026-06-26 \
    --auto-extract \
    --use-profile ~/.config/mychart-automation-profile
```

### Step-by-step workflow
1. Chrome opens at the portal URL
2. You complete login (OTP, MFA, etc.)
3. Script detects login ✓, then pauses — **switch patient profile** in the browser
4. Press **ENTER** in the terminal
5. Script navigates to Document Center with the calculated date range
6. Clicks the "Download summary for date range" button
7. Waits for the `.zip` file to download (up to 240 s)
8. Extracts `DOC0001.XML` from inside the ZIP
9. Moves the XML to the project root
10. Runs `extractdata.py` → updates `stored_data.csv` and `parameters.json`

### First-time Chrome profile setup
The first time you use `--use-profile ~/.config/mychart-automation-profile` a fresh Chrome profile is created. Log in and **save your password** when prompted. Subsequent runs will have your password pre-filled.

> **Note:** You do not need to close your regular Chrome browser when using the dedicated automation profile.

---

## Processing an XML File Manually

```bash
~/.venvs/hailthealmighty/bin/python extractdata.py path/to/DOC0001.XML
```

`extractdata.py` will:
1. Parse the ClinicalDocument XML
2. Filter to parameters listed in `data/parameters_to_track.json`
3. Skip any records already in `stored_data.csv` (date filter)
4. Append new rows **sorted chronologically by date**
5. Update normal ranges in `parameters.json`
6. Back up both files (`.bak` copies) before writing

---

## Data Files

| File | Description |
|---|---|
| `data/stored_data.csv` | Primary lab results — columns: `Date` (MM/DD/YYYY), `Value`, `Parameter` |
| `data/stored_data.csv.bak` | Backup created automatically before each update |
| `data/parameters.json` | Normal ranges, units, and descriptions per parameter |
| `data/parameters.json.bak` | Backup of parameters.json |
| `data/parameters_to_track.json` | Which parameters to extract from the XML (name → description) |
| `data/meds_and_health_params.json` | Medications, clinical notes, and health metrics (manually maintained) |
| `data/manual_historical_stored_data.csv` | Historical records for bootstrapping |

---

## Dashboard Sections

| Section | Description |
|---|---|
| 📋 Summary | Out-of-range labs, health metrics, and medications for the last 3 dates |
| 📈 High Level Summary | Concise key-trend overview |
| 🏥 System Overview | % of parameters in-range per body system (bar chart) |
| 📊 Trend Cards | Cards per out-of-range param: value, trend arrow, % change |
| 💊 Medications & Notes | Full editable medication/notes history |
| 🔬 Lab Parameters | All labs grouped by system; abnormal groups auto-expand; Parameter column pinned |
| 🩸 CBC Recent Trend | Last 10 CBC draws, colour-coded |
| 📈 Lab Charts | Altair line charts with shaded normal range (out-of-range params only) |
| 🔍 Parameter Comparison | Overlay any parameters normalised to % of their midpoint |
| 📏 Health Metrics | Table of all health metrics over time |
| 📈 Health Metric Charts | Time-series charts for each health metric |

---

## Troubleshooting

**Download button not found automatically**  
The script pauses and asks you to click it manually, then press ENTER. File detection still works.

**Chrome fails to open (SessionNotCreatedException)**  
Another Chrome instance may have locked the automation profile. Close all Chrome windows and try again, or use a different profile path.

**"No XML file found inside ZIP"**  
The ZIP may have a different internal structure. Unzip it manually and run `extractdata.py` directly on the XML file.

**UI shows stale/wrong values for the latest date**  
The `ffill` (forward-fill) carries the last known value forward for parameters not tested on a given visit. This is expected — values shown for a date where a parameter wasn't tested are the most recent prior reading, not new data.

**inotify limit reached (Streamlit watcher warning)**  
This is a harmless OS limit warning from Streamlit's file watcher. The app still runs correctly.

---

## Contributing

Personal project — feel free to fork and adapt for your own use!
