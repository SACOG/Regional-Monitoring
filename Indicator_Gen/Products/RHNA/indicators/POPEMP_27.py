

import pandas as pd
from pathlib import Path

import sys
sys.path.append(str(Path(__file__).parent.parent/'config'))
import rhna
yaml_file = rhna.load_yaml()

PATH_SERVER = Path(r'P:\Employment Inventory\Employment_2025\Processed_Clean\EDD')
INDICATOR = Path(__file__).stem
params = yaml_file[INDICATOR]

FILE_EDD = Path(r'P:\Employment Inventory\Employment_2025\Processed_Clean\EDD\QC\EDD_top_10_employers.xlsx')

YEAR=2025
QTR=3


if __name__ == '__main__':

    df_edd=pd.read_excel(FILE_EDD, sheet_name='juris_trade')
    df_edd.loc[df_edd['juris'].str.contains('County'), 'juris'] = 'Unincorporated'
    df_edd = df_edd[(df_edd['year']==YEAR) & (df_edd['qtr']==QTR)]
    counties = df_edd['county'].unique()
    
    for county in counties:
        
        print(f'\n\n{county} County\n')
        df_county = df_edd[df_edd['county']==county]
        jurisdictions = df_county['juris'].unique()
        
        for jurisdiction in jurisdictions:

            print(jurisdiction)
            df_prod = df_county[df_county['juris']==jurisdiction].reset_index(drop=True)
            df_prod = df_prod[['legal_name', 'trade_name']].rename(columns={'legal_name':'Legal Name', 'trade_name':'Trade Name'})

            rhna.export_rhna(county, jurisdiction, INDICATOR, params, df_prod)


