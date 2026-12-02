

'''

LOTTR = Level of Travel Time Reliability
PHED = Person Hours of Delay
TTTR = Truck Travel Time Reliability
AVO = Average Vehicle Occupancy

'''


## QUESTIONS:
# Why does 2024 have specific use-cases?  I'm guessing this is specifically for the 2024 CMP, but wanted to double check

from pathlib import Path
import pandas as pd
from tqdm import tqdm
import urllib
import sqlalchemy as sqla
from arcgis.features import GeoAccessor
import gc
import time

import sys
sys.path.append(str(Path(__file__).parent))
import network
import lottr
import phed
import tttr





SERVER_NAME = 'SQL-SVR'
DB_NAME = 'NPMRDS'
PATH_OUT=r'I:\Projects\Josh\Regional Monitoring\Congestion\pm3'


YEARS_TO_ANALYZE = [2017, 2018, 2019, 2020, 2021, 2022, 2023, 2024] # Takes 2 hours
# YEARS_TO_ANALYZE = [2025]

year_min_wkbk = 2017
year_min = pd.Series(YEARS_TO_ANALYZE).min()
year_max = pd.Series(YEARS_TO_ANALYZE).max()


if __name__ == "__main__":
    
    ## (1) Import the expanded TMC network (if available)
    conn_str = f"DRIVER={{ODBC Driver 17 for SQL Server}};SERVER={SERVER_NAME};DATABASE={DB_NAME};Trusted_Connection=yes"
    quoted_conn = urllib.parse.quote_plus(conn_str)
    engine = sqla.create_engine(f"mssql+pyodbc:///?odbc_connect={quoted_conn}")
    
    dict_missing_tmcs = {}
    master_summary_list = []
    
    temporal_factors = phed.get_volume_adjustment_factors(engine)
    
    for current_year in YEARS_TO_ANALYZE:

        print(f"\n========== Processing Year: {current_year} ==========")
        
        ## (2) Process the expanded TMC network
        # Import the yearly aadt data
        # Join to the latest expanded TMC network (if geometries available)
        # Import speed data (previously manually downloaded from the Massive Data Downloader)
        # PM3 Calculations

        df_nhs = network.load_base_table(engine, current_year)            
        global_tmc_list = list(set(df_nhs['tmc'].dropna().unique()))
        
        if not global_tmc_list:
            print(f"[{current_year}] WARNING: No valid interstate TMCs detected. Skipping.")
            continue

        pm3s = ['LOTTR', 'PHED', 'TTTR']

        for pm in pm3s:

            print(f'\n{pm}')
            if pm in ['LOTTR', 'PHED']:
                df_speed_data = network.fetch_speed_data(engine, current_year, global_tmc_list)
                if df_speed_data.empty:
                    print(f"[{current_year}] WARNING: No speed data found. Skipping metric calculation.")
                    continue
                if pm=='LOTTR':
                    df_speed_lottr = df_speed_data[df_speed_data['measurement_tstamp'].dt.hour.isin(range(6, 20))]
                    df_global_lottr = lottr.calculate_lottr(df_speed_lottr)
                    df_nhs_final, df_nhs_summary = lottr.calculate_person_miles(df_nhs, df_global_lottr, "NHS", current_year)
                if pm=='PHED':
                    df_speed_phed = df_speed_data[
                                                    (df_speed_data['measurement_tstamp'].dt.dayofweek < 5) &
                                                    (df_speed_data['measurement_tstamp'].dt.hour.isin(range(6, 10)) |
                                                    df_speed_data['measurement_tstamp'].dt.hour.isin(range(15, 19)))
                                                ]
                    df_nhs = phed.compute_congestion_profiles(engine, current_year, list(global_tmc_list), df_nhs, df_speed_phed)
                    df_nhs_final, df_nhs_summary = phed.calculate_phed_metrics(df_nhs, df_speed_phed, temporal_factors, "NHS", current_year)
            if pm=='TTTR':
                del df_speed_data
                df_speed_data = tttr.fetch_truck_speed_data(engine, current_year, global_tmc_list)
                if df_speed_data.empty:
                    print(f"[{current_year}] WARNING: No speed data found. Skipping metric calculation.")
                    continue
                df_nhs = df_nhs[
                                (df_nhs['f_system'] == 1) & 
                                (df_nhs['isprimary'] == 1) & 
                                (df_nhs['faciltype'].isin([1, 2, 6]))
                            ].copy()
                df_global_tttr = tttr.calculate_tttr(df_speed_data)
                df_nhs_final, df_nhs_summary = tttr.calculate_system_tttr(df_nhs, df_global_tttr, "NHS", current_year)

            df_nhs_final = df_nhs_final.drop_duplicates(subset=['tmc']).copy()
            excel_output = Path(PATH_OUT)/f"{pm}_TMC_Details_{year_min_wkbk}_{year_max}.xlsx"
            with pd.ExcelWriter(excel_output, engine="openpyxl", mode='a', if_sheet_exists='replace') as writer:
                df_nhs_final.to_excel(writer, sheet_name=str(current_year), index=False)
            print(f"[{current_year}] TMC level detail successfully written to tab '{current_year}'.")

            print(f"\n--- {current_year} PHED Performance Metrics ---")
            print(df_nhs_summary.to_string(index=False, float_format=lambda x: f"{x:,.2f}"))
            master_summary_list.append(df_nhs_summary)

            del df_nhs_final, df_nhs_summary
            if pm=='LOTTR':
                del df_global_lottr, df_speed_lottr
            if pm == 'PHED':
                del df_speed_phed
            if pm=='TTTR':
                del df_global_tttr
            gc.collect()

            print(f"\n[Success] TMC-level {pm} details saved to {excel_output} for the year {current_year}")
        
        del df_speed_data
        gc.collect()

    if master_summary_list:
        df_master_summary = pd.concat(master_summary_list, ignore_index=True)
        
        print(f"\n============== Missing TMC Log ({year_min}-{year_max}) ==============")
        for y, tmc_lst in dict_missing_tmcs.items():
            print(f"Year {y}: {len(tmc_lst)} missing TMCs (e.g., {tmc_lst[:3]}...)")
            
        print(f"\n============== Final Performance Calculation Summary ({year_min}-{year_max}) ==============")
        print(df_master_summary.to_string(index=False))
    else:
        print("\nNo data generated for the defined years.")
