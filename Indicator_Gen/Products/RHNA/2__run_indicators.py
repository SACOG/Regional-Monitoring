

import runpy
import time
import warnings
from pathlib import Path
PATH_EXEC = Path.home() / 'Documents' / 'Projects' / 'Regional-Monitoring' / 'Indicator_Gen' / 'Products' / 'RHNA' / 'indicators'

warnings.filterwarnings('ignore')


if __name__ == '__main__':

    # Comments show which jurisdictions are missing
    indicators = [
        # 'POPEMP_1'
        # , 'POPEMP_2'
        # , 'POPEMP_3'
        # , 'POPEMP_4' # Elk Grove
        # , 'POPEMP_5'
        # , 'POPEMP_6'
        # , 'POPEMP_7'
        # , 'POPEMP_8'
        # , 'POPEMP_9' # Isleton
        # , 'POPEMP_10'
        # , 'POPEMP_11' # Isleton, Colfax?
        # , 'POPEMP_12' # Isleton, Colfax?
        # , 'POPEMP_13' # Isleton, Colfax?
        # , 'POPEMP_14' # Isleton, Colfax?
        # , 'POPEMP_15' # South Lake Tahoe, Loomis, Elk Grove, Rancho Cordova
        # , 'POPEMP_16'
        # , 'POPEMP_17'
        # , 'POPEMP_18'
        # , 'POPEMP_19'
        # , 'POPEMP_20'
        # , 'POPEMP_21'
        # 'POPEMP_22'
        # , 'POPEMP_23'
        # , 'POPEMP_24'
        # , 'POPEMP_25'
        # , 'POPEMP_26'
        # , 'POPEMP_27'
        # , 'HSG_1'
        # , 'HSG_2'
        # , 'HSG_3'
        # , 'HSG_4'
        # , 'HSG_5'
        # , 'HSG_6' # Colfax, Galt, Live Oak, Winters
        # , 'HSG_7'
        # , 'HSG_8' # South Lake Tahoe
        # , 'HSG_9'
        # , 'HSG_10'
        # , 'HSG_11'
        # , 'HSG_12'
        # , 'HSG_13'
        # 'RISK_1'
        # , 'OVER_1' # South Lake Tahoe
        # , 'OVER_2' # South Lake Tahoe
        # , 'OVER_3'
        # , 'OVER_4' # South Lake Tahoe
        # , 'OVER_5' # South Lake Tahoe
        # , 'OVER_6'
        # , 'OVER_7'
        # , 'OVER_8' # South Lake Tahoe
        # , 'OVER_9'
        # , 'FARM_1'
        # , 'FARM_2'
        # , 'FARM_3'
        # , 'FARM_4'
        # , 'FARM_5'
        # , 'FARM_6'
        # , 'LGFEM_1'
        # , 'LGFEM_2'
        # , 'LGFEM_3'
        # , 'LGFEM_4'
        # , 'LGFEM_5'
        # 'SEN_1'
        # , 'SEN_2'
        # , 'SEN_3'
        # , 'SEN_4'
        # , 'DISAB_1'
        # , 'DISAB_2'
        # , 'DISAB_3'
        # , 'DISAB_4'
        # , 'DISAB_5'
        # , 'HOMELS_1'
        # , 'HOMELS_2'
        # , 'HOMELS_3'
        # , 'HOMELS_4'
        # , 'ELI_1' # South Lake Tahoe
        # , 'ELI_2' # South Lake Tahoe
        'ELI_3'
        , 'ELI_4'
        , 'ELI_5'
        , 'AFFH_1'
        , 'AFFH_2'
        , 'AFFH_3'
        , 'AFFH_4'
        # # , 'HHPROJ_1'
    ]

    start_time = time.time()

    list_indicators = []
    for indicator in indicators:

        print(f'\n\n{indicator}')
        path_run = PATH_EXEC / f'{indicator}.py'
        runpy.run_path(str(path_run), run_name="__main__")
        list_indicators.append(indicator)


    print('\n\nFinished!! Now go outside.')
    print(f'Process complete.  It took --- {round((time.time() - start_time)/60, 1)} minutes ---\n\n')
    # for local exports, takes about 1 hour 15 minutes (74.5 minutes last run)


    # Check indicators
    print('\n\nIndicators processed: \n')
    print(list_indicators)
    print('\n'*3)


