


import numpy as np
import pandas as pd
from pathlib import Path
import plotly.express as px
from IPython.display import display
import sys
sys.path.append(str(Path(__file__).parent.parent.parent / 'config' / 'tools'))
import sde
sys.path.append(str(Path(__file__).parent.parent.parent / 'config'))
import functions as func
pd.set_option('display.max_columns', None)



FONT_FAMILY = 'Microsoft YaHei'
TEMPLATE = 'plotly_white'
CONFIG={'modeBarButtonsToRemove': ['select', 'lasso', 'toImage'], 'displaylogo': False}

def plot_report(fig, export, title, plot_name):
    fig.update_layout(
        legend_title=None
        , title=title
        , template=TEMPLATE
        , font_family=FONT_FAMILY
        , xaxis_title=None
        , yaxis_title=None
        , yaxis=dict(tickfont=dict(size=12))
        , xaxis=dict(tickfont=dict(size=12))
        )

    fig.show(config=CONFIG)
    
    if export:

        file_html = Path(PATH_PLOTS) / f'{plot_name}.html'
        file_png  = Path(PATH_PLOTS) / f'{plot_name}.png'
        fig.write_html( file=file_html, config=CONFIG)
        fig.write_image(file=file_png, scale=1, width=1000, height=500)
       


PATH_PLOTS = r'\\webmapping-svr\c$\inetpub\wwwroot\monitoring\images\ProgressReports'

FILE_REGION = 'Safety_1 Region TIMS_Local.xlsx'
FILE_REGION_SHEET = 'Region'



def collision_time(gdf_col):

    gdf_col = gdf_col.dropna(subset=['COLLISION_TIME'])
    conditions = [
        (gdf_col['COLLISION_TIME'] >= 0) & (gdf_col['COLLISION_TIME'] < 300),
        (gdf_col['COLLISION_TIME'] >= 300) & (gdf_col['COLLISION_TIME'] < 600),
        (gdf_col['COLLISION_TIME'] >= 600) & (gdf_col['COLLISION_TIME'] < 900),
        (gdf_col['COLLISION_TIME'] >= 900) & (gdf_col['COLLISION_TIME'] < 1200),
        (gdf_col['COLLISION_TIME'] >= 1200) & (gdf_col['COLLISION_TIME'] < 1500),
        (gdf_col['COLLISION_TIME'] >= 1500) & (gdf_col['COLLISION_TIME'] < 1800),
        (gdf_col['COLLISION_TIME'] >= 1800) & (gdf_col['COLLISION_TIME'] < 2100),
        (gdf_col['COLLISION_TIME'] >= 2100) & (gdf_col['COLLISION_TIME'] < 2400)
    ]
    choices = ['0:00-2:59', '3:00-5:59', '6:00-8:59', '9:00-11:59', '12:00-14:59', '15:00-17:59', '18:00-20:59', '21:00-23:59']
    gdf_col['Time Range'] = np.select(conditions, choices, default='Unknown')
    gdf_col = gdf_col[gdf_col['Time Range'] != 'Unknown']

    gdf_col["COLLISION_TIME_FMT"] = (
                                        gdf_col["COLLISION_TIME"].astype(int).astype(str).str.zfill(4).str[:2]
                                            + ":"
                                            + gdf_col["COLLISION_TIME"].astype(int).astype(str).str.zfill(4).str[2:]
                                )

    gdf_col["Day of the Week"] = pd.to_datetime(gdf_col["COLLISION_DATE"]).dt.day_name()


    gdf_col['sort_ts' ] = pd.Categorical(gdf_col['Time Range'     ], ['0:00-2:59', '3:00-5:59', '6:00-8:59', '9:00-11:59', '12:00-14:59', '15:00-17:59', '18:00-20:59', '21:00-23:59'])
    gdf_col['sort_day'] = pd.Categorical(gdf_col['Day of the Week'], ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'])
    gdf_col = gdf_col.sort_values(['sort_day', 'sort_ts'], ascending=[True,False])

    return gdf_col



def import_collisions(sql_query):

    print('\n\nImporting regional collisions file...')
    gdf_col = sde.sqlqry_to_gdf(sql_query)

    gdf_col = collision_time(gdf_col)


    gdf_all = gdf_col[
                        (gdf_col['SACOG']=='Yes') &
                        (gdf_col['ACCIDENT_YEAR'] >= 2015) &
                        (gdf_col['ACCIDENT_YEAR'] <= 2024)
                    ]

    gdf_fsi = gdf_col[
                        (gdf_col['SACOG']=='Yes') &
                        (gdf_col['ACCIDENT_YEAR'] >= 2015) &
                        (gdf_col['ACCIDENT_YEAR'] <= 2024) &
                        ((gdf_col['NUMBER_KILLED'] > 0) | (gdf_col['COUNT_SEVERE_INJ'] > 0))
                    ]

    gdf_fsi5 = gdf_col[
                        (gdf_col['SACOG']=='Yes') &
                        (gdf_col['ACCIDENT_YEAR'] >= 2020) &
                        (gdf_col['ACCIDENT_YEAR'] <= 2024) &
                        ((gdf_col['NUMBER_KILLED'] > 0) | (gdf_col['COUNT_SEVERE_INJ'] > 0))
                    ]


    print('Collisions Table: ')
    display(gdf_col)
    print('\n'*2)

    return gdf_all, gdf_fsi, gdf_fsi5



if __name__=='__main__':

    gdf_all, gdf_fsi, gdf_fsi5 = import_collisions(sde.sql_collisions)

    title="<b>Total Collisions by Time of Day and Day of Week (2015-2024)</b>"
    plot_name='collisions_heatmap_all'

    fig = px.density_heatmap(
        gdf_all,
        x="Day of the Week",
        y="Time Range",
        text_auto=',',
        title=title,
    )

    plot_report(fig, True, title, plot_name)

    
    title="<b>FSI Collisions by Time of Day and Day of Week (2015-2024)</b>"
    plot_name='collisions_heatmap_fsi'

    fig = px.density_heatmap(
        gdf_fsi,
        x="Day of the Week",
        y="Time Range",
        text_auto=',',
        title=title,
    )

    plot_report(fig, True, title, plot_name)

    
    title="<b>FSI Collisions by Time of Day and Day of Week (2020-2024)</b>"
    plot_name='collisions_heatmap_fsi5'

    fig = px.density_heatmap(
        gdf_fsi5,
        x="Day of the Week",
        y="Time Range",
        text_auto=',',
        title=title,
    )

    plot_report(fig, True, title, plot_name)
