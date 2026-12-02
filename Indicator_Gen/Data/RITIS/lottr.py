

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
    
    df_final = calc_avo_all(df_final)
    
    aadt_total = df_final['aadt'].fillna(0)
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