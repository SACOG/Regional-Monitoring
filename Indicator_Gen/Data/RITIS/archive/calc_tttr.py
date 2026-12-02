import pandas as pd
import numpy as np
import datetime as dt
import urllib
import sqlalchemy as sqla
from arcgis.features import GeoAccessor
import gc

# --- 1. Global Configurations and Constants ---
SERVER_NAME = 'SQL-SVR'
DB_NAME = 'NPMRDS'
CMP_GIS_PATH = r"P:\CMP\2026\CMP_network\CMP_network.gdb\CMP_HwyNetwork2024_npmrds"
YEARS_TO_ANALYZE = [2019, 2020, 2021, 2022, 2023, 2024]
OUTPUT_EXCEL = "TTTR_TMC_Details_2019_2024.xlsx"

# --- 2. GIS Base Data Loading ---
def load_interstate_gis_base(path):
    """
    Load the CMP GIS layer once to act as our topology dictionary and fallback pool.
    Strictly filtered for Interstate mainlines (f_system=1).
    """
    print("Initializing GIS base layer for CMP definition (Interstate Mainlines Only)...")
    df_cmp_raw = pd.DataFrame.spatial.from_featureclass(path)
    df_cmp_raw.columns = [col.lower() for col in df_cmp_raw.columns]
    
    # Grab the CMP network, but restrict to interstates and mainlines
    df_cmp_base = df_cmp_raw[
        (df_cmp_raw['cmp2024_all'] == 1) & 
        (df_cmp_raw['f_system'] == 1) &
        (df_cmp_raw['faciltype'].isin([1, 2, 6]))
    ].copy()
    
    df_cmp_base = df_cmp_base.rename(columns={
        'faciltype': 'faciltype_gis',
        'isprimary': 'isprimary_gis'
    })
    
    keep_cols = ['tmc', 'faciltype_gis', 'isprimary_gis']
    return df_cmp_base[keep_cols]

# --- 3. Yearly Base Table Processing ---
def process_yearly_base_tables(engine, year, df_cmp_gis):
    """
    Extract Interstate base attributes from SQL by year, applying cleaning and fallback logic.
    """
    table_name = "npmrds_2019_all_tmcs_txt" if year == 2019 else f"npmrds_{year}_alltmc_txt"
    print(f"[{year}] Loading SQL base attributes from {table_name}...")
    
    query_sql = f"""
        SELECT 
            tmc, miles, faciltype, f_system, isprimary
        FROM {table_name}
    """
    df_sql = pd.read_sql_query(sql=query_sql, con=engine)
    df_sql.columns = [col.lower() for col in df_sql.columns]
    
    # --- Process NHS Network (Interstate Only) ---
    df_nhs = df_sql[
        (df_sql['f_system'] == 1) & 
        (df_sql['isprimary'] == 1) & 
        (df_sql['faciltype'].isin([1, 2, 6]))
    ].copy()
    
    # --- Process CMP Network ---
    df_cmp_merged = df_cmp_gis.merge(df_sql, on='tmc', how='left')
    missing_tmcs = df_cmp_merged[df_cmp_merged['miles'].isnull()]['tmc'].tolist()
    df_cmp_valid = df_cmp_merged.dropna(subset=['miles']).copy()
    
    # Fallback: patch missing isprimary, faciltype, and f_system
    df_cmp_valid['isprimary'] = df_cmp_valid['isprimary'].fillna(df_cmp_valid['isprimary_gis']).fillna(1)
    df_cmp_valid = df_cmp_valid[df_cmp_valid['isprimary'] == 1].copy()
    df_cmp_valid['faciltype'] = df_cmp_valid['faciltype'].fillna(df_cmp_valid['faciltype_gis'])
    df_cmp_valid['f_system'] = df_cmp_valid['f_system'].fillna(1)
    
    keep_cols = ['tmc', 'miles', 'faciltype', 'f_system']
    df_cmp_final = df_cmp_valid[keep_cols].rename(columns={'miles': 'Miles'})
    df_nhs_final = df_nhs[keep_cols].rename(columns={'miles': 'Miles'})
    
    return df_nhs_final, df_cmp_final, missing_tmcs

# --- 4. Speed Data Extraction ---
def fetch_truck_speed_data(engine, year, tmc_list):
    """
    Dynamic LEFT JOIN and COALESCE by year to patch missing truck data 
    with all-vehicle speed data.
    """
    comb_table = f"npmrds_{year}_alltmc_paxtruck_comb"
    truck_table = f"npmrds_{year}_alltmc_trucks"
    
    print(f"[{year}] Pulling truck speed slices from {truck_table} (with fallback to {comb_table})...")
    df_speed_list = []
    chunk_size = 2000
    
    for i in range(0, len(tmc_list), chunk_size):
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

# --- 7. Main Execution Block ---
if __name__ == "__main__":
    conn_str = f"DRIVER={{ODBC Driver 17 for SQL Server}};SERVER={SERVER_NAME};DATABASE={DB_NAME};Trusted_Connection=yes"
    quoted_conn = urllib.parse.quote_plus(conn_str)
    engine = sqla.create_engine(f"mssql+pyodbc:///?odbc_connect={quoted_conn}")
    
    dict_missing_tmcs = {}
    master_summary_list = []
    excel_writer = pd.ExcelWriter(OUTPUT_EXCEL, engine="openpyxl")
    
    df_cmp_gis_base = load_interstate_gis_base(CMP_GIS_PATH)
    
    for current_year in YEARS_TO_ANALYZE:
        print(f"\n========== Processing Year: {current_year} ==========")
        
        df_nhs_base, df_cmp_base, missing_tmc_list = process_yearly_base_tables(
            engine, current_year, df_cmp_gis_base
        )
        
        if current_year < 2024:
            dict_missing_tmcs[current_year] = missing_tmc_list
            print(f"[{current_year}] Found {len(missing_tmc_list)} TMCs in CMP but missing from SQL base table.")
            
        tmc_nhs = set(df_nhs_base['tmc'].dropna().unique())
        tmc_cmp = set(df_cmp_base['tmc'].dropna().unique())
        global_tmc_list = list(tmc_nhs.union(tmc_cmp))
        
        if not global_tmc_list:
            print(f"[{current_year}] WARNING: No valid interstate TMCs detected. Skipping.")
            continue
            
        df_speed_data = fetch_truck_speed_data(engine, current_year, global_tmc_list)
        
        if df_speed_data.empty:
            print(f"[{current_year}] WARNING: No speed data found. Skipping metric calculation.")
            continue
            
        df_global_tttr = calculate_tttr(df_speed_data)
        
        df_nhs_final, df_nhs_summary = calculate_system_tttr(df_nhs_base, df_global_tttr, "NHS", current_year)
        df_cmp_final, df_cmp_summary = calculate_system_tttr(df_cmp_base, df_global_tttr, "CMP", current_year)
        
        master_summary_list.append(pd.concat([df_nhs_summary, df_cmp_summary], ignore_index=True))
        
        # Stack df_cmp_final first so drop_duplicates keeps the GIS backfilled records
        df_detail = pd.concat([df_cmp_final, df_nhs_final], ignore_index=True).drop_duplicates(subset=['tmc']).copy()
        df_detail['CMP2024'] = df_detail['tmc'].apply(lambda x: 1 if x in tmc_cmp else 0)
        
        cols = df_detail.columns.tolist()
        cols.insert(1, cols.pop(cols.index('CMP2024')))
        df_detail = df_detail[cols]
        
        df_detail.to_excel(excel_writer, sheet_name=str(current_year), index=False)
        print(f"[{current_year}] TMC detail exported to Tab '{current_year}'.")
        
        del df_speed_data, df_global_tttr, df_nhs_final, df_cmp_final, df_detail
        gc.collect()
        
    excel_writer.close()
    print(f"\n[Success] All yearly detail data saved to {OUTPUT_EXCEL}")
        
    if master_summary_list:
        df_master_summary = pd.concat(master_summary_list, ignore_index=True)
        
        print("\n============== Missing TMC Log (2019-2023) ==============")
        for y, tmc_lst in dict_missing_tmcs.items():
            print(f"Year {y}: {len(tmc_lst)} missing TMCs (e.g., {tmc_lst[:3]}...)")
            
        print("\n============== Final Freight Reliability (TTTR) Summary (2019-2024) ==============")
        print(df_master_summary.to_string(index=False))
    else:
        print("\nNo data generated for the defined years.")