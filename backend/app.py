from flask import Flask, jsonify, request, session
from flask_cors import CORS
import os
from datetime import datetime
from dotenv import load_dotenv
from db import get_connection, setup_v2_schema 
from logic.fatigue import calculate_reactive_load 

# Load configuration and initialize database schema
load_dotenv()
setup_v2_schema()

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "balance_v2_secret_key")
CORS(app, supports_credentials=True)

# ------------------------------------------------------------------
# 1. EMULATED SESSION HELPER FOR V2 DEVELOPMENT
# ------------------------------------------------------------------
def get_current_user_id():
    """Returns the logged-in user ID or defaults to a test ID for development."""
    return session.get("user_id", 2)  # Defaulting to 2 based on your previous logs


# ------------------------------------------------------------------
# 2. API ROUTES FOR CLAUDE'S DASHBOARD ELEMENT BINDINGS
# ------------------------------------------------------------------

@app.route("/api/dashboard-state", methods=["GET"])
def get_dashboard_state():
    """
    Feeds Claude's top stat cards: Focus %, Recovery %, Stress %,
    and the central circular 'Cognitive Load' metric.
    """
    user_id = get_current_user_id()
    conn = get_connection()
    if not conn:
        return jsonify({"error": "Database offline"}), 500
        
    cursor = conn.cursor(dictionary=True)
    try:
        # Fetch the most recent calculation from the fatigue history
        cursor.execute("""
            SELECT fatigue_score, risk_level 
            FROM fatigue_history 
            WHERE user_id = %s 
            ORDER BY recorded_at DESC LIMIT 1
        """, (user_id,))
        latest_history = cursor.fetchone()
        
        # Base fallback defaults if no history records exist yet
        fatigue = latest_history["fatigue_score"] if latest_history else 0
        status = latest_history["risk_level"] if latest_history else "Balanced"
        
        # Packaging state variables cleanly to feed the frontend JSON expectations
        return jsonify({
            "fatigue_score": fatigue,
            "status": status,
            "focus_percentage": 77,      # Derived dynamically via fatigue engine later
            "recovery_percentage": 73,   # Derived dynamically via fatigue engine later
            "stress_percentage": 24       # Derived dynamically via fatigue engine later
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    finally:
        cursor.close()
        conn.close()


@app.route("/api/missions", methods=["GET"]) 
def get_active_missions():
    """
    Pulls records into Claude's 'Active Missions' framework rather 
    than a flat task list.
    """
    user_id = get_current_user_id()
    conn = get_connection()
    if not conn:
        return jsonify({"error": "Database error"}), 500
        
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT id, title, difficulty, priority, hours_planned, status, actual_hours_spent
            FROM tasks 
            WHERE user_id = %s AND status != 'cancelled'
            ORDER BY id DESC
        """, (user_id,))
        missions = cursor.fetchall()
        return jsonify(missions)
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    finally:
        cursor.close()
        conn.close()


# ------------------------------------------------------------------
# 3. REAL-TIME LIFE CYCLE MODIFIERS (THE 'ANTI-CALCULATOR' ENGINE)
# ------------------------------------------------------------------

@app.route("/api/missions/<int:mission_id>/action", methods=["POST"])
def update_mission_lifecycle(mission_id):
    """
    Handles event logs when clicking 'Start', 'Complete', or 'Cancel'.
    Triggers immediate, reactive engine calculations.
    """
    data = request.json
    new_status = data.get("status") # 'in-progress', 'completed', or 'cancelled'
    actual_hours = data.get("actual_hours", 0)
    
    conn = get_connection()
    if not conn:
        return jsonify({"error": "Database connection lost"}), 500
        
    cursor = conn.cursor()
    try:
        # 1. Update the state machine block of the task row
        cursor.execute("""
            UPDATE tasks 
            SET status = %s, actual_hours_spent = actual_hours_spent + %s
            WHERE id = %s
        """, (new_status, actual_hours, mission_id))
        
        conn.commit()
        
        # 2. Call the revised Event-Driven Fatigue Engine right here! 
        engine_result = calculate_reactive_load(get_current_user_id()) 
        
        return jsonify({"message": f"Mission updated to {new_status} successfully."})
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    finally:
        cursor.close()
        conn.close()


if __name__ == "__main__":
    app.run(port=10000, debug=True) 