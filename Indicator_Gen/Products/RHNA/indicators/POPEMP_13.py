

import pandas as pd
from pathlib import Path
from tqdm import tqdm
import time
import io
from IPython.display import display

import sys
sys.path.append(str(Path(__file__).parent.parent/'config'))
import rhna

def re_remove_pre(x, exp = '('):
    try:
        x = str(x.split(exp, 1)[1])
    except Exception as e:
        e
    return x


yaml_file = rhna.load_yaml()
PATH_DATA = Path(yaml_file['Path_Data'])
INDICATOR = Path(__file__).stem
params = yaml_file[INDICATOR]


PATH_WAC = Path(r'D:\Regional Monitoring\Data\Census\LEHD\LODES\WAC')

FILE_LODES = Path(r'I:\Projects\Josh\Regional Monitoring\Task 9. Collect new data\Census\LEHD\LODES') / 'LEHD_LODESmappings.xlsx'
FILE_CW = Path(r'I:\Projects\Josh\Geospatial Data') / 'crosswalks' / 'Census_2020_BG_Jurisdiction.csv'
FILE_DOF = Path.home(r'I:\Projects\Josh\Regional Monitoring\Task 9. Collect new data\DOF') / 'DOF_E5_and_E8_Jurisdictions.xlsx'

BASE_YEAR = 2020
END_YEAR = 2023


if __name__ == '__main__':

    # Mapping - Block Group to Census Designated Places mapping
    df_map = pd.read_csv(FILE_CW)
    df_map = df_map[['Geographic_Code_Identifier', 'JURIS', 'COUNTY']]
    df_map['Geographic_Code_Identifier'] = df_map['Geographic_Code_Identifier'].astype('str')

    # WAC job sector code to description mapping
    df_lodes = pd.read_excel(FILE_LODES, sheet_name='WAC')
    df_lodes = df_lodes[['Variable', 'Explanation']].rename(columns={'Variable':'job_sector_code', 'Explanation':'Desc'})

    job_sectors = ['CNS01', 'CNS02', 'CNS03', 'CNS04', 'CNS05', 'CNS06', 'CNS07', 'CNS08', 'CNS09', 'CNS10', 'CNS11', 'CNS12', 'CNS13', 'CNS14', 'CNS15', 'CNS16', 'CNS17', 'CNS18', 'CNS19', 'CNS20']


    print('\n\nImporting Workplace Area Characteristic (WAC) data by year from zip files stored online found here:  https://lehd.ces.census.gov/data/lodes/LODES8/ca/wac/\n')

    years = range(BASE_YEAR, END_YEAR+1, 1)


    list_df = []

    for year in tqdm(years):

        file_wac = PATH_WAC/f'LEHD_LODES_WAC_CA_S000_JT00_{year}.csv'
        if file_wac.is_file():
            df = pd.read_csv(file_wac)
        else:
            url = f'https://lehd.ces.census.gov/data/lodes/LODES8/ca/wac/ca_wac_S000_JT00_{year}.csv.gz'
            data = rhna.import_gz_from_url(url)
            df = pd.read_csv(io.StringIO(data.decode('utf-8')))
            df['Year'] = year
            df.to_csv(file_wac, index=False)
        
        df['block_group'] = df['w_geocode'].astype('str')
        df['block_group'] = df['block_group'].str[0:11]
        df = (
                df[df['block_group'].isin(df_map['Geographic_Code_Identifier'].unique())]
                    .merge(df_map, left_on='block_group', right_on='Geographic_Code_Identifier')
                    .drop(columns=['w_geocode', 'createdate', 'block_group', 'Geographic_Code_Identifier'])
                    .groupby(['Year', 'COUNTY', 'JURIS'], as_index=False).sum()
                    .melt(id_vars=['Year', 'COUNTY', 'JURIS'], var_name='job_sector_code', value_name='num_jobs')
                    .merge(df_lodes, on='job_sector_code', how='left')
            )
        df = df[df['job_sector_code'].isin(job_sectors)].reset_index(drop=True)
        df = df.groupby(['Year', 'COUNTY', 'JURIS'], as_index=False)['num_jobs'].sum()

        df.loc[df['JURIS'].str.contains('County'), 'JURIS'] = 'Unincorporated'

        list_df.append(df)
        time.sleep(1)

    df = pd.concat(list_df)
    df = df.reset_index(drop=True)


    ## Import DOF data by jurisdiction
    ## Merge number of occupied households onto jobs data
    ## Divide jobs data by number of occupied households
    ## Plot that ratio on a line chart comparing jurisdiction to county to region

    df_dof = pd.read_excel(FILE_DOF)
    breakpoint()
    df_dof = df_dof[df_dof['County'].isin(['El Dorado', 'Placer', 'Sacramento', 'Sutter', 'Yolo', 'Yuba'])]
    df_dof['Jurisdiction'] = df_dof['Jurisdiction'].str.replace(' Town', '')
    df_dof = df_dof[['County', 'Jurisdiction', 'Year', 'Occupied']]
    df_dof = df_dof.rename(columns={'County':'COUNTY', 'Jurisdiction':'JURIS'})
    df_dof.loc[df_dof['JURIS'] == 'Yuba', 'JURIS'] = 'Yuba City'
    df_dof = df_dof.reset_index(drop=True)


    df = df.merge(df_dof, on=['COUNTY', 'JURIS', 'Year'], how='left')

    df_places   = df.copy()
    df_counties = df.groupby(['Year', 'COUNTY'], as_index=False).agg(num_jobs=('num_jobs', 'sum'), Occupied=('Occupied', 'sum'))
    df_mpo      = df.groupby(['Year',         ], as_index=False).agg(num_jobs=('num_jobs', 'sum'), Occupied=('Occupied', 'sum'))

    df_places  ['Ratio'] = df_places  ['num_jobs'] / df_places  ['Occupied']
    df_counties['Ratio'] = df_counties['num_jobs'] / df_counties['Occupied']
    df_mpo     ['Ratio'] = df_mpo     ['num_jobs'] / df_mpo     ['Occupied']
    df_mpo['Geography'] = 'SACOG Region'

    df_places   = df_places  .drop(['num_jobs', 'Occupied'], axis=1).rename(columns={'JURIS':'Geography' })
    df_counties = df_counties.drop(['num_jobs', 'Occupied'], axis=1).rename(columns={'COUNTY':'Geography'})
    df_mpo      = df_mpo     .drop(['num_jobs', 'Occupied'], axis=1)


    print()
    print('Data for all years: ')
    display(df_places.head())

    counties = df_counties['Geography'].unique()

    for county in counties:

        print('\n'*2)
        print(county)
        time.sleep(1)

        df_places_sub   = df_places  [df_places  ['COUNTY'   ] == county].drop('COUNTY', axis=1)
        df_counties_sub = df_counties[df_counties['Geography'] == county]
        df_counties_sub['Geography'] = df_counties_sub['Geography'] + ' County'
        
        jurisdictions = df_places_sub['Geography'].unique()

        for jurisdiction in tqdm(jurisdictions):
            tqdm.write(jurisdiction)

            df_prod = pd.concat([df_places_sub[df_places_sub['Geography'] == jurisdiction], df_counties_sub, df_mpo])
            df_plot = df_prod.copy()

            df_prod = df_prod.pivot_table(index='Year', columns='Geography', values='Ratio').reset_index()
            df_prod = df_prod[['Year', jurisdiction, f'{county} County', 'SACOG Region']]

            fig = rhna.make_fig(INDICATOR, params, df_plot, county, jurisdiction)
            rhna.plot_rhna(fig, county, jurisdiction, INDICATOR, params)
            rhna.export_rhna(county, jurisdiction, INDICATOR, params, df_prod)
