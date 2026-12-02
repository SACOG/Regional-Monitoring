

# from pathlib import Path
# import sys
# sys.append(str(Path(__file__).parent.parent))
# import sde





import re
import urllib
from time import perf_counter as perf

import geopandas as gpd
import pandas as pd
import pyodbc
import sqlalchemy as sqla

DB='GISData'
SERVERNAME='SQL-SVR'
TRUSTEDCONN='yes'
ENCRYPT='yes'
TRUSTEDCERT='yes'


def get_odbc_driver():
    
    # gets name of ODBC driver, with name "ODBC Driver <version> for SQL Server"
    drivers = [d for d in pyodbc.drivers() if 'ODBC Driver ' in d]

    if len(drivers) == 0:
        errmsg = f"ERROR. No usable ODBC Driver found for SQL Server." \
        f"drivers found include {drivers}. Check ODBC Administrator program" \
        "for more information."

        raise Exception (errmsg)
    else:
        d_versions = [re.findall('\d+', dv)[0] for dv in drivers] # [re.findall('\d+', dv)[0] for dv in drivers]
        latest_version = max([int(v) for v in d_versions])
        driver = f"ODBC Driver {latest_version} for SQL Server"

        return driver


def sqlqry_to_gdf(query_str):

    driver = get_odbc_driver()

    conn_str = f"DRIVER={driver};" \
        f"SERVER={SERVERNAME};" \
        f"DATABASE={DB};" \
        f"Trusted_Connection={TRUSTEDCONN};" \
        f"Encrypt={ENCRYPT};" \
        f"TrustServerCertificate={TRUSTEDCERT};"

    conn_str = urllib.parse.quote_plus(conn_str)
    engine = sqla.create_engine(f"mssql+pyodbc:///?odbc_connect={conn_str}")

    start_time = perf()

    print("\nExecuting query. Results loading into dataframe...")
    gdf = gpd.read_postgis(query_str, engine, geom_col="geometry")
    srid = int(gdf["srid"].iloc[0])
    gdf = gdf.set_crs(epsg=srid)
    gdf = gdf.drop('srid', axis=1)

    rowcnt = gdf.shape[0]
    
    et_mins = round((perf() - start_time) / 60, 2)
    print(f"Successfully executed query in {et_mins} minutes. {rowcnt} rows loaded into dataframe.")

    return gdf




if __name__=='__main__':

    sql_projects = """
                SELECT
                    id, Title, description, amounts
                    cycle, cyclet, agency, award, award_num,
                    Shape.STAsBinary() AS geometry,
                    Shape.STSrid AS srid
                FROM gisowner.ATP_Project_Line
                """

    sql_collisions = """
                SELECT
                    CASE_ID, ACCIDENT_YEAR, COUNTY, CITY,
                    ColSeverity, BikePed, DAC_EPC, SACOG,
                    NUMBER_KILLED, COUNT_SEVERE_INJ,
                    Shape.STAsBinary() AS geometry,
                    Shape.STSrid AS srid
                FROM gisowner.Collision_SACOG_Region
                """

    gdf_proj = sqlqry_to_gdf(sql_projects)
    gdf_col = sqlqry_to_gdf(sql_collisions)

    breakpoint()


