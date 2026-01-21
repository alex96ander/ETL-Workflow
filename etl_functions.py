import pandas as pd
import re, os, json
import mmh3
from cryptography.fernet import Fernet
import phonenumbers
from phonenumbers import NumberParseException
from email_validator import validate_email, EmailNotValidError

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

CSV_DIR = os.path.join(BASE_DIR, "csv_files")
FEATHER_DIR = os.path.join(BASE_DIR, "feather_files")
EXCEL_DIR = os.path.join(BASE_DIR, "excel_files")
CONFIG_PATH = os.path.join(BASE_DIR, "config.json")

for path in [CSV_DIR, FEATHER_DIR, EXCEL_DIR]:
    os.makedirs(path, exist_ok=True)

# Load config
with open(CONFIG_PATH, "r") as f:
    config = json.load(f)

COLUMN_MAPPING = config["column_mapping"]

# Encryption
key = Fernet.generate_key()
cip = Fernet(key)

ALLOWED_DOMAINS = {
    "resulticksmail.com",
    "gmail.com",
    "yahoo.com",
    "hotmail.com",
    "outlook.com"
}

def gen_hash_passid(mobile):
    return hex(mmh3.hash128(str(mobile)))[2:6]

def emailid_validation(email):
    if not email:
        return 0
    try:
        email_obj = validate_email(email, check_deliverability=False)
        domain = email_obj.email.split("@")[1]
        return 1 if domain in ALLOWED_DOMAINS else 0
    except EmailNotValidError:
        return 0

def mobile_validation(mobile, country="IN"):
    if not mobile:
        return 0
    try:
        phone_obj = phonenumbers.parse(str(mobile), country)
        return 1 if phonenumbers.is_valid_number(phone_obj) else 0
    except NumberParseException:
        return 0

def dup_records(duplicate_df):
    if not duplicate_df.empty:
        duplicate_df.to_csv(os.path.join(CSV_DIR, "out_etl_dup.csv"), index=False)
    return duplicate_df

def cleaned_phone(df):

    df = df.copy()

    df['MobileNo'] = pd.to_numeric(df['MobileNo'], errors='coerce')
    df['MobileNo'] = df['MobileNo'].astype("Int64").astype(str)
    df['MobileNo'] = df['MobileNo'].apply(lambda x: re.sub(r'[-_+\s]', '', x))

    df['CleanPhoneNo'] = df['MobileNo'].apply(mobile_validation)

    df['EncryptedPhone'] = df['MobileNo'].apply(lambda x: cip.encrypt(x.encode()).decode())
    df['EncryptedCustomerID'] = df['CustomerID'].astype(str).apply(
        lambda x: cip.encrypt(x.encode()).decode()
    )
    df['EncryptedEmailID'] = df['EmailID'].astype(str).apply(
        lambda x: cip.encrypt(x.encode()).decode()
    )

    df['MobileNo'] = df['MobileNo'].apply(
        lambda x: "+91" + str(int(float(x))) if pd.notnull(x) else x
    )

    return df

def rename_columns_by_config(df):
    return df.rename(columns = {
        col: COLUMN_MAPPING[col] 
        for col in df.columns 
        if col in COLUMN_MAPPING
    })

def etl_load(df):

    duplicate_df = df[df.duplicated()]
    df.drop_duplicates(subset=['MobileNo'], keep='last', inplace=True)

    df.insert(0, "PassportID_R1", df['MobileNo'].apply(gen_hash_passid))
    df['EmailID_valid'] = df['EmailID'].apply(emailid_validation)

    cleaned_df = cleaned_phone(df)

    cleaned_df['LoanCategory'] = pd.cut(
        cleaned_df['LoanAmount'],
        bins=[0, 100000, 200000, 350000],
        labels=["Low", "Medium", "High"]
    )

    final_df = rename_columns_by_config(cleaned_df)

    final_df.to_csv(os.path.join(CSV_DIR, "out_final.csv"), index=False)
    final_df.to_feather(os.path.join(FEATHER_DIR, "out_final.feather"))

    out_excel(duplicate_df, final_df)

    return final_df

def out_excel(duplicate_df, final_df):

    excel_path = os.path.join(EXCEL_DIR, "ETL_Report.xlsx")

    with pd.ExcelWriter(excel_path, engine="xlsxwriter") as writer:
        if not duplicate_df.empty:
            duplicate_df.to_excel(writer, sheet_name="Duplicate_Records", index=False)
        final_df.to_excel(writer, sheet_name="Final_Cleaned_Data", index=False)

    return excel_path
