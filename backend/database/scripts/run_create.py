"""
# file: run_create.py
# description: This script connects to a PostgreSQL database and 
# runs a series of SQL scripts to create the necessary schema, 
# tables, hypertables, and indexes.
# Date: 26-06-2025
"""

import os
import psycopg2
import subprocess
import sys
from dotenv import load_dotenv
from urllib.parse import urlparse
from pathlib import Path
from training_data_news import data_insert

# Connect to the PostgreSQL database using the DATABASE_URL from .env file
def connect_db():
    load_dotenv()
    database_url = os.getenv("DATABASE_URL")
    try:
        result = urlparse(database_url)
        conn = psycopg2.connect(
            host=result.hostname,
            port=result.port,
            dbname=str(result.path).lstrip('/'),
            user=result.username,
            password=result.password
        )
        print("Database connection established.")
        return conn
    except Exception as e:
        print(f"Error connecting to the database:\n{e}")
        return None

def _run_sql(cur, sql_text:str, fname: str):
    if not sql_text.strip():
        return
    print(f"Running {fname}...")
    cur.execute(sql_text)

def _read_file(path: Path) -> str:
    with path.open("r", encoding="utf-8") as f:
        return f.read()
    
def _ensure_extensions(conn):
    print(f"Ensuring required extensions...")
    with conn.cursor() as cur:
        try:
            cur.execute("CREATE EXTENSION IF NOT EXISTS pgcrypto;")
            cur.execute("CREATE EXTENSION IF NOT EXISTS timescaledb;")
            conn.commit()
            print(f"Extension ensured (pgcrypto, timescaledb).")
        except Exception as e:
            conn.rollback()
            print(f"Error ensuring extensions: \n{e}")
            raise
def _schema_exists(conn) -> bool:
    print(f"Checking if baseline schame exists...")
    with conn.cursor() as cur:
        try:
            cur.execute("""SELECT EXISTS (SELECT FROM information_schema.tables WHERE table_schema = 'auth' AND table_name = 'users');""")
            return cur.fetchone()[0]
        except Exception as e:
            conn.rollback()
            print(f"Error during schema check:\n{e}")
            return False

# Run the SQL scripts to create schema, tables, hypertables, and indexes
# Checks if the schema already exists before running the scripts
def run_schema(conn):

    base_dir = Path(__file__).resolve().parent
    schema_dir = (base_dir/ "../schema").resolve()

    if not schema_dir.exists():
        print(f"Schema directory not found: {schema_dir}")
        return
    if _schema_exists(conn):
        print("Schema already exists.")
        return
    _ensure_extensions(conn)
# Prepare the list of SQL files to run. Done manually so that order of execution is preserved
    ordered_core_files = [
        "create_schema.sql",
        "create_tables.sql",
        "create_hypertables.sql",
        "archive_schema.sql",
        "create_index.sql",
        "insert_data.sql",
    ]

    sql_paths = []
    for fname in ordered_core_files:
        p = schema_dir / fname
        if not p.exists():
            print(f"WARNING: expected core schema file not found: {p}")
        sql_paths.append(p)           
   
    # Execute each SQL file in a single transaction
    print("Executing create scripts...")
    with conn.cursor() as cur:
        try:
            for file_path in sql_paths:
                if not file_path.exists():
                    print(f"Skipping missing file: {file_path.name}")
                    continue
                _run_sql(cur, _read_file(file_path), file_path.name)

            data_insert(conn)
            conn.commit()
            print("All create scripts executed successfully in one transaction.")
        except Exception as e:
            conn.rollback()
            print(f"Error during script execution. Rolled back.\n{e}")


def run_procedures(conn):
    base_dir = Path(__file__).resolve().parent
    proc_dir = (base_dir/ "../procedures").resolve()

    if not proc_dir.exists():
        print(f"Procedure directory not found: {proc_dir}")
        return
    # Running the stored procedures to create the necessary functions
    print("Running stored procedures...")
    sql_files = sorted([p for p in proc_dir.iterdir() if p.suffix.lower() == ".sql"], key = lambda p: p.name)

    with conn.cursor() as cur:
        try:
            for p in sql_files:
                _run_sql(cur, _read_file(p), p.name)
            conn.commit()
            print("All stored procedures executed successfully.")
        except Exception as e:
            conn.rollback()
            print(f"Error during stored procedure execution. Rolled back.\n{e}")


def run_asset_preference_scripts():
    """
    Run asset preference initialization scripts to extend cryptocurrencies table
    and populate with default assets (15 cryptos + stocks/forex/futures)
    """
    base_dir = Path(__file__).resolve().parent
    
    # Define the scripts to run in order
    scripts = [
        "migrate_asset_preferences.py",
        "clean_and_reset_assets.py"
    ]
    
    print("\n" + "="*60)
    print("Running asset preference initialization scripts...")
    print("="*60)
    
    for script_name in scripts:
        script_path = base_dir / script_name
        
        if not script_path.exists():
            print(f"WARNING: Script not found: {script_path}")
            continue
        
        try:
            print(f"\nExecuting {script_name}...")
            # Run the script using subprocess
            result = subprocess.run(
                [sys.executable, str(script_path)],
                capture_output=True,
                text=True,
                cwd=str(base_dir)
            )
            
            # Print the output
            if result.stdout:
                print(result.stdout)
            
            if result.returncode != 0:
                print(f"ERROR: {script_name} failed with exit code {result.returncode}")
                if result.stderr:
                    print(f"Error output:\n{result.stderr}")
            else:
                print(f"✓ {script_name} completed successfully")
                
        except Exception as e:
            print(f"ERROR: Exception while running {script_name}:\n{e}")
    
    print("\n" + "="*60)
    print("Asset preference initialization completed")
    print("="*60 + "\n")

def ensure_influencer_support(conn):
    """
    Ensures influencer-related tables/columns exist even if DB was already initialized.
    Safe to run repeatedly.
    """
    with conn.cursor() as cur:
        cur.execute("""
        DO $$
        BEGIN
            IF NOT EXISTS (
                SELECT 1 FROM information_schema.tables
                WHERE table_schema='auth' AND table_name='influencer_codes'
            ) THEN
                CREATE TABLE auth.influencer_codes (
                    code TEXT PRIMARY KEY,
                    influencer_name TEXT,
                    is_active BOOLEAN DEFAULT TRUE,
                    created_at TIMESTAMPTZ DEFAULT NOW(),
                    updated_at TIMESTAMPTZ DEFAULT NOW()
                );
            END IF;

            IF NOT EXISTS (
                SELECT 1 FROM information_schema.columns
                WHERE table_schema='auth' AND table_name='users' AND column_name='user_type'
            ) THEN
                ALTER TABLE auth.users ADD COLUMN user_type TEXT;
                UPDATE auth.users SET user_type='normal' WHERE user_type IS NULL;
                ALTER TABLE auth.users ALTER COLUMN user_type SET DEFAULT 'normal';
                ALTER TABLE auth.users ALTER COLUMN user_type SET NOT NULL;
                ALTER TABLE auth.users ADD CONSTRAINT users_user_type_check
                    CHECK (user_type IN ('normal','special'));
            END IF;

            IF NOT EXISTS (
                SELECT 1 FROM information_schema.columns
                WHERE table_schema='auth' AND table_name='users' AND column_name='influencer_code'
            ) THEN
                ALTER TABLE auth.users ADD COLUMN influencer_code TEXT;
            END IF;

            IF NOT EXISTS (
                SELECT 1 FROM information_schema.table_constraints
                WHERE table_schema='auth' AND table_name='users'
                  AND constraint_type='FOREIGN KEY'
                  AND constraint_name='fk_users_influencer_code'
            ) THEN
                ALTER TABLE auth.users
                    ADD CONSTRAINT fk_users_influencer_code
                    FOREIGN KEY (influencer_code) REFERENCES auth.influencer_codes(code);
            END IF;
        END $$;
        """)
    conn.commit()

# Main function to connect to the database and run the scripts
if __name__ == "__main__":
    conn = connect_db()
    if conn:
        print("conn created")
        run_schema(conn)
        ensure_influencer_support(conn)
        run_procedures(conn)
        data_insert(conn)
        
        # Run asset preference initialization scripts
        run_asset_preference_scripts()
        
        print("Scripts executed successfully.")
        conn.close()
