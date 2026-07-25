import pandas as pd
import numpy as np


def dist_to_range(x, min_v, max_v):
    if x < min_v:
        return min_v - x
    elif x > max_v:
        return x - max_v
    else:
        return 0

def get_params_with_god(df, normal_ranges):
    lab_dates = df.columns.tolist()
    params_with_god = []
    for i in range(1, len(lab_dates)):
        curr = lab_dates[i]
        latest = i == len(lab_dates) - 1
        for param in df.index:
            min_v = normal_ranges[param]['min']
            max_v = normal_ranges[param]['max']
            val = df.loc[param, curr]
            new_dist = dist_to_range(val, min_v, max_v)
            if new_dist != 0 and latest and param not in params_with_god:
                params_with_god.append(param)
    return params_with_god

def get_styles_for_labs(df, normal_ranges):
    lab_dates = df.columns.tolist()
    styles = pd.DataFrame('', index=df.index, columns=df.columns)
    def get_color_moving_to_normal(val, param, prev_val):
        if param not in normal_ranges:
            # could be appended with min/max details
            param = param.split(' (')[0]
        if pd.isna(val) or pd.isna(prev_val) or param not in normal_ranges:
            return ''
        min_v = normal_ranges[param]['min']
        max_v = normal_ranges[param]['max']
        old_dist = dist_to_range(prev_val, min_v, max_v)
        new_dist = dist_to_range(val, min_v, max_v)
        if new_dist < old_dist:
            # Moving towards normal
            return 'background-color: rgb(118, 202, 124); color: #4f4d4d;'
        elif new_dist > old_dist:
            # Moving away from normal
            return 'background-color: tomato;'
        elif new_dist != 0:
            # No change, but still out of range
            return 'color: tomato;'
        if new_dist == 0:
            # Normal
            return 'background-color: rgb(12, 119, 19); color: white;'
        return ''
    for i in range(0, len(lab_dates)):
        curr = lab_dates[i]
        if i > 0:
            prev = lab_dates[i - 1]
        else:
            prev = curr
        for param in df.index:
            styles.loc[param, curr] = get_color_moving_to_normal(df.loc[param, curr], param, df.loc[param, prev])

    return styles


def get_styles_for_health_metrics(df):
    styled = df.copy()
    style_df = pd.DataFrame('', index=styled.index, columns=styled.columns)
    skip_color = ["weight_kg", "height_cm"]

    def get_health_metrics_color(val, prev, metric):
        # Apply conditional formatting
        better_when_increases = ["6mwt_metres", "immunity_in_general_perc","fresh_perc", "jumps_perc"]

        if pd.isnull(val) or pd.isnull(prev):
            return ''
        if metric in better_when_increases:
            return 'background-color: lightgreen' if val > prev else 'background-color: tomato' if val < prev else ''
        else:
            return 'background-color: lightgreen' if val < prev else 'background-color: tomato' if val > prev else ''

    for idx, row in styled.iterrows():
        metric = row["Metric"]
        if metric in skip_color:
            continue
        for i in range(2, len(df.columns)):
            date = df.columns[i]
            prev_date = df.columns[i - 1]
            val = row[date]
            prev = row[prev_date]
            style_df.at[idx, date] = get_health_metrics_color(val, prev, metric)
    return style_df

