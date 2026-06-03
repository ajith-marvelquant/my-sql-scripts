import mysql.connector
from db_utils import DB_CONFIG

def delete_pe_from_sensex_call():
    """
    Deletes Put Option (PE) records from sensex_call table for specific dates.
    Target Dates: 260526 (2026-05-26) and 260527 (2026-05-27)
    """
    target_dates = [260526, 260527]
    table_name = "sensex_call"
    
    conn = None
    try:
        print(f"Connecting to database to clean {table_name}...")
        conn = mysql.connector.connect(**DB_CONFIG)
        cur = conn.cursor(buffered=True)
        
        for target_date in target_dates:
            print(f"\n--- Processing date: {target_date} ---")
            
            # 1. Count records to be deleted for logging
            count_sql = f"SELECT COUNT(*) FROM {table_name} WHERE date = %s AND symbol LIKE '%%PE'"
            cur.execute(count_sql, (target_date,))
            pe_count = cur.fetchone()[0]
            
            if pe_count == 0:
                print(f"No PE records found for date {target_date}.")
                continue
                
            print(f"Found {pe_count} PE records to delete.")
            
            # 2. Delete the records
            delete_sql = f"DELETE FROM {table_name} WHERE date = %s AND symbol LIKE '%%PE'"
            try:
                cur.execute(delete_sql, (target_date,))
                conn.commit()
                print(f"Successfully deleted {pe_count} PE records for date {target_date}.")
            except mysql.connector.Error as err:
                if err.errno == 1142:
                    print(f"ERROR: DELETE denied for user 'mahesh' on table {table_name}.")
                    print(f"Command: GRANT DELETE ON historicaldb.{table_name} TO 'mahesh'@'%';")
                else:
                    print(f"Database error during DELETE: {err}")
                break

        print("\nCleanup process finished.")
        
    except Exception as e:
        print(f"An unexpected error occurred: {e}")
    finally:
        if conn and conn.is_connected():
            cur.close()
            conn.close()

if __name__ == "__main__":
    # To execute the cleanup, run: python delete_pe_from_sensex_call.py
    delete_pe_from_sensex_call()
