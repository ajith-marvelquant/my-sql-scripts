import mysql.connector
from db_utils import DB_CONFIG, logger

def clean_nifty_duplicates():
    """
    Cleans duplicate records from nifty_cash for a specific date.
    Logic:
    1. Fetch all unique records for the date.
    2. Delete all records for that date.
    3. Re-insert only the unique records.
    """
    target_date = 260529  # Date format YYMMDD for 2026-05-27
    table_name = "crudeoil_future"
    
    conn = None
    try:
        print(f"Connecting to database to clean {table_name} for date {target_date}...")
        conn = mysql.connector.connect(**DB_CONFIG)
        cur = conn.cursor(buffered=True)
        
        # 1. Get unique records
        # We select all columns to ensure we can re-insert them exactly
        columns = "date, time, symbol, open, high, low, close, volume, oi, coi"
        cur.execute(f"SELECT DISTINCT {columns} FROM {table_name} WHERE date = {target_date}")
        unique_records = cur.fetchall()
        
        # 2. Get total count for logging
        cur.execute(f"SELECT COUNT(*) FROM {table_name} WHERE date = {target_date}")
        total_records = cur.fetchone()[0]
        
        unique_count = len(unique_records)
        duplicate_count = total_records - unique_count
        
        print(f"Found {total_records} total records.")
        print(f"Found {unique_count} unique records.")
        
        if duplicate_count <= 0:
            print("No duplicates found for this date. Exiting.")
            return

        print(f"Attempting to remove {duplicate_count} duplicate records...")

        # 3. Delete all records for this date
        try:
            cur.execute(f"DELETE FROM {table_name} WHERE date = {target_date}")
            print(f"Successfully deleted all {total_records} records for date {target_date}.")
        except mysql.connector.Error as err:
            if err.errno == 1142:
                print(f"\nERROR: DELETE command denied for user 'mahesh' on table {table_name}.")
                print("You must grant DELETE permissions to fix this, or use a user with higher privileges.")
                print(f"Command: GRANT DELETE ON historicaldb.{table_name} TO 'mahesh'@'%';")
            else:
                print(f"Database error during DELETE: {err}")
            return

        # 4. Re-insert the unique records
        if unique_records:
            placeholders = ", ".join(["%s"] * len(columns.split(", ")))
            insert_sql = f"INSERT INTO {table_name} ({columns}) VALUES ({placeholders})"
            cur.executemany(insert_sql, unique_records)
            conn.commit()
            print(f"Successfully re-inserted {unique_count} unique records.")
            print("Cleanup complete!")
        
    except Exception as e:
        print(f"An unexpected error occurred: {e}")
    finally:
        if conn and conn.is_connected():
            cur.close()
            conn.close()

if __name__ == "__main__":
    clean_nifty_duplicates()
