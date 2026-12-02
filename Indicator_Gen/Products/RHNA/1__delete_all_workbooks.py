

from pathlib import Path
import os
from tqdm import tqdm
import time
import shutil



LOCAL=True
SHAREPOINT=False

COPY=False
DELETE=True

if __name__ == '__main__':

    
    if LOCAL:
        path_copydelete = r'C:\Users\jfontes\Documents\Projects\Local\RHNA\Final Products'
        path_backup = r'I:\Projects\Josh\RHNA\Final Products_BACKUP_LOCAL'

    if SHAREPOINT:
        path_copydelete = Path.home()/'Sacramento Area Council of Governments\Regional Monitoring and Reporting - Documents'/'Products'/'RHNA'/'Cycle7'/'Final Products'
        path_backup = r'I:\Projects\Josh\RHNA\Final Products_BACKUP_SP'


    # COPY
    dict_ = {
        'El Dorado' : ['Placerville', 'South Lake Tahoe', 'Unincorporated'],
        'Placer'    : ['Auburn', 'Colfax', 'Lincoln', 'Loomis', 'Rocklin', 'Roseville', 'Unincorporated'],
        'Sacramento': ['Citrus Heights', 'Elk Grove', 'Folsom', 'Galt', 'Isleton', 'Rancho Cordova', 'Sacramento', 'Unincorporated'],
        'Sutter'    : ['Live Oak', 'Yuba City', 'Unincorporated'],
        'Yolo'      : ['Davis', 'West Sacramento', 'Winters', 'Woodland', 'Unincorporated'],
        'Yuba'      : ['Marysville', 'Wheatland', 'Unincorporated']
    }

    if COPY:
        print('\n\n\nCOPYING OVER EVERYTHING...')

        for county in dict_.keys():

            print(f'\n\n{county}\n')

            for jurisdiction in tqdm(dict_[county], position=0):

                tqdm.write(jurisdiction)
                file_master = Path(path_copydelete) / county / jurisdiction / f'RHNA_{jurisdiction}.xlsx'
                file_copy   = Path(path_backup) / county / jurisdiction / f'RHNA_{jurisdiction}.xlsx'
                shutil.copy(file_master, file_copy)
                time.sleep(5)


    if DELETE:
        print('\n\n\nDELETING FINAL PRODUCTS THAT HAVE BEEN COPIED...')

        counties = os.listdir(path_copydelete)
        for county in counties:
            
            print(f'\n\n{county}\n')
            path_county = Path(path_copydelete) / county
            jurisdictions = os.listdir(path_county)

            for jurisdiction in tqdm(jurisdictions):
                time.sleep(5)
                file_to_delete = Path(path_county) / jurisdiction / f'RHNA_{jurisdiction}.xlsx'
                try:
                    os.remove(file_to_delete)
                except Exception as e:
                    print('How exceptional!', e)