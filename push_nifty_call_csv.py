import pandas as pd
import mysql.connector
from db_utils import DB_CONFIG, logger
import sys
import os

def push_csv_to_nifty_call(csv_path):
    if not os.path.exists(csv_path):
        print(f"Error: CSV file not found at {csv_path}")
        return

    print(f"Reading CSV from {csv_path}...")
    try:
        df = pd.read_csv(csv_path)
    except Exception as e:
        print(f"Error reading CSV: {e}")
        return

    # Preprocessing
    print("Preprocessing data...")
    try:
        # Convert date DD-MM-YYYY to YYMMDD (int)
        df['date_dt'] = pd.to_datetime(df['date'], format='%d-%m-%Y')
        df['date_int'] = df['date_dt'].dt.strftime('%y%m%d').astype(int)

        # Convert expiry DD-MM-YYYY to YYMMDD (int)
        df['expiry_dt'] = pd.to_datetime(df['expiry'], format='%d-%m-%Y')
        df['expiry_int'] = df['expiry_dt'].dt.strftime('%y%m%d').astype(int)

        # Convert time HH:MM:SS to total seconds from start of day (e.g., 09:15:00 -> 33300)
        df['time_int'] = pd.to_timedelta(df['time']).dt.total_seconds().astype(int)

        # Scale prices by 100
        for col in ['open', 'high', 'low', 'close']:
            df[col] = (df[col] * 100).round().astype(int)

        # Calculate COI (Change in OI) if not present
        # Note: This is simplified. For a better COI, we'd need previous day data.
        # Here we just set it to 0 or calculate diff within the CSV if multiple timestamps exist.
        df = df.sort_values(['symbol', 'date_int', 'time_int'])
        df['coi'] = df.groupby('symbol')['oi'].diff().fillna(0).astype(int)

    except Exception as e:
        print(f"Error during preprocessing: {e}")
        return

    conn = None
    try:
        print("Connecting to database...")
        conn = mysql.connector.connect(**DB_CONFIG)
        cur = conn.cursor(buffered=True)

        table_name = "nifty_call"
        
        # Get existing records to skip
        # We only need to check for the dates present in the CSV
        target_dates = df['date_int'].unique().tolist()
        date_placeholders = ', '.join(['%s'] * len(target_dates))
        
        print(f"Fetching existing records for dates: {target_dates}...")
        check_query = f"""
            SELECT date, time, strike, expiry 
            FROM {table_name} 
            WHERE date IN ({date_placeholders})
        """
        cur.execute(check_query, target_dates)
        existing_records = set(cur.fetchall())
        print(f"Found {len(existing_records)} existing records in database.")

        # Prepare records for insertion
        new_records = []
        skipped_count = 0
        
        for _, row in df.iterrows():
            record_key = (row['date_int'], row['time_int'], int(row['strike']), row['expiry_int'])
            if record_key in existing_records:
                skipped_count += 1
                continue
            
            new_records.append((
                row['date_int'],
                row['time_int'],
                row['symbol'],
                int(row['strike']),
                row['expiry_int'],
                int(row['open']),
                int(row['high']),
                int(row['low']),
                int(row['close']),
                int(row['volume']),
                int(row['oi']),
                int(row['coi'])
            ))

        print(f"Skipped {skipped_count} existing records.")
        print(f"Found {len(new_records)} new records to push.")

        if new_records:
            insert_sql = f"""
                INSERT INTO {table_name} 
                (date, time, symbol, strike, expiry, open, high, low, close, volume, oi, coi) 
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """
            # Batch insert
            batch_size = 5000
            for i in range(0, len(new_records), batch_size):
                batch = new_records[i:i+batch_size]
                cur.executemany(insert_sql, batch)
                conn.commit()
                print(f"Pushed batch {i//batch_size + 1}/{(len(new_records)-1)//batch_size + 1}")
            
            print("All new records pushed successfully!")
        else:
            print("No new records to push.")

    except mysql.connector.Error as err:
        print(f"Database error: {err}")
    except Exception as e:
        print(f"An unexpected error occurred: {e}")
    finally:
        if conn and conn.is_connected():
            cur.close()
            conn.close()

if __name__ == "__main__":
    csv_file = r"c:\Users\user\Desktop\datas_main_scripts\data\nifty_options_all_2026-05-26.csv"
    push_csv_to_nifty_call(csv_file)
