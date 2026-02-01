import requests
import pandas as pd
from datetime import datetime, timedelta
import os
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("FRED_API_KEY")

if not API_KEY:
    raise RuntimeError("FRED_API_KEY not found, set up .env and add the API key as FRED_API_KEY")


def fetch_gold_last_10y_csv(
    out_path="gold_10y_usd.csv",
    years=10
):

    # Stooq daily gold price (USD/oz)
    url = "https://stooq.com/q/d/l/?s=xauusd&i=d"

    df = pd.read_csv(url)
    
    # Stooq format: Date, Open, High, Low, Close, Volume
    df["Date"] = pd.to_datetime(df["Date"])
    df["Value"] = pd.to_numeric(df["Close"], errors="coerce")

    # Drop invalid rows
    df = df[["Date", "Value"]].dropna()

    # Keep last N years logic
    cutoff = df["Date"].max() - pd.DateOffset(years=years)
    df = df[df["Date"] >= cutoff]

    df["Date"] = df["Date"].dt.strftime("%m/%d/%Y")
    df.to_csv(
        out_path,
        index=False,
        header=['"Date"', '"Value"'],
        quoting=1  # csv.QUOTE_ALL
    )

    return df


def get_and_save_fed_data (series_id: str):
    end_date = datetime.today()
    start_date = end_date - timedelta(days=365 * 10)

    start_str = start_date.strftime("%Y-%m-%d")
    end_str = end_date.strftime("%Y-%m-%d")

    url = "https://api.stlouisfed.org/fred/series/observations"

    params = {  
        "series_id": series_id,
        "api_key": API_KEY,
        "file_type": "json",
        "observation_start": start_str,
        "observation_end": end_str
    }

    response = requests.get(url, params=params)
    response.raise_for_status()

    data = response.json()

    df = pd.DataFrame(data["observations"])
    df["date"] = pd.to_datetime(df["date"])
    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    df = df.dropna(subset=["value"])

 
    file_name = f"{series_id}_last_10y.csv"
    file_path = os.path.join(os.getcwd(), file_name)

    df.to_csv(file_path, index=False)



get_and_save_fed_data("SP500")
get_and_save_fed_data("DGS10")
get_and_save_fed_data("DGS2")
get_and_save_fed_data("VIXCLS")
### 10 year bond rate but inflation adjusted by fed, no need to further process it
get_and_save_fed_data("DFII10")

fetch_gold_last_10y_csv("GOLD_last_10y.csv")