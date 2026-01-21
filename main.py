import os
import pandas as pd
from etl_functions import etl_load

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CSV_PATH = os.path.join(BASE_DIR, "csv_files", "ETL_work_dev.csv")

def main():
    df_read = pd.read_csv(CSV_PATH)
    etl_df = etl_load(df_read)
    print(etl_df)

if __name__ == "__main__":
    main()
