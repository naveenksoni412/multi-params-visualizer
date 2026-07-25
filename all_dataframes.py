import pandas as pd
import numpy as np
from datetime import datetime
import config
import json
from collections import defaultdict
import os
import re

# Define the path to the JSON file for meds and health params
MEDS_HEALTH_PARAMS_JSON = os.path.join(os.path.dirname(__file__), 'data', 'meds_and_health_params.json')

def _load_meds_health_params():
    """Loads the meds and health parameters from the JSON file, with error handling for trailing commas."""
    if os.path.exists(MEDS_HEALTH_PARAMS_JSON):
        with open(MEDS_HEALTH_PARAMS_JSON, 'r') as f:
            content = f.read()
        try:
            data = json.loads(content)
            return data
        except json.JSONDecodeError as e:
            st.warning(f"JSONDecodeError in {MEDS_HEALTH_PARAMS_JSON}: {e}. Attempting to fix trailing commas.")
            # Attempt to fix trailing commas
            # This regex finds a comma followed by optional whitespace and then a closing brace or bracket
            cleaned_content = re.sub(r',\s*([}\]])', r'\1', content)
            try:
                data = json.loads(cleaned_content)
                # If successful, save the cleaned content back to the file
                _save_meds_health_params(data)
                st.info(f"Successfully fixed and saved {MEDS_HEALTH_PARAMS_JSON}.")
                return data
            except json.JSONDecodeError as e_cleaned:
                st.error(f"Failed to parse JSON even after cleaning trailing commas: {e_cleaned}")
                raise # Re-raise the error if cleaning didn't help
    return {}

def _save_meds_health_params(data):
    """Saves the meds and health parameters to the JSON file."""
    with open(MEDS_HEALTH_PARAMS_JSON, 'w') as f:
        json.dump(data, f, indent=8)

def get_labs_data_df():
    df = pd.read_csv(config.data_file)
    df = df.pivot_table(index="Parameter", columns="Date", values="Value", aggfunc="mean")
    
    # Convert to datetime FIRST, sort chronologically, THEN ffill
    # (previously ffill ran before sort, causing alphabetical string-order propagation
    # which could carry future values backward or skip correct direction)
    df.columns = pd.to_datetime(df.columns, format='%m/%d/%Y')
    df = df.sort_index(axis=1)
    df = df.ffill(axis=1)

    # Convert back to mm/dd/yyyy format
    df.columns = df.columns.strftime('%m/%d/%Y')
    return df


def get_labs_normal_ranges():
    with open(config.param_file, 'r') as f:
        normal_ranges = json.load(f)['parameters']
    return normal_ranges

def get_health_metrics_dates():
    meds_and_health_params = _load_meds_health_params()
    return sorted(meds_and_health_params.keys(),key=lambda x: datetime.strptime(x, "%m/%d/%Y"))

def get_health_metrics_df():
    meds_and_health_params = _load_meds_health_params()
    dates = get_health_metrics_dates()
    # Generate DataFrame
    track_metrics = [
        "tts", "toe_walking_per_day_perc", "6mwt_metres", "falls_per_week",
        "calf_tight_perc", "immunity_in_general_perc", "weight_kg",
        "height_cm", "illogical_cries_per_day", "fresh_perc", "jumps_perc"
    ]
    metric_values = defaultdict(list)
    for metric in track_metrics:
        last_val = None
        for date in dates:
            entry = meds_and_health_params[date]
            if metric in entry:
                last_val = entry[metric]
            metric_values[metric].append(last_val)

    df_metric = pd.DataFrame(metric_values, index=dates).T
    df_metric.columns = dates
    df_metric.insert(0, "Metric", df_metric.index)
    df_metric.reset_index(drop=True, inplace=True)
    return df_metric

def get_meds_notes_df():
    meds_and_health_params = _load_meds_health_params()
    
    processed_data = []
    dates = get_health_metrics_dates() # Ensure dates are sorted
    for date in dates:
        entry = meds_and_health_params.get(date, {})
        notes = entry.get('notes', '')
        meds = ", ".join(entry.get('meds', []))
        processed_data.append({"Date": date, "Notes": notes, "Medications": meds})
        
    df_meds_notes = pd.DataFrame(processed_data)
    # Convert 'Date' column to datetime objects for compatibility with st.column_config.DateColumn
    df_meds_notes['Date'] = pd.to_datetime(df_meds_notes['Date'], format="%m/%d/%Y")
    df_meds_notes = df_meds_notes.sort_values(by='Date').reset_index(drop=True)
    
    # IMPORTANT: Do NOT convert back to string here. Keep it as datetime for st.data_editor.
    # df_meds_notes['Date'] = df_meds_notes['Date'].dt.strftime("%m/%d/%Y") 
    
    return df_meds_notes

def save_meds_notes_data(df: pd.DataFrame):
    """
    Saves the updated medications and notes DataFrame back to the JSON file.
    This function expects a DataFrame with 'Date', 'Notes', and 'Medications' columns.
    """
    current_data = _load_meds_health_params()
    
    # Convert DataFrame to a dictionary keyed by date (MM/DD/YYYY)
    updated_data_dict = {}
    for index, row in df.iterrows():
        date_str = row['Date'] # This will already be MM/DD/YYYY string from st.data_editor validation
        notes = row['Notes']
        meds_str = row['Medications']
        
        # Convert comma-separated string back to list of meds
        meds_list = [m.strip() for m in meds_str.split(',') if m.strip()] if meds_str else []
        
        if date_str not in current_data:
            current_data[date_str] = {}
        
        current_data[date_str]['notes'] = notes
        current_data[date_str]['meds'] = meds_list
        
    # Merge updated_data_dict with current_data, prioritizing updated_data_dict for modified dates
    # and keeping existing entries for dates not in the edited DataFrame.
    # Also, handle potential deletions (if a row was deleted in data_editor, it won't be in df)
    
    # First, remove any dates that were present in current_data but are not in the edited df
    # This handles row deletions in the data_editor
    dates_in_edited_df = set(df['Date'].tolist())
    final_data = {date: entry for date, entry in current_data.items() if date in dates_in_edited_df}
    
    # Now, update/add entries from the edited df
    for date_str, entry_data in updated_data_dict.items():
        final_data[date_str] = entry_data
        
    _save_meds_health_params(final_data)
    
    # After saving, clear the cache for relevant functions to ensure fresh data is loaded
    # This is a placeholder; Streamlit doesn't have a direct cache clear for functions
    # You might need to re-run the app or use st.experimental_rerun() in the UI
    # to see the changes reflected immediately.
    
    # For now, we'll just save and assume Streamlit will re-run on next interaction.
    # If using @st.cache_data, you'd need to clear it.
