import mysql.connector
from mysql.connector import Error
import os
from dotenv import load_dotenv

load_dotenv()

def get_connection():
    try:
        connection = mysql.connector.connect(
            host=os.getenv("MYSQLHOST", "localhost"),
            user=os.getenv("MYSQLUSER", "root"),
            password=os.getenv("MYSQLPASSWORD", "AIWEEB"), # Your local PW
            database=os.getenv("MYSQLDATABASE", "balance"),
            port=os.getenv("MYSQLPORT", 3306)
        )
        return connection
    except Error as e:
        print(f"❌ Database connection failed: {e}")
        return None

def setup_v2_schema():
    """Ensures the database has the columns needed to shut down the 'calculator' critique."""
    conn = get_connection()
    if not conn: return
    
    cursor = conn.cursor()
    try:
        # Add 'status' and 'actual_hours' to tasks if they don't exist
        # This allows for 'In Progress' and 'Cancelled' states
        cursor.execute("""
            ALTER TABLE tasks 
            ADD COLUMN IF NOT EXISTS status ENUM('pending', 'in-progress', 'completed', 'cancelled') DEFAULT 'pending',
            ADD COLUMN IF NOT EXISTS actual_hours_spent FLOAT DEFAULT 0;
        """)
        
        # Add a recovery_points column to track rest
        cursor.execute("""
            ALTER TABLE fatigue_history 
            ADD COLUMN IF NOT EXISTS recovery_points FLOAT DEFAULT 0;
        """)
        
        conn.commit()
        print("✅ Database Schema V2.0 verified.")
    except Error as e:
        print(f"⚠️ Schema update skipped or failed: {e}")
    finally:
        cursor.close()
        conn.close() 