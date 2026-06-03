import mysql.connector
from db_utils import DB_CONFIG

def clean_options_duplicates(table_name="nifty_call", target_date=260527):
    """
    Cleans duplicate records from an options table (like nifty_call) for a specific date.
    """
    conn = None
    try:
        print(f"Connecting to database to clean {table_name} for date {target_date}...")
        conn = mysql.connector.connect(**DB_CONFIG)
        cur = conn.cursor(buffered=True)
        
        # 1. Get unique records for options table
        # Columns: date, time, symbol, strike, expiry, open, high, low, close, volume, oi, coi
        columns = "date, time, symbol, strike, expiry, open, high, low, close, volume, oi, coi"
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
            print(f"No duplicates found for {table_name} on this date. Exiting.")
            return

        print(f"Attempting to remove {duplicate_count} duplicate records from {table_name}...")

        # 3. Delete all records for this date
        try:
            cur.execute(f"DELETE FROM {table_name} WHERE date = {target_date}")
            print(f"Successfully deleted all {total_records} records for date {target_date}.")
        except mysql.connector.Error as err:
            if err.errno == 1142:
                print(f"\nERROR: DELETE command denied for user 'mahesh' on {table_name}.")
                print("Command: GRANT DELETE ON historicaldb.* TO 'mahesh'@'%';")
            else:
                print(f"Database error during DELETE: {err}")
            return

        # 4. Re-insert the unique records
        if unique_records:
            placeholders = ", ".join(["%s"] * len(columns.split(", ")))
            insert_sql = f"INSERT INTO {table_name} ({columns}) VALUES ({placeholders})"
            cur.executemany(insert_sql, unique_records)
            conn.commit()
            print(f"Successfully re-inserted {unique_count} unique records into {table_name}.")
            print("Cleanup complete!")
        
    except Exception as e:
        print(f"An unexpected error occurred: {e}")
    finally:
        if conn and conn.is_connected():
            cur.close()
            conn.close()

if __name__ == "__main__":
    # You can change the table name here to clean nifty_put, banknifty_call, etc.
    clean_options_duplicates("banknifty_call", 260527)
