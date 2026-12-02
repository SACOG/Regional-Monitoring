


'''
LEHD = Longitudinal Employer-Household Dynamics
LODES = LEHD Origin-Destination Employment Statistics
WAC = Workplace Area Characteristics
RAC = Residence Area Characteristics

Python script used to import data from the Census Bureau LEHD LODES WAC and RAC databases
and store locally on SACOG internal shared network drives

'''


import pandas as pd
from pathlib import Path
from tqdm import tqdm
import requests
import gzip
import io



def import_gz_from_url(url):
    response = requests.get(url, stream=True)
    response.raise_for_status()  # Raise an exception for non-200 status codes
    compressed_file = io.BytesIO(response.content)
    decompressed_file = gzip.GzipFile(fileobj=compressed_file)
    data = decompressed_file.read() # Read the decompressed data
    return data


PATH_LODES = r'I:\Projects\Josh\Regional Monitoring\Task 9. Collect new data\Census\LEHD\LODES'

BASE_YEAR = 2002
END_YEAR = 2023


WAC=True
RAC=True
OD=False


if __name__=='__main__':

    if WAC:

        print('\n\nImporting Workplace Area Characteristic (WAC) data by year from zip files stored online found here:  https://lehd.ces.census.gov/data/lodes/LODES8/ca/wac/\n')

        years = range(BASE_YEAR, END_YEAR+1, 1)

        for year in tqdm(years):

            path_wac_ = Path(PATH_LODES)/'WAC'

            file_wac = path_wac_/f'LEHD_LODES_WAC_CA_S000_JT00_{year}.csv'
            if not file_wac.is_file():
                try:
                    tqdm.write(f'File for year {year} is not in storage, downloading from source...')
                    url = f'https://lehd.ces.census.gov/data/lodes/LODES8/ca/wac/ca_wac_S000_JT00_{year}.csv.gz'
                    data = import_gz_from_url(url)
                    df = pd.read_csv(io.StringIO(data.decode('utf-8')))
                    df['Year'] = year
                    df.to_csv(file_wac, index=False)
                except Exception as e:
                    tqdm.write('Year does not exist or some other issue: ', e)

    if RAC:

        print('\n\nImporting Residential Area Characteristic (RAC) data by year from zip files stored online found here:  https://lehd.ces.census.gov/data/lodes/LODES8/ca/rac/\n')

        years = range(BASE_YEAR, END_YEAR+1, 1)

        for year in tqdm(years):

            path_rac_ = Path(PATH_LODES)/'RAC'

            file_rac = path_rac_/f'LEHD_LODES_RAC_CA_S000_JT00_{year}.csv'
            if not file_rac.is_file():
                try:
                    tqdm.write(f'File for year {year} is not in storage, downloading from source...')
                    url = f'https://lehd.ces.census.gov/data/lodes/LODES8/ca/rac/ca_rac_S000_JT00_{year}.csv.gz'
                    data = import_gz_from_url(url)
                    df = pd.read_csv(io.StringIO(data.decode('utf-8')))
                    df['Year'] = year
                    df.to_csv(file_rac, index=False)
                except Exception as e:
                    tqdm.write('Year does not exist or some other issue: ', e)
            
            