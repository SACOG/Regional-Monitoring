

import pandas as pd
import numpy as np
from tqdm import tqdm
import time

# --- 4. Speed Data Extraction ---
def fetch_truck_speed_data(engine, year, tmc_list):
    """
    Dynamic LEFT JOIN and COALESCE by year to patch missing truck data 
    with all-vehicle speed data.
    """
    start_time = time.time()
    comb_table = f"npmrds_{year}_alltmc_paxtruck_comb"
    truck_table = f"npmrds_{year}_alltmc_trucks"
    
    print(f"[{year}] Pulling truck speed slices from {truck_table} (with fallback to {comb_table})...")
    df_speed_list = []
    chunk_size = 500
    
    for i in tqdm(range(0, len(tmc_list), chunk_size)):
        chunk_tmcs = tmc_list[i:i + chunk_size]
        tmc_formatted = ", ".join(f"'{t}'" for t in chunk_tmcs)
        
        query_speed = f"""
            SELECT 
                c.tmc_code AS tmc,
                c.measurement_tstamp,
                COALESCE(s.travel_time_seconds, c.travel_time_seconds) AS travel_time_seconds
            FROM {comb_table} c
            LEFT JOIN {truck_table} s
                ON c.tmc_code = s.tmc_code
                AND c.measurement_tstamp = s.measurement_tstamp
            WHERE c.tmc_code IN ({tmc_formatted})
              AND DATEPART(hh, c.measurement_tstamp) >= 6
              AND DATEPART(hh, c.measurement_tstamp) < 20
        """
        df_chunk = pd.read_sql_query(sql=query_speed, con=engine)
        df_speed_list.append(df_chunk)
    print(f"It took --- {round((time.time() - start_time)/60, 1)} minutes ---\n")
        
    return pd.concat(df_speed_list, ignore_index=True) if df_speed_list else pd.DataFrame()

# --- 5. MAP-21 TTTR Calculation (95th/50th) ---
def calculate_tttr(df_speed):
    """
    Calculate TTTR using the 95th and 50th percentiles for defined time periods.
    """
    df_speed['tstamp'] = pd.to_datetime(df_speed['measurement_tstamp'])
    df_speed['hour'] = df_speed['tstamp'].dt.hour
    df_speed['dow'] = df_speed['tstamp'].dt.dayofweek
    
    cond_wkday = df_speed['dow'].isin([0, 1, 2, 3, 4])
    cond_wkend = df_speed['dow'].isin([5, 6])
    
    conditions = [
        cond_wkday & df_speed['hour'].isin([6, 7, 8, 9]),
        cond_wkday & df_speed['hour'].isin([10, 11, 12, 13, 14, 15]),
        cond_wkday & df_speed['hour'].isin([16, 17, 18, 19]),
        cond_wkend 
    ]
    df_speed['map21_prd'] = np.select(conditions, [1, 2, 3, 4], default=0)
    
    grp = df_speed.groupby(['tmc', 'map21_prd'])['travel_time_seconds']
    tttr = grp.quantile(0.95) / grp.quantile(0.50)
    
    df_tttr_wide = tttr.unstack(level='map21_prd').rename(columns={
        1: 'tttr_ampk', 2: 'tttr_midday', 3: 'tttr_pmpk', 4: 'tttr_wknd'
    })
    
    tttr_cols = ['tttr_ampk', 'tttr_midday', 'tttr_pmpk', 'tttr_wknd']
    for col in tttr_cols:
        if col not in df_tttr_wide.columns:
            df_tttr_wide[col] = np.nan
            
    df_tttr_wide['max_tttr'] = df_tttr_wide[tttr_cols].max(axis=1)
    
    fill_cols = tttr_cols + ['max_tttr']
    df_tttr_wide[fill_cols] = df_tttr_wide[fill_cols].fillna(-1)
    
    return df_tttr_wide.reset_index()

# --- 6. Performance Metrics Pipeline ---
def calculate_system_tttr(df_base, df_tttr, network_name, year):
    """
    Merge TTTR attributes and calculate length-weighted macro index, appending the Year field.
    """
    df_final = df_base.merge(df_tttr, on='tmc', how='left')
    tttr_cols = [c for c in df_final.columns if 'tttr' in c]
    df_final[tttr_cols] = df_final[tttr_cols].fillna(-1)
    
    df_final['lenwtd_tttr'] = np.where(df_final['max_tttr'] > 0, df_final['max_tttr'] * df_final['Miles'], 0)
    
    df_valid = df_final[df_final['max_tttr'] > 0].copy()
    total_lenwtd_tttr = df_valid['lenwtd_tttr'].sum()
    total_miles = df_valid['Miles'].sum()
    region_tttr_index = (total_lenwtd_tttr / total_miles) if total_miles > 0 else 0
    
    df_summary = pd.DataFrame([{
        'Year': year,
        'Network': network_name,
        'Interstate_cat': 'Interstate Only',
        'Total_Miles': total_miles,
        'Total_LengthWeighted_TTTR': total_lenwtd_tttr,
        'Region_TTTR_Index': round(region_tttr_index, 3)
    }])
    
    return df_final, df_summary
