import mysql.connector
from mysql.connector import errorcode
import pandas as pd
try:
    from logzero import logger
except ImportError:
    import logging
    logger = logging.getLogger(__name__)

DB_CONFIG = {
    "host": "106.51.63.60",
    "port": 3306,
    "user": "mahesh",
    "password": "mahesh_123",
    "database": "historicaldb",
}

TABLE_SCHEMAS = {
    "cash": """
        CREATE TABLE IF NOT EXISTS {table_name} (
            `date`    INT,
            `time`    INT,
            `symbol`  VARCHAR(50),
            `open`    BIGINT,
            `high`    BIGINT,
            `low`     BIGINT,
            `close`   BIGINT,
            UNIQUE KEY (`date`, `time`, `symbol`)
        )
    """,
    "future": """
        CREATE TABLE IF NOT EXISTS {table_name} (
            `date`    INT,
            `time`    INT,
            `symbol`  VARCHAR(50),
            `open`    BIGINT,
            `high`    BIGINT,
            `low`     BIGINT,
            `close`   BIGINT,
            `volume`  BIGINT,
            `oi`      BIGINT,
            `coi`     BIGINT,
            UNIQUE KEY (`date`, `time`, `symbol`)
        )
    """,
    "options": """
        CREATE TABLE IF NOT EXISTS {table_name} (
            `date`    INT,
            `time`    INT,
            `symbol`  VARCHAR(50),
            `strike`  INT,
            `expiry`  INT,
            `open`    BIGINT,
            `high`    BIGINT,
            `low`     BIGINT,
            `close`   BIGINT,
            `volume`  BIGINT,
            `oi`      BIGINT,
            `coi`     BIGINT,
            UNIQUE KEY (`date`, `time`, `symbol`)
        )
    """,
    "greeks": """
        CREATE TABLE IF NOT EXISTS {table_name} (
            `date`    INT,
            `time`    INT,
            `symbol`  VARCHAR(50),
            `expiry`  VARCHAR(20),
            `strike`  FLOAT,
            `type`    VARCHAR(5),
            `delta`   FLOAT,
            `gamma`   FLOAT,
            `theta`   FLOAT,
            `vega`    FLOAT,
            `iv`      FLOAT,
            UNIQUE KEY (`date`, `time`, `symbol`, `expiry`, `strike`, `type`)
        )
    """
}

INSERT_SQL = {
    "cash": "REPLACE INTO {table_name} (`date`, `time`, `symbol`, `open`, `high`, `low`, `close`) VALUES (%s, %s, %s, %s, %s, %s, %s)",
    "future": "REPLACE INTO {table_name} (`date`, `time`, `symbol`, `open`, `high`, `low`, `close`, `volume`, `oi`, `coi`) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
    "options": "REPLACE INTO {table_name} (`date`, `time`, `symbol`, `strike`, `expiry`, `open`, `high`, `low`, `close`, `volume`, `oi`, `coi`) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
    "greeks": "REPLACE INTO {table_name} (`date`, `time`, `symbol`, `expiry`, `strike`, `type`, `delta`, `gamma`, `theta`, `vega`, `iv`) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)"
}

def get_connection():
    try:
        return mysql.connector.connect(**DB_CONFIG)
    except mysql.connector.Error as err:
        if err.errno == errorcode.ER_ACCESS_DENIED_ERROR:
            logger.error("Access denied: check user or password")
        elif err.errno == errorcode.ER_BAD_DB_ERROR:
            logger.error("Database does not exist")
        else:
            logger.error(f"MySQL error: {err}")
        return None

def create_table_if_not_exists(table_name, schema_type):
    conn = get_connection()
    if not conn:
        return False
    try:
        cur = conn.cursor(buffered=True)
        # Check if table exists first to avoid permission issues with CREATE TABLE IF NOT EXISTS
        cur.execute("SHOW TABLES LIKE %s", (table_name,))
        if not cur.fetchone():
            logger.info(f"Table {table_name} does not exist. Attempting to create it...")
            sql = TABLE_SCHEMAS.get(schema_type, TABLE_SCHEMAS["cash"]).format(table_name=table_name)
            cur.execute(sql)
            conn.commit()
        
        # Migration: Add 'coi' column if it's missing (for older tables)
        if schema_type in ["future", "options"]:
            try:
                cur.execute(f"SHOW COLUMNS FROM {table_name} LIKE 'coi'")
                result = cur.fetchone()
                if not result:
                    logger.info(f"Adding missing 'coi' column to {table_name}")
                    cur.execute(f"ALTER TABLE {table_name} ADD COLUMN `coi` BIGINT DEFAULT 0")
                    conn.commit()
            except Exception as e:
                logger.warning(f"COI Migration failed for {table_name}: {e}")

        # Standardize Indexes: Ensure consistent naming and structure
        try:
            # 1. Get all unique indexes
            cur.execute(f"SHOW INDEX FROM {table_name} WHERE Non_unique = 0 AND Key_name != 'PRIMARY'")
            indexes = cur.fetchall()
            
            # Determine correct columns for this schema
            if schema_type == "greeks":
                correct_cols = ["date", "time", "symbol", "expiry", "strike", "type"]
            else:
                correct_cols = ["date", "time", "symbol"]
            
            found_correct_index = False
            for idx in indexes:
                idx_name = idx[2]
                # Check if this index covers our columns (by getting all parts of this index)
                cur.execute(f"SHOW INDEX FROM {table_name} WHERE Key_name = %s", (idx_name,))
                parts = sorted([part[4] for part in cur.fetchall()]) # column_name is 5th field
                
                if parts == sorted(correct_cols):
                    if idx_name == 'idx_unique_data':
                        found_correct_index = True
                    else:
                        logger.info(f"Renaming index '{idx_name}' to 'idx_unique_data' for {table_name}")
                        cur.execute(f"ALTER TABLE {table_name} DROP INDEX `{idx_name}`")
                        cur.execute(f"ALTER TABLE {table_name} ADD UNIQUE INDEX `idx_unique_data` ({', '.join([f'`{c}`' for c in correct_cols])})")
                        found_correct_index = True
                        break
            
            if not found_correct_index:
                logger.info(f"Adding UNIQUE index to {table_name}...")
                cur.execute(f"ALTER TABLE {table_name} ADD UNIQUE INDEX `idx_unique_data` ({', '.join([f'`{c}`' for c in correct_cols])})")
            
            conn.commit()
        except Exception as e:
            logger.debug(f"Index optimization skipped (possibly permission denied) for {table_name}: {e}")
                
        cur.close()
        return True
    except mysql.connector.Error as err:
        if err.errno == 1142: # Permission denied
            logger.warning(f"Permission denied for schema operations on {table_name}. Checking if table exists anyway...")
            cur.execute("SHOW TABLES LIKE %s", (table_name,))
            if cur.fetchone():
                logger.info(f"Table {table_name} exists. Proceeding with insertion.")
                return True
        logger.error(f"Error creating/verifying table {table_name}: {err}")
        return False
    finally:
        conn.close()

def push_dataframe_to_mysql(df, table_name, schema_type):
    if df is None or len(df) == 0:
        logger.warning(f"No data to push to {table_name}")
        return False

    if not create_table_if_not_exists(table_name, schema_type):
        return False

    conn = get_connection()
    if not conn:
        return False

    try:
        conn.autocommit = False
        cur = conn.cursor(buffered=True)

        # Scale prices by 100 for BIGINT storage
        df_db = df.copy()
        for col in ['open', 'high', 'low', 'close']:
            if col in df_db.columns:
                df_db[col] = (df_db[col] * 100).round().astype(int)

        # Handle COI calculation for options and futures
        if schema_type in ["options", "future"] and "oi" in df_db.columns:
            if "coi" not in df_db.columns or df_db["coi"].isnull().all():
                # Ensure sorted for calculation (symbol, date, time)
                sort_cols = []
                for c in ["symbol", "date", "time"]:
                    if c in df_db.columns:
                        sort_cols.append(c)
                
                if sort_cols:
                    df_db = df_db.sort_values(sort_cols)
                
                if "symbol" in df_db.columns:
                    df_db["coi"] = df_db.groupby("symbol")["oi"].diff().fillna(0).astype(int)
                else:
                    df_db["coi"] = df_db["oi"].diff().fillna(0).astype(int)

        # Prepare records for insertion
        if schema_type == "options":
            cols = ["date", "time", "symbol", "strike", "expiry", "open", "high", "low", "close", "volume", "oi", "coi"]
        elif schema_type == "future":
            cols = ["date", "time", "symbol", "open", "high", "low", "close", "volume", "oi", "coi"]
        elif schema_type == "greeks":
            cols = ["date", "time", "symbol", "expiry", "strike", "type", "delta", "gamma", "theta", "vega", "iv"]
        else: # cash
            cols = ["date", "time", "symbol", "open", "high", "low", "close"]

        # Ensure all columns exist
        for col in cols:
            if col not in df_db.columns:
                df_db[col] = 0

        # Prepare records for insertion
        records = df_db[cols].values.tolist()
        
        # Prepare SQL with ON DUPLICATE KEY UPDATE for reliability and to bypass DELETE permission restrictions
        cols_str = ", ".join([f"`{c}`" for c in cols])
        placeholders = ", ".join(["%s"] * len(cols))
        
        # Determine unique key columns based on schema
        unique_key_cols = ["date", "time", "symbol"]
        if schema_type == "greeks":
            unique_key_cols = ["date", "time", "symbol", "expiry", "strike", "type"]
            
        # Build UPDATE part: Update all columns that are NOT part of the unique key
        update_parts = []
        for c in cols:
            if c not in unique_key_cols:
                update_parts.append(f"`{c}` = VALUES(`{c}`)")
        
        if update_parts:
            sql = f"INSERT INTO {table_name} ({cols_str}) VALUES ({placeholders}) ON DUPLICATE KEY UPDATE {', '.join(update_parts)}"
        else:
            # If no non-key columns, just use INSERT IGNORE
            sql = f"INSERT IGNORE INTO {table_name} ({cols_str}) VALUES ({placeholders})"
        
        # Batch insertion
        batch_size = 1000
        
        for i in range(0, len(records), batch_size):
            batch = records[i:i + batch_size]
            if i == 0:
                logger.info(f"Executing SQL: {sql[:100]}...")
            try:
                cur.executemany(sql, batch)
                conn.commit()
            except mysql.connector.Error as err:
                if err.errno == 1142: # Permission denied for UPDATE/DELETE
                    logger.warning(f"Permission denied for overwrite (UPDATE/DELETE) on {table_name}. Falling back to INSERT IGNORE.")
                    fallback_sql = f"INSERT IGNORE INTO {table_name} ({cols_str}) VALUES ({placeholders})"
                    cur.executemany(fallback_sql, batch)
                    conn.commit()
                else:
                    raise err
        
        logger.info(f"Successfully pushed {len(df)} records to {table_name}")
        cur.close()
        return True
    except mysql.connector.Error as err:
        logger.error(f"Error pushing data to {table_name}: {err}")
        conn.rollback()
        return False
    finally:
        conn.close()
