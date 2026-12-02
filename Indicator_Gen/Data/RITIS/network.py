

import pandas as pd
import time
from tqdm import tqdm

## TODO:  The CMP base network would be replaced with the latest expanded TMC network?

## Necessary just for the Web maps ---

# def load_cmp_gis_base(path): 
#     # Can replace with the expanded TMC network, CMP network is a subset of the expanded TMC network
#     # INRIX shapefile may have some missing segments, volume filled in with CMP network data
#     # 
#     """
#     Read the 2024 CMP GIS layer once to serve as the topology dictionary and fallback pool.

#     Will be replaced with the latest expanded TMC network geometries (for web mapping)

#     """
#     print("\n\nInitializing GIS base layer for CMP definition and 2024 fallback...")
#     df_cmp_raw = pd.DataFrame.spatial.from_featureclass(path)
#     df_cmp_raw.columns = [col.lower() for col in df_cmp_raw.columns]
    
#     df_cmp_base = df_cmp_raw[df_cmp_raw['cmp2024_all'] == 1].copy() # TODO: change 2024 to year_max?
#     df_cmp_base = df_cmp_base.rename(columns={
#         'faciltype': 'faciltype_gis',
#         'aadt2024': 'aadt2024_gis',
#         'aadt_singl2024': 'aadt_singl2024_gis',
#         'aadt_combi2024': 'aadt_combi2024_gis'
#     })
    
#     keep_cols = ['tmc', 'faciltype_gis', 'aadt2024_gis', 'aadt_singl2024_gis', 'aadt_combi2024_gis']
#     return df_cmp_base[keep_cols]



## Necessary for PM3 calculations ----


'''
Loading AADT data for all TMCs
Loading Speed data for all TMCs
'''

# TMC network table should have start/end coordinates to break things out be jurisdiction/county if needed

def load_base_table(engine, year):
    
    '''
    Data downloaded from the NPMRDS Massive Data Downloader
    Includes TMCs from the expanded network
    '''

    table_name = f"npmrds_{year}_all_tmcs_txt" if year <= 2019 else f"npmrds_{year}_alltmc_txt"
    print(f"[{year}] Loading SQL base attributes from {table_name}...")
    
    query_sql = f"""
        SELECT
            tmc, miles, faciltype, f_system, nhs, isprimary, 
            aadt, aadt_singl, aadt_combi
        FROM {table_name}
    """
    df_sql = pd.read_sql_query(sql=query_sql, con=engine)
    df_sql.columns = [col.lower() for col in df_sql.columns]

    df_nhs = df_sql[(df_sql['nhs'] > 0) & (df_sql['isprimary'] == 1)].copy() # Deduplicates links stacked on top of each other
    keep_cols = ['tmc', 'miles', 'faciltype', 'f_system', 'aadt', 'aadt_singl', 'aadt_combi', 'isprimary']
    df_nhs = df_nhs[keep_cols].rename(columns={'miles': 'Miles'})

    return df_nhs


def fetch_speed_data(engine, year, tmc_list):
    """
    Extract travel speed data in chunks from the paxtruck_comb table by year.
    """
    start_time = time.time()
    speed_table = f"npmrds_{year}_alltmc_paxtruck_comb"
    print(f"[{year}] Pulling travel time slices from {speed_table}...")
    df_speed_list = []
    chunk_size = 500

    for i in tqdm(range(0, len(tmc_list), chunk_size)):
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
        """
        df_chunk = pd.read_sql_query(sql=query_speed, con=engine)
        df_speed_list.append(df_chunk)

    df_speeds = pd.concat(df_speed_list, ignore_index=True) if df_speed_list else pd.DataFrame()
    print(f"It took --- {round((time.time() - start_time)/60, 1)} minutes ---\n")

    return df_speeds





# df_sql = load_base_table(engine, year)
# df_nhs = df_sql[(df_sql['nhs'] > 0) & (df_sql['isprimary'] == 1)].copy()
# Probably just need these lines here^

# def process_base_table(engine, year, df_cmp_gis):
#     """
#     Extract base attributes from SQL by year, applying cleaning and fallback logic.
#     Process CMP network
#     Process NHS network (syncing GIS backfill for overlapping links)
#     """
#     df_sql = load_base_table(engine, year)

#     # --- Process CMP Network --- TODO: I think I can get rid of the CMP network related business?
#     df_cmp_merged = df_cmp_gis.merge(df_sql, on='tmc', how='left')
#     missing_tmcs = df_cmp_merged[df_cmp_merged['miles'].isnull()]['tmc'].tolist()
    
#     df_cmp_valid = df_cmp_merged.dropna(subset=['miles']).copy()
#     df_cmp_valid['isprimary'] = df_cmp_valid['isprimary'].fillna(1)
#     df_cmp_base   = df_cmp_base[df_cmp_base['isprimary'] == 1].copy()
#     df_cmp_valid['faciltype'] = df_cmp_valid['faciltype'].fillna(df_cmp_valid['faciltype_gis'])
#     # TODO:
#     # Why do missing values represent primary i.e. isprimary=1? - Manually checked by Eason
#     # Setting isprimary==1 deduplicates the data (duplicated links found in the raw data, links that are geographically overlapping each other representing the same segment)

#     # TODO:
#     # Eason filling in gaps that he found for the year 2024, likely also an issue for previous years with missing INRIX data, but who has the time to do that
#     # We should maybe reach out to INRIX
#     if year == 2024:
#         df_cmp_valid['aadt'      ] = df_cmp_valid['aadt'      ].fillna(df_cmp_valid['aadt2024_gis'      ])
#         df_cmp_valid['aadt_singl'] = df_cmp_valid['aadt_singl'].fillna(df_cmp_valid['aadt_singl2024_gis'])
#         df_cmp_valid['aadt_combi'] = df_cmp_valid['aadt_combi'].fillna(df_cmp_valid['aadt_combi2024_gis'])
        
#     # --- Process NHS Network (syncing GIS backfill for overlapping links) ---
#     if year == 2024:
#         df_nhs = df_nhs.merge(df_cmp_gis, on='tmc', how='left')
#         df_nhs['faciltype' ] = df_nhs['faciltype' ].fillna(df_nhs['faciltype_gis'     ])
#         df_nhs['aadt'      ] = df_nhs['aadt'      ].fillna(df_nhs['aadt2024_gis'      ])
#         df_nhs['aadt_singl'] = df_nhs['aadt_singl'].fillna(df_nhs['aadt_singl2024_gis'])
#         df_nhs['aadt_combi'] = df_nhs['aadt_combi'].fillna(df_nhs['aadt_combi2024_gis'])

#     # Quick fix: swap out NaN truck volumes for 2024 with 0s so we don't get NaN downstream when subtracting
#     for df_net in [df_nhs, df_cmp_valid]:
#         df_net['aadt_singl'] = df_net['aadt_singl'].fillna(0)
#         df_net['aadt_combi'] = df_net['aadt_combi'].fillna(0)
        
#     keep_cols = ['tmc', 'miles', 'faciltype', 'f_system', 'aadt', 'aadt_singl', 'aadt_combi', 'isprimary']
#     df_cmp_final = df_cmp_valid[keep_cols].rename(columns={'miles': 'Miles'})
#     df_nhs_final = df_nhs      [keep_cols].rename(columns={'miles': 'Miles'})
    
#     return df_nhs_final, df_cmp_final, missing_tmcs