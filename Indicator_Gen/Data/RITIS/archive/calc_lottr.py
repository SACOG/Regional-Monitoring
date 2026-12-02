

'''

LOTTR = Level of Travel Time Reliability
AVO = Average Vehicle Occupancy

'''




## QUESTIONS:
# Why does 2024 have specific use-cases?  I'm guessing this is specifically for the 2024 CMP, but wanted to double check




from pathlib import Path
import pandas as pd
import numpy as np
import datetime as dt
import urllib
import sqlalchemy as sqla
from arcgis.features import GeoAccessor
import gc
import sys
sys.path.append(str(Path(__file__).parent))
import pm3


# --- 1. Global Configurations and Constants ---
SERVER_NAME = 'SQL-SVR'
DB_NAME = 'NPMRDS'
CMP_GIS_PATH = r"P:\CMP\2026\CMP_network\CMP_network.gdb\CMP_HwyNetwork2024_npmrds" # TODO: What layer is this?  It's not raw data from NPMRDS, who makes it?

YEARS_TO_ANALYZE = [2017, 2018, 2019, 2020, 2021, 2022, 2023, 2024] # 2016 doesn't have one table we need

AVO_PAX = 1.7
AVO_TRUCK = 1.0
AVO_BUS = 7.7

year_min = pd.Series(YEARS_TO_ANALYZE).min()
year_max = pd.Series(YEARS_TO_ANALYZE).max()

OUTPUT_EXCEL = f"LOTTR_PersonMiles_TMC_Details_{year_min}_{year_max}.xlsx"

PM3='LOTTR'

# --- (1) Speed Data Extraction ---
def fetch_speed_data(engine, year, tmc_list):
    """
    Extract travel speed data in chunks from the paxtruck_comb table by year.
    """
    speed_table = f"npmrds_{year}_alltmc_paxtruck_comb"
    print(f"[{year}] Pulling travel time slices from {speed_table}...")
    df_speed_list = []
    chunk_size = 2000
    
    for i in range(0, len(tmc_list), chunk_size):
        chunk_tmcs = tmc_list[i:i + chunk_size]
        tmc_formatted = ", ".join(f"'{t}'" for t in chunk_tmcs)
        
        query_speed = f"""
            SELECT 
                tmc_code AS tmc,
                measurement_tstamp,
                travel_time_seconds
            FROM {speed_table}
            WHERE tmc_code IN ({tmc_formatted})
              AND DATEPART(hh, measurement_tstamp) >= 6
              AND DATEPART(hh, measurement_tstamp) < 20
        """
        df_chunk = pd.read_sql_query(sql=query_speed, con=engine)
        df_speed_list.append(df_chunk)
        
    return pd.concat(df_speed_list, ignore_index=True) if df_speed_list else pd.DataFrame()

# --- (5) MAP-21 LOTTR Calculation ---
def calculate_lottr(df_speed):
    df_speed['tstamp'] = pd.to_datetime(df_speed['measurement_tstamp'])
    df_speed['hour'] = df_speed['tstamp'].dt.hour
    df_speed['dow' ] = df_speed['tstamp'].dt.dayofweek
    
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
    lottr = grp.quantile(0.80) / grp.quantile(0.50)
    epoch_cnt = grp.count()
    
    df_lottr_wide = lottr.unstack(level='map21_prd').rename(columns={
        1: 'lottr_ampk', 2: 'lottr_md', 3: 'lottr_pmpk', 4: 'lottr_wknd'
    })
    df_epoch_wide = epoch_cnt.unstack(level='map21_prd').rename(columns={
        1: 'epoch_lottr_ampk', 2: 'epoch_lottr_md', 3: 'epoch_lottr_pmpk', 4: 'epoch_lottr_wknd'
    })
    
    df_lottr_final = df_lottr_wide.join(df_epoch_wide)
    lottr_cols = ['lottr_ampk', 'lottr_md', 'lottr_pmpk', 'lottr_wknd']
    
    for col in lottr_cols:
        if col not in df_lottr_final.columns:
            df_lottr_final[col] = np.nan
            
    df_lottr_final['lottr_max'] = df_lottr_final[lottr_cols].max(axis=1)
    
    fill_cols = lottr_cols + ['lottr_max', 'epoch_lottr_ampk', 'epoch_lottr_md', 'epoch_lottr_pmpk', 'epoch_lottr_wknd']
    df_lottr_final[fill_cols] = df_lottr_final[fill_cols].fillna(-1)
    
    return df_lottr_final.reset_index()

# --- (6) Performance Metrics Pipeline ---
def calculate_person_miles(df_base, df_lottr, network_name, year):
    """
    Calculate person-miles reliability metrics, exposing indicators in the detailed dataframe.
    """
    df_final = df_base.merge(df_lottr, on='tmc', how='left')
    lottr_cols = [c for c in df_final.columns if 'lottr' in c]
    df_final[lottr_cols] = df_final[lottr_cols].fillna(-1)
    
    df_final['vol_dirfac'] = np.where(df_final['faciltype'] == 1, 1.0, 0.5)
    
    aadt_total = df_final['aadt'      ].fillna(0)
    aadt_singl = df_final['aadt_singl'].fillna(0)
    aadt_combi = df_final['aadt_combi'].fillna(0)
    pax_aadt = np.maximum(0, aadt_total - aadt_singl - aadt_combi)
    
    df_final['avo_all'] = np.where(
        aadt_total > 0,
        ((AVO_PAX * pax_aadt) + (AVO_BUS * aadt_singl) + (AVO_TRUCK * aadt_combi)) / aadt_total,
        AVO_PAX
    )
    
    df_final['person_miles'] = np.where(
        df_final['lottr_max'] > 0, 
        df_final['Miles'] * df_final['avo_all'] * df_final['vol_dirfac'] * aadt_total, 
        0
    )
    df_final['is_reliable'] = (df_final['lottr_max'] > 0) & (df_final['lottr_max'] < 1.50)
    df_final['Interstate_cat'] = np.where(df_final['f_system'] == 1, 'Interstate', 'Non-Interstate')
    
    df_valid = df_final[df_final['lottr_max'] > 0].copy()
    
    results = []
    for sys_cat, group in df_valid.groupby('Interstate_cat'):
        total_pnmi = group['person_miles'].sum()
        reliable_pnmi = group.loc[group['is_reliable'], 'person_miles'].sum()
        pct_reliable = (reliable_pnmi / total_pnmi) if total_pnmi > 0 else 0
        
        results.append({
            'Year': year,
            'Network': network_name,
            'Interstate_cat': sys_cat,
            'Total_Person_Miles': total_pnmi,
            'Reliable_Person_Miles': reliable_pnmi,
            'Pct_Person_Miles_Reliable': pct_reliable
        })
        
    return df_final, pd.DataFrame(results)

# --- 7. Main Execution Block ---
if __name__ == "__main__":

    
    conn_str = f"DRIVER={{ODBC Driver 17 for SQL Server}};SERVER={SERVER_NAME};DATABASE={DB_NAME};Trusted_Connection=yes"
    quoted_conn = urllib.parse.quote_plus(conn_str)
    engine = sqla.create_engine(f"mssql+pyodbc:///?odbc_connect={quoted_conn}")
    
    dict_missing_tmcs = {}
    master_summary_list = []
    excel_writer = pd.ExcelWriter(OUTPUT_EXCEL, engine="openpyxl")
    
    df_cmp_gis_base = pm3.load_cmp_gis_base(CMP_GIS_PATH)
    
    for current_year in YEARS_TO_ANALYZE:
        print(f"\n========== Processing Year: {current_year} ==========")
        
        df_nhs_base, df_cmp_base, missing_tmc_list = pm3.process_base_table(engine, current_year, df_cmp_gis_base, pm=PM3)
        
        if current_year < 2024:
            dict_missing_tmcs[current_year] = missing_tmc_list
            print(f"[{current_year}] Found {len(missing_tmc_list)} TMCs in CMP but missing from SQL base table.")
            
        tmc_nhs = set(df_nhs_base['tmc'].dropna().unique())
        tmc_cmp = set(df_cmp_base['tmc'].dropna().unique())
        global_tmc_list = list(tmc_nhs.union(tmc_cmp))
        
        df_speed_data = fetch_speed_data(engine, current_year, global_tmc_list)
        
        if df_speed_data.empty:
            print(f"[{current_year}] WARNING: No speed data found. Skipping metric calculation.")
            continue
            
        df_global_lottr = calculate_lottr(df_speed_data)
        
        df_nhs_detail, df_nhs_summary = calculate_person_miles(df_nhs_base, df_global_lottr, "NHS", current_year)
        df_cmp_detail, df_cmp_summary = calculate_person_miles(df_cmp_base, df_global_lottr, "CMP", current_year)
        
        master_summary_list.append(pd.concat([df_nhs_summary, df_cmp_summary], ignore_index=True))
        
        # Stack df_cmp_detail first to make sure overlapping segments keep the CMP-side backfill
        df_detail = pd.concat([df_cmp_detail, df_nhs_detail], ignore_index=True).drop_duplicates(subset=['tmc']).copy()
        df_detail['CMP2024'] = df_detail['tmc'].apply(lambda x: 1 if x in tmc_cmp else 0)
        
        cols = df_detail.columns.tolist()
        cols.insert(1, cols.pop(cols.index('CMP2024')))
        df_detail = df_detail[cols]
        
        df_detail.to_excel(excel_writer, sheet_name=str(current_year), index=False)
        print(f"[{current_year}] TMC level detail successfully written to tab '{current_year}'.")
        
        del df_speed_data, df_global_lottr, df_nhs_detail, df_cmp_detail, df_detail
        gc.collect()

    excel_writer.close()
    print(f"\n[Success] All TMC-level LOTTR & Person-Miles details saved to {OUTPUT_EXCEL}")

    df_master_summary = pd.concat(master_summary_list, ignore_index=True)
    
    print("\n============== Missing TMC Log (2016-2023) ==============")
    for y, tmc_lst in dict_missing_tmcs.items():
        print(f"Year {y}: {len(tmc_lst)} missing TMCs (e.g., {tmc_lst[:3]}...)")
        
    print("\n============== Final Performance Calculation Summary (2016-2024) ==============")
    print(df_master_summary.to_string(index=False))