import pandas as pd
from pathlib import Path
from tqdm import tqdm
import time
import shutil


EXCEL=True
WORD=True

if __name__ == '__main__':

    
    path_source = r'C:\Users\jfontes\Documents\Projects\Local\RHNA\Final Products'
    path_dest = r'C:\Users\jfontes\Sacramento Area Council of Governments\Regional Monitoring and Reporting - Documents\Products\RHNA\Cycle7\Final Products'

    # COPY
    dict_ = {
        'El Dorado' : ['Placerville', 'South Lake Tahoe', 'Unincorporated'],
        'Placer'    : ['Auburn', 'Colfax', 'Lincoln', 'Loomis', 'Rocklin', 'Roseville', 'Unincorporated'],
        'Sacramento': ['Citrus Heights', 'Elk Grove', 'Folsom', 'Galt', 'Isleton', 'Rancho Cordova', 'Sacramento', 'Unincorporated'],
        'Sutter'    : ['Live Oak', 'Yuba City', 'Unincorporated'],
        'Yolo'      : ['Davis', 'West Sacramento', 'Winters', 'Woodland', 'Unincorporated'],
        'Yuba'      : ['Marysville', 'Wheatland', 'Unincorporated']
    }

    print('\n\n\nCOPYING OVER EVERYTHING...')

    for county in dict_.keys():

        print(f'\n\n{county}\n')

        for jurisdiction in tqdm(dict_[county], position=0):

            tqdm.write(jurisdiction)
            
            if EXCEL:
                file_master = Path(path_source) / county / jurisdiction / f'RHNA_{jurisdiction}.xlsx'
                file_copy   = Path(path_dest) / county / jurisdiction / f'RHNA_{jurisdiction}.xlsx'
                shutil.copy(file_master, file_copy)
                time.sleep(5)
            
            if WORD:
                file_master = Path(path_source) / county / jurisdiction / f'RHNA_{jurisdiction}.docx'
                file_copy   = Path(path_dest) / county / jurisdiction / f'RHNA_{jurisdiction}.docx'
                shutil.copy2(file_master, file_copy)
                time.sleep(5)
