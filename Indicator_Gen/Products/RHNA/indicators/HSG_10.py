

import numpy as np
import pandas as pd
from pathlib import Path
from tqdm import tqdm
import time
from IPython.display import display
import sys
sys.path.append(str(Path(__file__).parent.parent/'config'))
import rhna


ZILLOW_MAX_YEAR=2025
MAX_ACS_YEAR=2024

def extrapolate_weights(df):
    dfs = [df]

    df_acs_min = df[df["Year"] == 2009]
    for year in range(2000, 2009):
        df_temp = df_acs_min.copy()
        df_temp["Year"] = year
        dfs.append(df_temp)

    df_acs_max = df[df["Year"] == MAX_ACS_YEAR]
    for year in range(MAX_ACS_YEAR, MAX_ACS_YEAR+5):
        df_temp = df_acs_max.copy()
        df_temp["Year"] = year
        dfs.append(df_temp)

    return pd.concat(dfs, ignore_index=True)

yaml_file = rhna.load_yaml()

PATH_DATA = Path(yaml_file['Path_Data'])
INDICATOR = Path(__file__).stem
params = yaml_file[INDICATOR]


FILE_AREA = Path(__file__).parent.parent.parent.parent / 'config' / 'area_codes.xlsx'
FILE_ZORI_CITIES = PATH_DATA / 'City_zori_uc_sfrcondomfr_sm_month.csv'
FILE_ZORI_COUNTIES = PATH_DATA / 'County_zori_uc_sfrcondomfr_sm_month.csv'

FILE_WEIGHTS_CDP = Path(r'I:\Projects\Josh\Regional Monitoring\weights') / 'Total_Households Places ACS5.xlsx'  
FILE_WEIGHTS_COUNTIES = Path(r'I:\Projects\Josh\Regional Monitoring\weights') / 'Total_Households Counties ACS5.xlsx'


if __name__ == '__main__':

    df_codes = pd.read_excel(FILE_AREA, sheet_name='CDPcodes')

    df_places   = pd.read_csv(FILE_ZORI_CITIES)
    df_counties = pd.read_csv(FILE_ZORI_COUNTIES)

    df_w_cities   = pd.read_excel(FILE_WEIGHTS_CDP)
    df_w_counties = pd.read_excel(FILE_WEIGHTS_COUNTIES)

    df_w_cities   = extrapolate_weights(df_w_cities  )
    df_w_counties = extrapolate_weights(df_w_counties)


    df_codes = df_codes[df_codes['MPO'] == 'SACOG'][['NAME', 'Incorporated']].drop_duplicates().rename(columns={'NAME':'Geography'}).reset_index(drop=True)
    df_codes['Geography'] = df_codes['Geography'].str.replace(r"( city| CDP| town)$", '', regex=True)

    df_w_cities = df_w_cities[df_w_cities['Race/Ethnicity'] == 'All'][['NAME', 'Year', 'Households']].rename(columns={'NAME':'Geography'})

    df_places = (
                    df_places
                            [df_places['CountyName'].isin(['El Dorado County', 'Placer County', 'Sacramento County', 'Sutter County', 'Yolo County', 'Yuba County'])]
                            .drop(columns=['RegionID', 'SizeRank', 'RegionType', 'StateName', 'State', 'Metro'])
                            .melt(id_vars=['RegionName', 'CountyName'], var_name='date_', value_name='ZORI')
                            .rename(columns={'RegionName':'Geography'})
                            .merge(df_codes, on='Geography', how='left')
                )
    df_places['Year'] = pd.to_datetime(df_places['date_']).dt.year
    df_places = (
                    df_places
                            [df_places['Year']<=ZILLOW_MAX_YEAR]
                            .drop(columns=['date_'])
                            .merge(df_w_cities, on=['Geography', 'Year'], how='left')
                            .dropna(subset=['Households', 'ZORI'])
                            .reset_index(drop=True)
            )
    df_places.loc[df_places['Incorporated'] != 'Yes', 'Geography'] = 'Unincorporated'

    def wm(x):
        return np.average(x, weights = df_places.loc[x.index, "Households"])
    df_places = (
                df_places
                        .groupby(['CountyName', 'Geography', 'Year'], as_index=False)
                        .agg(ZORI=('ZORI', wm))
                        .sort_values(['CountyName', 'Geography', 'Year'], ascending=[True, True, True])
                        .reset_index(drop=True)
            )

    df_w_counties = df_w_counties[df_w_counties['Race/Ethnicity'] == 'All']
    df_w_counties = df_w_counties[['County Name', 'Year', 'Households']].rename(columns={'County Name':'Geography'})
    df_w_counties['Geography'] = df_w_counties['Geography'] + ' County'

    df_counties = (
                    df_counties
                            [df_counties['RegionName'].isin(['El Dorado County', 'Placer County', 'Sacramento County', 'Sutter County', 'Yolo County', 'Yuba County'])]
                            .drop(columns=['RegionID', 'SizeRank', 'RegionType', 'StateName', 'State', 'Metro', 'StateCodeFIPS', 'MunicipalCodeFIPS'])
                            .melt(id_vars=['RegionName'], var_name='date_', value_name='ZORI')
                            .rename(columns={'RegionName':'Geography'})
                )
    df_counties['Year'] = pd.to_datetime(df_counties['date_']).dt.year

    df_counties = (
                    df_counties
                            [df_counties['Year']<=ZILLOW_MAX_YEAR]
                            .drop(columns=['date_'])
                            .merge(df_w_counties, on=['Geography', 'Year'], how='left')
                            .dropna(subset=['Households', 'ZORI'])
                            .reset_index(drop=True)
                )
    df_mpo = df_counties.copy()

    def wm(x):
        return np.average(x, weights = df_counties.loc[x.index, "Households"])
    df_counties = (
                    df_counties
                            .groupby(['Geography', 'Year'], as_index=False)
                            .agg(ZORI=('ZORI', wm))
                            .sort_values(['Geography', 'Year'], ascending=[True, True])
                            .reset_index(drop=True)
                )

    def wm(x):
        return np.average(x, weights = df_mpo.loc[x.index, "Households"])
    df_mpo = (
                df_mpo
                        .groupby(['Year'], as_index=False)
                        .agg(ZORI=('ZORI', wm))
                        .sort_values(['Year'], ascending=[True])
                        .reset_index(drop=True)
            )
    df_mpo['Geography'] = 'SACOG Region'

    counties = list(df_places['CountyName'].unique())

    for county in counties:
        
        print('\n'*2)
        print(county)
        time.sleep(2)

        df_counties_sub = df_counties[df_counties['Geography'] == county]

        df_places_sub = df_places[df_places['CountyName'] == county].drop('CountyName', axis=1)
        jurisdictions = df_places_sub['Geography'].unique()
        
        for jurisdiction in tqdm(jurisdictions, position=0):

            tqdm.write(jurisdiction)

            df_prod = (
                        pd.concat([df_places_sub[df_places_sub['Geography'] == jurisdiction], df_counties_sub, df_mpo])
                                .pivot_table(index=['Year'], columns='Geography', values='ZORI')
                                .reset_index()
                    )
            df_prod = df_prod[['Year', jurisdiction, county, 'SACOG Region']]
            if jurisdiction == 'Sacramento':
                display(df_prod.head())

            df_plot = pd.concat([df_places_sub[df_places_sub['Geography'] == jurisdiction], df_counties_sub, df_mpo])
            df_plot = df_plot.rename(columns={'ZORI':'Median Contract Rent (ZORI)'})

            fig = rhna.make_fig(INDICATOR, params, df_plot, county, jurisdiction)
            rhna.plot_rhna(fig, county, jurisdiction, INDICATOR, params)
            rhna.export_rhna(county, jurisdiction, INDICATOR, params, df_prod)

