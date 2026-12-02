import pandas as pd
import numpy as np
import urllib
import sqlalchemy as sqla
from arcgis.features import GeoAccessor
import gc

# =============================================================================
# 1. Global Configurations and Constants
# =============================================================================
SERVER_NAME = 'SQL-SVR'
DB_NAME = 'NPMRDS'
CMP_GIS_PATH = r"P:\CMP\2026\CMP_network\CMP_network.gdb\CMP_HwyNetwork2024_npmrds"

YEARS_TO_ANALYZE = [2017, 2018, 2019, 2020, 2021, 2022, 2023, 2024]
year_min = pd.Series(YEARS_TO_ANALYZE).min()
year_max = pd.Series(YEARS_TO_ANALYZE).max()
OUTPUT_EXCEL = f"PHED_PMT_TMC_Details_{year_min}_{year_max}.xlsx"

# Average Vehicle Occupancy (AVO) Weights
AVO_PAX = 1.7
AVO_TRUCK = 1.0
AVO_BUS = 7.7

# =============================================================================
# 2. GIS Base Data Loading
# =============================================================================
def load_cmp_gis_base(path):
    print("Initializing GIS base layer for CMP definition...")
    df_cmp_raw = pd.DataFrame.spatial.from_featureclass(path)
    df_cmp_raw.columns = [col.lower() for col in df_cmp_raw.columns]
    
    df_cmp_base = df_cmp_raw[df_cmp_raw['cmp2024_all'] == 1].copy()
    df_cmp_base = df_cmp_base.rename(columns={
        'faciltype': 'faciltype_gis',
        'aadt2024': 'aadt2024_gis',
        'aadt_singl2024': 'aadt_singl2024_gis',
        'aadt_combi2024': 'aadt_combi2024_gis'
    })
    
    keep_cols = ['tmc', 'faciltype_gis', 'aadt2024_gis', 'aadt_singl2024_gis', 'aadt_combi2024_gis']
    return df_cmp_base[keep_cols]

# =============================================================================
# 3. Yearly Base Table Processing
# =============================================================================
def process_yearly_base_tables(engine, year, df_cmp_gis):
    table_name = "npmrds_2019_all_tmcs_txt" if year == 2019 else f"npmrds_{year}_alltmc_txt"
    print(f"[{year}] Loading SQL base attributes from {table_name}...")
    
    query_sql = f"""
        SELECT 
            tmc, miles, faciltype, f_system, nhs, isprimary, 
            aadt, aadt_singl, aadt_combi
        FROM {table_name}
    """
    df_sql = pd.read_sql_query(sql=query_sql, con=engine)
    df_sql.columns = [col.lower() for col in df_sql.columns]
    
    # Process CMP Network with GIS Fallback
    df_cmp_merged = df_cmp_gis.merge(df_sql, on='tmc', how='left')
    df_cmp_valid = df_cmp_merged.dropna(subset=['miles']).copy()
    df_cmp_valid['isprimary'] = df_cmp_valid['isprimary'].fillna(1)
    df_cmp_valid = df_cmp_valid[df_cmp_valid['isprimary'] == 1].copy()
    df_cmp_valid['faciltype'] = df_cmp_valid['faciltype'].fillna(df_cmp_valid['faciltype_gis'])
    
    if year == 2024:
        df_cmp_valid['aadt'] = df_cmp_valid['aadt'].fillna(df_cmp_valid['aadt2024_gis'])
        df_cmp_valid['aadt_singl'] = df_cmp_valid['aadt_singl'].fillna(df_cmp_valid['aadt_singl2024_gis'])
        df_cmp_valid['aadt_combi'] = df_cmp_valid['aadt_combi'].fillna(df_cmp_valid['aadt_combi2024_gis'])
        
    # Process NHS Network (syncing GIS backfill for overlapping CMP links)
    df_nhs = df_sql[(df_sql['nhs'] > 0) & (df_sql['isprimary'] == 1)].copy()
    if year == 2024:
        df_nhs = df_nhs.merge(df_cmp_gis, on='tmc', how='left')
        df_nhs['faciltype'] = df_nhs['faciltype'].fillna(df_nhs['faciltype_gis'])
        df_nhs['aadt'] = df_nhs['aadt'].fillna(df_nhs['aadt2024_gis'])
        df_nhs['aadt_singl'] = df_nhs['aadt_singl'].fillna(df_nhs['aadt_singl2024_gis'])
        df_nhs['aadt_combi'] = df_nhs['aadt_combi'].fillna(df_nhs['aadt_combi2024_gis'])
        
    # Quick patch: Swap NaN truck volumes to 0 for 2024 to align with prior years and avoid downstream math errors
    for df_net in [df_nhs, df_cmp_valid]:
        df_net['aadt_singl'] = df_net['aadt_singl'].fillna(0)
        df_net['aadt_combi'] = df_net['aadt_combi'].fillna(0)
        
    keep_cols = ['tmc', 'miles', 'faciltype', 'f_system', 'aadt', 'aadt_singl', 'aadt_combi']
    df_cmp_final = df_cmp_valid[keep_cols].rename(columns={'miles': 'Miles'})
    df_nhs_final = df_nhs[keep_cols].rename(columns={'miles': 'Miles'})
    
    return df_nhs_final, df_cmp_final

# =============================================================================
# 4. Volume Adjustment Factors Loading
# =============================================================================
def get_volume_adjustment_factors(engine):
    print("Loading volume adjustment factor tables from SQL...")
    df_monthfac = pd.read_sql_query("SELECT * FROM phed_voladjust_monthfac", engine)
    df_dowfac = pd.read_sql_query("SELECT * FROM phed_voladjust_dowfac", engine)
    df_hourfac = pd.read_sql_query("SELECT * FROM phed_voladjust_hourfac", engine)
    
    df_monthfac.columns = [col.lower() for col in df_monthfac.columns]
    df_dowfac.columns = [col.lower() for col in df_dowfac.columns]
    df_hourfac.columns = [col.lower() for col in df_hourfac.columns]
    
    return df_monthfac, df_dowfac, df_hourfac

# =============================================================================
# 5. Fetch Peak Hour Speed Data
# =============================================================================
def fetch_phed_speed_data(engine, year, tmc_list):
    """
    Pull only weekday (Mon-Fri) AM/PM peak slices (6-9, 15-18).
    Also grab speed and reference_speed for dynamic congestion profiles.
    """
    speed_table = f"npmrds_{year}_alltmc_paxtruck_comb"
    print(f"[{year}] Pulling MAP-21 peak hour slices from {speed_table}...")
    df_speed_list = []
    chunk_size = 2000
    
    for i in range(0, len(tmc_list), chunk_size):
        chunk_tmcs = tmc_list[i:i + chunk_size]
        tmc_formatted = ", ".join(f"'{t}'" for t in chunk_tmcs)
        
        query_speed = f"""
            SELECT 
                tmc_code AS tmc, 
                measurement_tstamp, 
                travel_time_seconds,
                speed,
                reference_speed
            FROM {speed_table}
            WHERE tmc_code IN ({tmc_formatted})
              AND DATEPART(dw, measurement_tstamp) IN (2,3,4,5,6)
              AND (DATEPART(hh, measurement_tstamp) IN (6,7,8,9) 
                   OR DATEPART(hh, measurement_tstamp) IN (15,16,17,18))
        """
        df_chunk = pd.read_sql_query(sql=query_speed, con=engine)
        df_speed_list.append(df_chunk)
        
    return pd.concat(df_speed_list, ignore_index=True) if df_speed_list else pd.DataFrame()

# =============================================================================
# 6. Compute Congestion Profiles
# =============================================================================
def compute_congestion_profiles(engine, year, tmc_list, df_base, df_speed_peak):
    print(f"[{year}] Calculating dynamic congestion levels and peak directions...")
    speed_table = f"npmrds_{year}_alltmc_paxtruck_comb"
    df_offpeak_list = []
    chunk_size = 2000
    
    # Grab off-peak data for the 85th percentile speed
    for i in range(0, len(tmc_list), chunk_size):
        chunk_tmcs = tmc_list[i:i + chunk_size]
        tmc_formatted = ", ".join(f"'{t}'" for t in chunk_tmcs)
        
        query_offpeak = f"""
            SELECT tmc_code AS tmc, speed
            FROM {speed_table}
            WHERE tmc_code IN ({tmc_formatted})
              AND (DATEPART(hh, measurement_tstamp) >= 20 
                   OR DATEPART(hh, measurement_tstamp) < 6)
        """
        df_chunk = pd.read_sql_query(sql=query_offpeak, con=engine)
        df_offpeak_list.append(df_chunk)
        
    df_offpeak = pd.concat(df_offpeak_list, ignore_index=True) if df_offpeak_list else pd.DataFrame()
    
    if not df_offpeak.empty:
        df_85th = df_offpeak.groupby('tmc')['speed'].quantile(0.85).reset_index()
        df_85th.rename(columns={'speed': 'speed_85_offpk'}, inplace=True)
    else:
        df_85th = pd.DataFrame(columns=['tmc', 'speed_85_offpk'])
        
    df_ref_speed = df_speed_peak[['tmc', 'reference_speed']].drop_duplicates(subset=['tmc'])
    
    df_speed_peak['tstamp'] = pd.to_datetime(df_speed_peak['measurement_tstamp'])
    df_speed_peak['hour'] = df_speed_peak['tstamp'].dt.hour
    df_speed_peak['peak_type'] = np.where(df_speed_peak['hour'].isin([6, 7, 8, 9]), 'AM', 'PM')
    
    # Harmonic mean speed calculation
    df_speed_peak['inv_speed'] = 1.0 / df_speed_peak['speed']
    df_harmonic = df_speed_peak.groupby(['tmc', 'peak_type']).agg(
        count=('speed', 'count'),
        sum_inv_speed=('inv_speed', 'sum')
    ).reset_index()
    
    df_harmonic['harmonic_speed'] = df_harmonic['count'] / df_harmonic['sum_inv_speed']
    df_peak_speeds = df_harmonic.pivot(index='tmc', columns='peak_type', values='harmonic_speed').reset_index()
    
    for col in ['AM', 'PM']:
        if col not in df_peak_speeds.columns:
            df_peak_speeds[col] = np.nan
    df_peak_speeds.rename(columns={'AM': 'am_peak_prd_spd', 'PM': 'pm_peak_prd_spd'}, inplace=True)

    df_calc = df_base[['tmc', 'f_system']].merge(df_85th, on='tmc', how='left')
    df_calc = df_calc.merge(df_ref_speed  , on='tmc', how='left')
    df_calc = df_calc.merge(df_peak_speeds, on='tmc', how='left')
    
    # Determine peaking direction and balance
    df_calc['peaking_dir'] = 'Balanced'
    df_calc.loc[(df_calc['am_peak_prd_spd'] - df_calc['pm_peak_prd_spd']) >= 6, 'peaking_dir'] = 'PM Peak'
    df_calc.loc[(df_calc['pm_peak_prd_spd'] - df_calc['am_peak_prd_spd']) >= 6, 'peaking_dir'] = 'AM Peak'
    
    df_calc['base_speed'] = np.where((df_calc['reference_speed'].isna()) | (df_calc['reference_speed'] == 0), 
                                     df_calc['speed_85_offpk'], 
                                     df_calc['reference_speed'])
    
    df_calc['active_peak_speed'] = np.where(df_calc['peaking_dir'] == 'AM Peak', df_calc['am_peak_prd_spd'],
                                   np.where(df_calc['peaking_dir'] == 'PM Peak', df_calc['pm_peak_prd_spd'],
                                   (df_calc['am_peak_prd_spd'] + df_calc['pm_peak_prd_spd']) / 2.0))
                                   
    df_calc['srf'] = df_calc['active_peak_speed'] / df_calc['base_speed']
    
    cond_fwy = df_calc['f_system'].isin([1, 2])
    conditions_cong = [
        (df_calc['peaking_dir'] == 'Balanced'),
        (cond_fwy) & (df_calc['srf'] >= 0.9),
        (cond_fwy) & (df_calc['srf'] >= 0.75) & (df_calc['srf'] < 0.9),
        (cond_fwy) & (df_calc['srf'] < 0.75),
        (~cond_fwy) & (df_calc['srf'] >= 0.8),
        (~cond_fwy) & (df_calc['srf'] >= 0.65) & (df_calc['srf'] < 0.8),
        (~cond_fwy) & (df_calc['srf'] < 0.65)
    ]
    choices_cong = ['Severe', 'Low', 'Moderate', 'Severe', 'Low', 'Moderate', 'Severe']
    df_calc['cong_level'] = np.select(conditions_cong, choices_cong, default='ERROR')
    
    df_result = df_calc[['tmc', 'cong_level', 'peaking_dir']].rename(columns={
        'cong_level': 'peak_cong_lev',
        'peaking_dir': 'peak_cong_prd'
    })
    
    # Clean up intermediate dfs to free up memory
    df_speed_peak.drop(columns=['tstamp', 'hour', 'peak_type', 'inv_speed'], inplace=True)
    del df_offpeak_list, df_offpeak, df_harmonic, df_peak_speeds, df_calc
    
    return df_base.merge(df_result, on='tmc', how='left')

# =============================================================================
# 7. Calculate & Aggregate PHED and PMT Metrics
# =============================================================================
def calculate_phed_metrics(df_base, df_speed, adjustment_factors, network_name, year):
    df_monthfac, df_dowfac, df_hourfac = adjustment_factors
    
    # Compute volume and threshold metrics (safeguarding against div-by-zero for zero aadt)
    df_base['vol_dirfac'] = np.where(df_base['faciltype'] == 1, 1.0, 0.5)
    
    aadt_singl = df_base['aadt_singl'].fillna(0)
    aadt_combi = df_base['aadt_combi'].fillna(0)
    pax_aadt = np.maximum(0, df_base['aadt'] - aadt_singl - aadt_combi)
    
    df_base['avo_all'] = np.where(
        df_base['aadt'] > 0,
        ((AVO_PAX * pax_aadt) + (AVO_BUS * aadt_singl) + (AVO_TRUCK * aadt_combi)) / df_base['aadt'],
        AVO_PAX
    )
    
    df_base['speed_limit'] = np.where(df_base['f_system'].isin([1, 2]), 65, 40)
    df_base['threshold_speed'] = np.maximum(20, df_base['speed_limit'] * 0.6)
    df_base['thrshld_tt_sec'] = (df_base['Miles'] / df_base['threshold_speed']) * 3600
    df_base['facility_cat'] = np.where(df_base['f_system'].isin([1, 2]), 'Interstate', 'Non-Interstate')
    
    df_merged = df_speed.merge(df_base, on='tmc', how='inner')
    
    # Break down timestamp to match SQL logic (Sun=1, Mon=2)
    df_merged['tstamp'] = pd.to_datetime(df_merged['measurement_tstamp'])
    df_merged['month_int'] = df_merged['tstamp'].dt.month
    df_merged['dow_int'] = (df_merged['tstamp'].dt.dayofweek + 1) % 7 + 1
    df_merged['hour_int'] = df_merged['tstamp'].dt.hour
    
    df_merged['daytype'] = np.where(df_merged['dow_int'].isin([1, 7]), 'Weekend', 'Weekday')
    df_merged['funcclass'] = np.where(df_merged['f_system'].isin([1, 2]), 'Freeway', 'Non-Freeway')
    
    # Join all temporal adjustment factors
    df_merged = df_merged.merge(df_monthfac[['month_int', 'month_factor']], on='month_int', how='left')
    df_merged = df_merged.merge(df_dowfac[['dow_int', 'dow_factor']], on='dow_int', how='left')
    df_merged = df_merged.merge(
        df_hourfac[['hour_int', 'conglevel', 'peakingdir', 'daytype', 'funcclass', 'pct_daily_all']],
        left_on=['hour_int', 'peak_cong_lev', 'peak_cong_prd', 'daytype', 'funcclass'],
        right_on=['hour_int', 'conglevel', 'peakingdir', 'daytype', 'funcclass'],
        how='left'
    )
    
    # Epoch-level metric calculations
    df_merged['epoch_vol'] = (
        df_merged['aadt'] * 
        df_merged['vol_dirfac'] * 
        df_merged['month_factor'] * 
        df_merged['dow_factor'] * 
        df_merged['pct_daily_all']
    ) / 4.0
    
    df_merged['excess_delay_sec'] = np.maximum(0, df_merged['travel_time_seconds'] - df_merged['thrshld_tt_sec'])
    df_merged['epoch_delay_hours'] = df_merged['excess_delay_sec'] / 3600
    
    df_merged['epoch_phed'] = df_merged['epoch_delay_hours'] * df_merged['epoch_vol'] * df_merged['avo_all']
    df_merged['epoch_pmt'] = df_merged['epoch_vol'] * df_merged['avo_all'] * df_merged['Miles']
    
    # --- TMC-level Simple Summation ---
    df_tmc_detail = df_merged.groupby(
        ['tmc', 'Miles', 'f_system', 'faciltype', 'peak_cong_lev', 'peak_cong_prd']
    ).agg(
        Annual_PHED=('epoch_phed', 'sum'),
        Annual_PMT=('epoch_pmt', 'sum')
    ).reset_index()

    # Macro aggregation across facilities
    agg_fac = df_merged.groupby('facility_cat').agg(
        Annual_PHED=('epoch_phed', 'sum'),
        Annual_PMT=('epoch_pmt', 'sum')
    ).reset_index()
    
    total_phed = agg_fac['Annual_PHED'].sum()
    total_pmt = agg_fac['Annual_PMT'].sum()
    total_row = pd.DataFrame({'facility_cat': ['Total'], 'Annual_PHED': [total_phed], 'Annual_PMT': [total_pmt]})
    
    df_final_agg = pd.concat([agg_fac, total_row], ignore_index=True)
    df_final_agg['Network'] = network_name
    df_final_agg['Year'] = year
    df_final_agg['PHED_per_1000_PMT'] = (df_final_agg['Annual_PHED'] / df_final_agg['Annual_PMT']) * 1000
    
    cols_order = ['Year', 'Network', 'facility_cat', 'Annual_PHED', 'Annual_PMT', 'PHED_per_1000_PMT']
    
    return df_tmc_detail, df_final_agg[cols_order]

# =============================================================================
# 8. Main Execution Block
# =============================================================================
if __name__ == "__main__":
    conn_str = f"DRIVER={{ODBC Driver 17 for SQL Server}};SERVER={SERVER_NAME};DATABASE={DB_NAME};Trusted_Connection=yes"
    quoted_conn = urllib.parse.quote_plus(conn_str)
    engine = sqla.create_engine(f"mssql+pyodbc:///?odbc_connect={quoted_conn}")
    
    # Spin up the Excel writer for TMC details
    excel_writer = pd.ExcelWriter(OUTPUT_EXCEL, engine="openpyxl")
    
    df_cmp_gis_base = load_cmp_gis_base(CMP_GIS_PATH)
    temporal_factors = get_volume_adjustment_factors(engine)
    
    for current_year in YEARS_TO_ANALYZE:
        print(f"\n========== Processing Year: {current_year} ==========")
        
        df_nhs_base_raw, df_cmp_base_raw = process_yearly_base_tables(engine, current_year, df_cmp_gis_base)
        
        tmc_nhs = set(df_nhs_base_raw['tmc'].dropna().unique())
        tmc_cmp = set(df_cmp_base_raw['tmc'].dropna().unique())
        global_tmc_list = list(tmc_nhs.union(tmc_cmp))
        
        df_speed_data = fetch_phed_speed_data(engine, current_year, global_tmc_list)
        
        if df_speed_data.empty:
            print(f"[{current_year}] WARNING: No speed data found. Skipping.")
            continue
            
        # Dynamically compute congestion levels and peak directions
        df_nhs_base = compute_congestion_profiles(engine, current_year, list(tmc_nhs), df_nhs_base_raw, df_speed_data)
        df_cmp_base = compute_congestion_profiles(engine, current_year, list(tmc_cmp), df_cmp_base_raw, df_speed_data)
        
        # Extract detail and summary level metrics
        df_nhs_detail, df_nhs_summary = calculate_phed_metrics(df_nhs_base, df_speed_data, temporal_factors, "NHS", current_year)
        df_cmp_detail, df_cmp_summary = calculate_phed_metrics(df_cmp_base, df_speed_data, temporal_factors, "CMP", current_year)
        
        # --- Detail Merge & Output Logic ---
        # Stack df_cmp_detail first so drop_duplicates preserves the CMP-side GIS backfill
        df_detail = pd.concat([df_cmp_detail, df_nhs_detail], ignore_index=True).drop_duplicates(subset=['tmc']).copy()
        
        # Flag CMP network links using the pre-built set
        df_detail['CMP2024'] = df_detail['tmc'].apply(lambda x: 1 if x in tmc_cmp else 0)
        
        # Reorder columns: slide CMP2024 right after TMC
        cols = df_detail.columns.tolist()
        cols.insert(1, cols.pop(cols.index('CMP2024')))
        df_detail = df_detail[cols]
        
        # Write out to the yearly tab
        df_detail.to_excel(excel_writer, sheet_name=str(current_year), index=False)
        print(f"[{current_year}] TMC level detail successfully written to tab '{current_year}'.")

        # Print yearly summary to console
        df_yearly_summary = pd.concat([df_nhs_summary, df_cmp_summary], ignore_index=True)
        print(f"\n--- {current_year} PHED Performance Metrics ---")
        print(df_yearly_summary.to_string(index=False, float_format=lambda x: f"{x:,.2f}"))
        
        # Memory cleanup loop
        del df_speed_data, df_nhs_base, df_cmp_base, df_nhs_summary, df_cmp_summary, df_yearly_summary
        del df_nhs_detail, df_cmp_detail, df_detail
        gc.collect()

    # Save and close out the Excel file
    excel_writer.close()
    print(f"\n[Success] All TMC-level PHED & PMT details saved to {OUTPUT_EXCEL}")