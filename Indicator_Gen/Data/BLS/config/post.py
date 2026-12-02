


import numpy as np
import pandas as pd
from pathlib import Path
from IPython.display import display
import sys

sys.path.append(str(Path(__file__).parent))
import get



def proc_bls(df, dt_params, yaml_bls):

    print('\nProcessing BLS data...')

    survey    = dt_params['Survey'   ]
    indicator = dt_params['Indicator']
    list_series_all, df_series_area, dt_series = get.create_series_dictionary(dt_params, yaml_bls)
    df = pd.melt(df, id_vars = ['year', 'periodName'], var_name='seriesID', value_name='value')
    df['date_'] = pd.to_datetime(df['year'].astype('str') + '-' + df['periodName'].astype('str'))

    if survey in ['SM', 'CE']:
        df['value'] = df['value'].astype('float32').apply(lambda x: x*1000)

    if survey in ['SM', 'LA', 'CE']:
        df = df.merge(df_series_area, on='seriesID')
        if survey in ['SM', 'CE']:
            df_industries = get.read_industries(indicator, survey)

            df = (
                    df.groupby(['date_', 'area_text', 'area_code', 'Variable'], as_index=False)
                        .agg(value=('value', 'sum'))
                        .pivot_table(index = ['date_', 'area_code', 'area_text'], columns='Variable', values='value')
                        .reset_index()
                        .melt(id_vars = ['date_', 'area_code', 'area_text'], var_name='Variable', value_name='Value')
                        .merge(df_industries[['Variable', 'industry_code']], on='Variable')
                        .sort_values(['area_code', 'area_text', 'date_', 'industry_code'], ascending=[True, True, False, True])
            )
        if survey == 'LA':
            df = df.sort_values(['MSA_ID', 'area_text', 'date_'], ascending=[True, True, False])
            df = df[['date_', 'MSA_ID', 'area_text', 'value']]
            df['date_'] = df['date_'].astype('str')
    
    display(df.head())

    return df, df_series_area



def jobs_1(df, percentages, geography):

    def proc_jobs_1(df, percentages, geography):

        df = df.groupby(['date_', 'area_code', 'area_text', 'Variable'], as_index=False)['Value'].agg(sum)
        
        if percentages == 'Yes':

            df['Percentage'] = df['Value'] / df.groupby(['area_text', 'date_'])['Value'].transform('sum')
            df_pct = (
                        df.pivot_table(index = ['area_text', 'date_'], columns='Variable', values='Percentage')
                            .reset_index()
                            .sort_values(['area_text', 'date_'], ascending=[True, False])
                    )
        df_all = df.groupby(['date_', 'area_code', 'area_text'], as_index=False)['Value'].agg(sum)
        df_all['Variable'] = 'All'
        df_all['Percentage'] = np.nan
        df = pd.concat([df, df_all])

        df['date_'] = df['date_'].astype('str')
        df = df.sort_values(['area_code', 'date_', 'Variable'], ascending=[True, False, True]).drop_duplicates()

        return df

    if geography == 'MSA':

        df_mpo = df[df['area_text'].str.contains('Sacramento|Yuba')]
        df_mpo['area_text']='SACOG Six-County Region'
        df_mpo['area_code']='SACOG Six-County Region'

        df = proc_jobs_1(df, percentages, geography)
        df_mpo = proc_jobs_1(df_mpo, percentages, geography)

        df     = df    .rename(columns={'area_text':'MSA', 'Variable':'Sector', 'Value':'Total Jobs', 'area_code':'MSA ID'})
        df_mpo = df_mpo.rename(columns={'area_text':'MPO', 'Variable':'Sector', 'Value':'Total Jobs'})

    if geography == 'National':
        df = proc_jobs_1(df, percentages, geography)
        df = df.rename(columns={'area_text':'MSA', 'Variable':'Sector', 'Value':'Total Jobs', 'area_code':'MSA ID'})

    display(df.head())

    if geography == 'MSA':
        return df, df_mpo
    else:
        return df



def jobs_2(df, percentages, geography, df_series_area):

    def rollup_jobs_2(df, df_series_area, geos):

        df = (
                df.groupby(geos+['date_', 'Variable', 'industry_code'], as_index=False)
                    .agg(value=('Value', 'sum'))
                    .pivot_table(index = geos+['date_'], columns='Variable', values='value')
                    .reset_index()
                    .melt(id_vars = geos+['date_'], var_name='Variable', value_name='Value')
                    .merge(df_series_area[['Variable', 'industry_code']], on='Variable')
                    .drop_duplicates(geos+['date_', 'Variable', 'Value'])
            )

        if percentages == 'Yes':
            vars_to_exclude = ['Total Nonfarm', 'Total Private', 'State Government Educational Services', 'State Government Excluding Education', 'Local Government Educational Services', 'Local Government excluding Educational Services']
            df['Percent'] = df['Value'] / df[~df['Variable'].isin(vars_to_exclude)].groupby(geos+['date_'])['Value'].transform('sum')
        
        df = (
                df.sort_values(geos+['date_', 'industry_code'], ascending=[True, True, False, True])
                        .drop(['industry_code'], axis=1)
                        .rename(columns={'Variable':'Sector', 'Value':'Total Jobs'})
            )

        df['date_'] = df['date_'].astype('str')

        return df

    if geography == 'MSA':
        
        df_msa = df.copy()
        df_msa = df_msa.drop_duplicates().rename(columns={'area_text':'MSA', 'area_code':'MSA ID'})
        df_mpo = df_msa[df_msa['MSA'].str.contains('Sacramento|Yuba')]
        df_mpo['MPO'] = 'SACOG'

        df_msa = rollup_jobs_2(df_msa, df_series_area, ['MSA ID', 'MSA'])

        df_msa['Notes'] = np.nan
        df_msa.loc[df_msa['Total Jobs'] == 0, 'Notes'] = 'No data collected for this specific sector'
        display(df_msa.head(), df_mpo.head())


    if geography == 'National':
        df_nat = (
                    df.set_index(['date_']).reset_index()
                        .drop(['industry_code'], axis=1) # removed "area_code"
                        .drop_duplicates()
                )
        df_nat['date_'] = df_nat['date_'].astype('str')
        df_nat['Percentage'] = df_nat['Value'] / df_nat[~df_nat['Variable'].isin(['Total Nonfarm', 'Total Private', 'State Government', 'Local Government'])].groupby(['area_text', 'date_'])['Value'].transform('sum')
        df_nat = df_nat.rename(columns={'area_text':'Geography', 'Variable':'Sector', 'Value':'Total Jobs'})
        display(df_nat.head())

    if geography == 'MSA':
        return df_msa, df_mpo
    if geography == 'National':
        return df_nat


def jobs_3(df, geography):

    def rollup_jobs_3(df):
        df['Percentage'] = df['Value'] / df.groupby(['area_text', 'date_'])['Value'].transform('sum')
        df_all = df.groupby(['date_', 'area_text'], as_index=False)['Value'].agg(sum)
        df_all['Variable'] = 'All'
        df_all['Percentage'] = np.nan
        df_all = df_all.merge(df[['area_text', 'area_code']].drop_duplicates(), on='area_text', how='left')
        df_all = pd.concat([df, df_all])
        df = (
                df.sort_values(['area_text', 'date_', 'Variable'], ascending=[True, False, True])
                    .drop(columns=['industry_code'])
                    .rename(columns={'Variable':'Sector', 'Value':'Total Jobs', 'area_text':'MSA', 'area_code':'MSA ID'})
            )
        
        return df
    
    df1 = df[df['Variable'].isin(['Total Private'  , 'Government'       ])]
    df2 = df[df['Variable'].isin(['Goods Producing', 'Service-Providing'])]

    df1 = rollup_jobs_3(df1)
    df2 = rollup_jobs_3(df2)
    
    df1['date_'] = df1['date_'].astype('str')
    df2['date_'] = df2['date_'].astype('str')

    display(df1.head(), df2.head())

    return df1, df2


def labor_2(df):
    df['value'] = df['value'].replace('-', None).astype(float)/100
    df = df.rename(columns={'area_text':'Geography', 'value':'Unemployment Rate'})
    return df


