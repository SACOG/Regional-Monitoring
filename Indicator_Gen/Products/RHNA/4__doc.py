

'''
This script converts the RHNA housing cycle excel data product from a Microsoft Excel '.xlsx' file to a Microsoft Word '.docx' file


Good news - very organized and streamlined way of finding/replacing text in tempalte word document
Bad news - cannot insert tables into template word doc, would need to have tables pre-made then use find/replace for text in tables
'''



# Workspace ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------


import pandas as pd
from pathlib import Path
from tqdm import tqdm
import time
import traceback
import win32com.client
import warnings
from docx import Document
from docx.shared import Inches

import sys
sys.path.append(str(Path(__file__).parent/'config'))
import word
import rhna
warnings.filterwarnings("ignore")


PATH_PROD = r'C:\Users\jfontes\Documents\Projects\Local\RHNA\Final Products'
FILE_WORD_TEMP = Path(PATH_PROD).parent / 'TEMPLATE_RHNA_Jurisdiction.docx'

FILE_YAML = rhna.load_yaml()





# Main ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------



indicators = [
    'POPEMP_1'
    , 'POPEMP_2'
    , 'POPEMP_4'
    , 'POPEMP_5'
    , 'POPEMP_6'
    , 'POPEMP_10'
    , 'POPEMP_11'
    , 'POPEMP_12'
    , 'POPEMP_13'
    , 'POPEMP_14'
    , 'POPEMP_15'
    , 'POPEMP_16'
    , 'POPEMP_18'
    , 'POPEMP_20'
    , 'POPEMP_21'
    , 'POPEMP_22'
    , 'POPEMP_23'
    , 'POPEMP_25'
    , 'POPEMP_26'
    , 'HSG_1'
    , 'HSG_2'
    , 'HSG_3'
    , 'HSG_4'
    , 'HSG_5'
    , 'HSG_6'
    , 'HSG_7'
    , 'HSG_8'
    , 'HSG_9'
    , 'HSG_10'
    , 'HSG_11'
    , 'RISK_1'
    , 'OVER_1'
    , 'OVER_3'
    , 'OVER_4'
    , 'OVER_5'
    , 'OVER_6'
    , 'OVER_8'
    , 'OVER_9'
    , 'FARM_1'
    , 'FARM_2'
    , 'LGFEM_1'
    , 'LGFEM_2'
    , 'LGFEM_3'
    , 'LGFEM_4'
    , 'LGFEM_5'
    , 'SEN_1'
    , 'SEN_2'
    , 'SEN_3'
    , 'DISAB_1'
    , 'DISAB_2'
    , 'DISAB_4'
    , 'DISAB_5'
    , 'HOMELS_1'
    , 'HOMELS_2'
    , 'HOMELS_3'
    , 'HOMELS_4'
    , 'ELI_1'
    , 'ELI_3'
    , 'ELI_4'
    , 'ELI_5'
    , 'AFFH_2'
    , 'AFFH_3'
    ]


TROUBLESHOOT_INDICATOR_FUNCTION=True # make sure breakpoint is in the function
indicators = ['OVER_8']


if __name__ == '__main__':

    word_app = win32com.client.DispatchEx('Word.Application')
    word_app.Visible = False
    word_app.DisplayAlerts = False

    dt_errors = {}

    for folder in Path(PATH_PROD).iterdir():
        county = folder.stem
        if county not in ['Placer']:
            continue
        print(f'\n\n{county}\n')
        dt_errors[county] = {}


        path_county = Path(PATH_PROD) / county
        for folder in path_county.iterdir():
            jurisdiction = folder.stem
            if jurisdiction not in ['Unincorporated']:
                continue
            print(f'\n{jurisdiction}\n')
            dt_errors[county][jurisdiction] = {}

            path_juris = path_county / jurisdiction

            file_doc    = path_juris / f'RHNA_{jurisdiction}.docx'
            path_tables = path_juris / 'tables'

            try:

                if not TROUBLESHOOT_INDICATOR_FUNCTION:
                    word_app.Documents.Open(str(FILE_WORD_TEMP))
                    dt_find_replace = word.set_main_find_replace(county, jurisdiction)
                    word.find_replace_all(word_app, dt_find_replace)
                                
                for indicator in tqdm(indicators):

                    try:

                        dt_errors[county][jurisdiction][indicator] = {}
                        dt_find_replace = word.set_indicator_find_replace(indicator, county, jurisdiction, path_tables)
                        word.find_replace_all(word_app, dt_find_replace)

                    except Exception as e:
                        print(e)
                        traceback.print_exc()
                        print()
                        dt_errors[county][jurisdiction][indicator]['error'] = e

                word_app.ActiveDocument.SaveAs(str(file_doc))
                word_app.ActiveDocument.Close(SaveChanges=False)

            except Exception as e:
                print(e)
                traceback.print_exc()
                print()
                word_app.ActiveDocument.Close(SaveChanges=False)


# https://stackoverflow.com/questions/31553179/writing-a-pandas-dataframe-to-a-word-document-table-via-pywin32
# https://baysconsulting.co.uk/generating-word-documents-using-a-template-in-python/

    print('\n\n\nSwitching over to replacing all images in document...\n')
    time.sleep(10)

    indicators = ['POPEMP_1'
                    # , 'POPEMP_4'
                    , 'POPEMP_26'
                    , 'SEN_2'
                    , 'POPEMP_2'
                    , 'POPEMP_11'
                    , 'POPEMP_10'
                    , 'POPEMP_14'
                    , 'POPEMP_13'
                    , 'POPEMP_6'
                    , 'POPEMP_15'
                    , 'ELI_1'
                    , 'ELI_5'
                    , 'POPEMP_21'
                    , 'ELI_3'
                    , 'ELI_4'
                    , 'POPEMP_16'
                    , 'POPEMP_20'
                    , 'POPEMP_18'
                    , 'POPEMP_22'
                    , 'POPEMP_25'
                    , 'HSG_1'
                    , 'HSG_4'
                    , 'HSG_3'
                    , 'HSG_11'
                    , 'HSG_7'
                    , 'HSG_8'
                    , 'HSG_9'
                    , 'HSG_10'
                    , 'OVER_6'
                    , 'OVER_5'
                    , 'OVER_8'
                    , 'OVER_9'
                    , 'SEN_3'
                    , 'OVER_1'
                    , 'OVER_4'
                    , 'OVER_3'
                    , 'LGFEM_1'
                    , 'HSG_5'
                    , 'POPEMP_23'
                    , 'LGFEM_5'
                    , 'SEN_1'
                    , 'DISAB_1'
                    , 'HOMELS_1'
                    , 'HOMELS_2'
                    , 'HOMELS_3'
                    , 'FARM_2'
                    , 'AFFH_3'
                    ]

    for folder in Path(PATH_PROD).iterdir():
        county = folder.stem
        print(f'\n\n{county}\n')
        dt_errors[county] = {}
        if county not in ['Placer']:
            continue

        path_county = Path(PATH_PROD) / county
        for folder in path_county.iterdir():
            jurisdiction = folder.stem
            print(f'\n\n\n{jurisdiction}\n')
            if jurisdiction not in ['Unincorporated']:
                continue
            dt_errors[county][jurisdiction] = {}

            path_juris = path_county / jurisdiction

            file_doc   = path_juris / f'RHNA_{jurisdiction}.docx'
            path_plots = path_juris / 'plots'

            doc = Document(file_doc)

            for indicator in tqdm(indicators):
                file_png = path_plots/f'{indicator}.png'
                try:
                    word.replace_image_placeholder(
                                                    doc,
                                                    f"[[FIG_{indicator}]]",
                                                    str(file_png),
                                                    width=Inches(6)
                                                )
                except Exception as e:
                    print(e)
                    traceback.print_exc()
                    print()
                    dt_errors[county][jurisdiction][indicator] = e
            doc.save(file_doc)




    print('\n\n\nSwitching over to replacing all tables in document...\n')
    time.sleep(10)

    indicators = ['POPEMP_1'
                    , 'RISK_1'
                    , 'HSG_6'
                    , 'DISAB_4'
                    , 'DISAB_5'
                    , 'HOMELS_4'
                    , 'FARM_1'
                    ]

    for folder in Path(PATH_PROD).iterdir():
        county = folder.stem
        print(f'\n\n{county}\n')
        if county not in ['Placer']:
            continue
        dt_errors[county] = {}

        path_county = Path(PATH_PROD) / county
        for folder in path_county.iterdir():
            jurisdiction = folder.stem
            print(f'\n\n\n{jurisdiction}\n')
            if jurisdiction not in ['Unincorporated']:
                continue
            dt_errors[county][jurisdiction] = {}

            path_juris = path_county / jurisdiction

            file_doc   = path_juris / f'RHNA_{jurisdiction}.docx'
            path_tables = path_juris / 'tables'

            doc = Document(file_doc)

            for indicator in tqdm(indicators):
                
                try:

                    df_prod = pd.read_csv(path_tables / f"{indicator}_prod.csv")
                    
                    pct_path = path_tables / f"{indicator}_pct.csv"
                    df_pct = pd.read_csv(pct_path) if pct_path.exists() else None
                    
                    if pct_path.exists():
                        df_table = word.combine_total_pct_tables(
                                                                    indicator,
                                                                    df_prod,
                                                                    df_pct
                                                                )
                    else:
                        df_table = df_prod.copy()
                    
                    word.replace_table_placeholder(
                                                    doc,
                                                    indicator,
                                                    f"[[TABLE_{indicator}]]",
                                                    df_table
                                                )

                except Exception as e:
                    print(e)
                    traceback.print_exc()
                    print()
                    dt_errors[county][jurisdiction][indicator] = e
            doc.save(file_doc)

