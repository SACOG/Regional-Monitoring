
import numpy as np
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
        print(f"Quite exceptional! {e}")
    return x


yaml_file = rhna.load_yaml()

PATH_DATA = Path(yaml_file['Path_Data'])
INDICATOR = Path(__file__).stem
params = yaml_file[INDICATOR]
PATH_OUT = Path.home() / 'Documents' / 'Projects' / 'Local' / 'RHNA' / 'Final Products'

PATH_RAC = Path(r'P:\Data\Census\LEHD\LODES\RAC')
PATH_WAC = Path(r'P:\Data\Census\LEHD\LODES\WAC')

FILE_LODES = Path(r'P:\Data\Census\LEHD\LODES') / 'LEHD_LODESmappings.xlsx'
FILE_CW = Path(r'I:\Projects\Josh\Geospatial Data') / 'crosswalks' / 'Census_2020_BG_Jurisdiction.csv'

BASE_YEAR = 2002 # 2002
END_YEAR = 2023



if __name__ == '__main__':

    # Mapping - Block Group to Census Designated Places mapping
    df_map = pd.read_csv(FILE_CW)
    df_map = df_map[['Geographic_Code_Identifier', 'JURIS', 'COUNTY']]
    df_map['Geographic_Code_Identifier'] = df_map['Geographic_Code_Identifier'].astype('str')

    # Mapping - WAC job sector code to description mapping
    df_lodes = pd.read_excel(FILE_LODES, sheet_name='WAC')
    df_lodes = df_lodes[['Variable', 'Explanation']].rename(columns={'Variable':'job_sector_code', 'Explanation':'Desc'})

    job_sectors = ['CE01', 'CE02', 'CE03']

    years = range(BASE_YEAR, END_YEAR+1, 1)

    print('\n'*2)
    print('Importing Workplace Area Characteristic (WAC) data by year from zip files stored online found here:  https://lehd.ces.census.gov/data/lodes/LODES8/ca/wac/')
    print()

    list_df_wac = []

    for year in tqdm(years):

        file_wac = PATH_WAC/f'LEHD_LODES_WAC_CA_S000_JT00_{year}.csv'
        if file_wac.is_file():
            df_wac = pd.read_csv(file_wac)
        else:
            url = f'https://lehd.ces.census.gov/data/lodes/LODES8/ca/wac/ca_wac_S000_JT00_{year}.csv.gz'
            data = rhna.import_gz_from_url(url)
            df_wac = pd.read_csv(io.StringIO(data.decode('utf-8')))
            df_wac['Year'] = year
            df_wac.to_csv(file_wac, index=False)
        
        df_wac['block_group'] = df_wac['w_geocode'].astype('str')
        df_wac['block_group'] = df_wac['block_group'].str[0:11]
        df_wac = df_wac[df_wac['block_group'].isin(df_map['Geographic_Code_Identifier'].unique())]
        df_wac = df_wac.merge(df_map, left_on='block_group', right_on='Geographic_Code_Identifier')
        df_wac = df_wac.drop(['w_geocode', 'createdate', 'block_group', 'Geographic_Code_Identifier'], axis=1)
        df_wac = df_wac.groupby(['Year', 'COUNTY', 'JURIS'], as_index=False).sum()
        df_wac = df_wac.melt(id_vars=['Year', 'COUNTY', 'JURIS'], var_name='job_sector_code', value_name='num_jobs_wac')
        df_wac = df_wac.merge(df_lodes, on='job_sector_code', how='left')
        df_wac = df_wac[df_wac['job_sector_code'].isin(job_sectors)].reset_index(drop=True)

        conditions = [
            df_wac['Desc'].isin(['Number of jobs with earnings $1250/month or less'])
            , df_wac['Desc'].isin(['Number of jobs with earnings $1251/month to $3333/month'])
            , df_wac['Desc'].isin(['Number of jobs with earnings greater than $3333/month'])
        ]

        choices = ['Earnings &#36;1,250/month or less', 'Earnings &#36;1,251/month to &#36;3,333/month', 'Earnings greater than &#36;3,333/month']
        df_wac['Wage Group'] = np.select(conditions, choices, default='No')

        df_wac = df_wac.groupby(['Year', 'COUNTY', 'JURIS', 'Wage Group'], as_index=False)['num_jobs_wac'].sum()
        df_wac.loc[df_wac['JURIS'].str.contains('County'), 'JURIS'] = 'Unincorporated'

        list_df_wac.append(df_wac)
        time.sleep(1)

    df_wac = pd.concat(list_df_wac)
    df_wac = df_wac.reset_index(drop=True)


    print('\n'*2)
    print('Importing Residential Area Characteristic (RAC) data by year from zip files stored online found here:  https://lehd.ces.census.gov/data/lodes/LODES8/ca/rac/')
    print()

    list_df_rac = []

    for year in tqdm(years):

        file_rac = PATH_RAC/f'LEHD_LODES_RAC_CA_S000_JT00_{year}.csv'
        if file_rac.is_file():
            df_rac = pd.read_csv(file_rac)
        else:
            url = f'https://lehd.ces.census.gov/data/lodes/LODES8/ca/rac/ca_rac_S000_JT00_{year}.csv.gz'
            data = rhna.import_gz_from_url(url)
            df_rac = pd.read_csv(io.StringIO(data.decode('utf-8')))
            df_rac['Year'] = year
            df_rac.to_csv(file_rac, index=False)
        
        df_rac['block_group'] = df_rac['h_geocode'].astype('str')
        df_rac['block_group'] = df_rac['block_group'].str[0:11]
        df_rac = df_rac[df_rac['block_group'].isin(df_map['Geographic_Code_Identifier'].unique())]
        df_rac = df_rac.merge(df_map, left_on='block_group', right_on='Geographic_Code_Identifier')
        df_rac = df_rac.drop(['h_geocode', 'createdate', 'block_group', 'Geographic_Code_Identifier'], axis=1)
        df_rac = df_rac.groupby(['Year', 'COUNTY', 'JURIS'], as_index=False).sum()
        df_rac = df_rac.melt(id_vars=['Year', 'COUNTY', 'JURIS'], var_name='job_sector_code', value_name='num_jobs_rac')
        df_rac = df_rac.merge(df_lodes, on='job_sector_code', how='left')
        df_rac = df_rac[df_rac['job_sector_code'].isin(job_sectors)].reset_index(drop=True)

        conditions = [
            df_rac['Desc'].isin(['Number of jobs with earnings $1250/month or less'])
            , df_rac['Desc'].isin(['Number of jobs with earnings $1251/month to $3333/month'])
            , df_rac['Desc'].isin(['Number of jobs with earnings greater than $3333/month'])
        ]

        choices = ['Earnings &#36;1,250/month or less', 'Earnings &#36;1,251/month to &#36;3,333/month', 'Earnings greater than &#36;3,333/month']
        df_rac['Wage Group'] = np.select(conditions, choices, default='No')

        df_rac = df_rac.groupby(['Year', 'COUNTY', 'JURIS', 'Wage Group'], as_index=False)['num_jobs_rac'].sum()
        df_rac.loc[df_rac['JURIS'].str.contains('County'), 'JURIS'] = 'Unincorporated'

        list_df_rac.append(df_rac)
        time.sleep(1)

    df_rac = pd.concat(list_df_rac)
    df_rac = df_rac.reset_index(drop=True)

    df = df_wac.merge(df_rac, on=['Year', 'COUNTY', 'JURIS', 'Wage Group'], how='left')
    df['Ratio'] = df['num_jobs_wac'] / df['num_jobs_rac']

    df_mpo = df.groupby(['Year', 'Wage Group'], as_index=False).agg(num_jobs_wac=('num_jobs_wac', 'sum'), num_jobs_rac=('num_jobs_rac', 'sum'))
    df_mpo['Ratio'] = df_mpo['num_jobs_wac'] / df_mpo['num_jobs_rac']

    df = df.drop(['num_jobs_wac', 'num_jobs_rac'], axis=1)

    print()
    print('Data for all years: ')
    display(df)

    counties = df['COUNTY'].unique()


    for county in counties:

        print('\n'*2)
        print(county)
        time.sleep(1)

        df_sub = df[df['COUNTY'] == county]
        jurisdictions = df_sub['JURIS'].unique()

        for jurisdiction in tqdm(jurisdictions):
            tqdm.write(jurisdiction)

            df_prod = df_sub[df_sub['JURIS'] == jurisdiction].drop('COUNTY', axis=1)
            df_prod = df_prod.pivot_table(index='Year', columns='Wage Group', values='Ratio').reset_index()
            df_prod.columns = ['Year', 'Earnings $1,250/month or less', 'Earnings $1,251/month to $3,333/month', 'Earnings greater than $3,333/month']

            df_plot = df_sub.copy()
            df_plot = df_plot[df_plot['JURIS'] == jurisdiction]

            path_tables = PATH_OUT / county.replace(' County', '') / jurisdiction / 'tables'
            df_mpo.to_csv(path_tables / f'{INDICATOR}_prod_mpo.csv', index=False)
            
            fig = rhna.make_fig(INDICATOR, params, df_plot, county, jurisdiction)
            rhna.plot_rhna(fig, county, jurisdiction, INDICATOR, params)
            rhna.export_rhna(county, jurisdiction, INDICATOR, params, df_prod)




