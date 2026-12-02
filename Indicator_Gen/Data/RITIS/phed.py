

import pandas as pd
import numpy as np
from tqdm import tqdm

AVO_PAX = 1.7
AVO_TRUCK = 1.0
AVO_BUS = 7.7

def calc_avo_all(df):

    aadt_total = df['aadt'      ].fillna(0)
    aadt_singl = df['aadt_singl'].fillna(0)
    aadt_combi = df['aadt_combi'].fillna(0)
    pax_aadt = np.maximum(0, aadt_total - aadt_singl - aadt_combi)
    
    df['avo_all'] = np.where(
        aadt_total > 0,
        ((AVO_PAX * pax_aadt) + (AVO_BUS * aadt_singl) + (AVO_TRUCK * aadt_combi)) / aadt_total,
        AVO_PAX
    )

    return df




# =============================================================================
# 4. Volume Adjustment Factors Loading
# =============================================================================
def get_volume_adjustment_factors(engine):
    tqdm.write("Loading volume adjustment factor tables from SQL...")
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
    tqdm.write(f"[{year}] Pulling MAP-21 peak hour slices from {speed_table}...")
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
    tqdm.write(f"[{year}] Calculating dynamic congestion levels and peak directions...")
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
    
    df_base = calc_avo_all(df_base)
    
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
