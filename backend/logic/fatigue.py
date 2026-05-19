from datetime import datetime
from db import get_connection

def calculate_reactive_load(user_id):
    """
    The Event-Driven Fatigue Core Engine.
    Processes task states dynamically to calculate current cognitive fatigue vs potential day load.
    """
    conn = get_connection()
    if not conn:
        return None
        
    cursor = conn.cursor(dictionary=True)
    today = datetime.now().strftime("%Y-%m-%d")
    
    try:
        # 1. Fetch all tasks for the user scheduled or modified today
        cursor.execute("""
            SELECT difficulty, priority, hours_planned, actual_hours_spent, status
            FROM tasks
            WHERE user_id = %s AND (DATE(recorded_at) = %s OR status = 'in-progress')
        """, (user_id, today))
        tasks = cursor.fetchall()
        
        # Initialize engine tracking buckets
        potential_load = 0.0
        actual_fatigue_accumulated = 0.0
        active_drain_multiplier = 1.0
        
        for task in tasks:
            # Difficulty weight scale (1-5) and Priority weight scale (1-3)
            diff_weight = float(task["difficulty"])
            prio_weight = float(task["priority"])
            planned_hours = float(task["hours_planned"])
            actual_hours = float(task["actual_hours_spent"])
            
            # Context-Aware Calculation Loop based on the Task State Machine
            if task["status"] == "pending":
                # Pending tasks ONLY contribute to morning 'Potential Load'
                potential_load += (planned_hours * diff_weight * (prio_weight * 0.2 + 0.8))
                
            elif task["status"] == "in-progress":
                # Active tasks act as an ongoing drain modifier accelerating fatigue over time
                active_drain_multiplier += (diff_weight * 0.15)
                potential_load += (planned_hours * diff_weight)
                
            elif task["status"] == "completed":
                # Actual fatigue ONLY locks in upon explicit task completion events
                # If cognitive overrun occurred (actual hours > planned), amplify the fatigue
                time_factor = max(actual_hours, planned_hours)
                overrun_penalty = 1.3 if actual_hours > planned_hours else 1.0
                
                actual_fatigue_accumulated += (time_factor * diff_weight * overrun_penalty)
                
            elif task["status"] == "cancelled":
                # Cancelled tasks are completely skipped by the arithmetic loop, 
                # dropping the load back down automatically.
                continue

        # 2. Factor in logged recovery events (breaks, gym, rest) to reduce fatigue
        cursor.execute("""
            SELECT SUM(actual_hours_spent) as rest_hours 
            FROM tasks 
            WHERE user_id = %s AND status = 'completed' AND title LIKE '%%Break%%'
        """, (user_id,))
        rest_data = cursor.fetchone()
        rest_hours = float(rest_data["rest_hours"]) if rest_data and rest_data["rest_hours"] else 0.0
        
        # Mathematical reduction factor: 1 hour of rest counters significant cognitive points
        recovery_mitigation = rest_hours * 25.0
        
        # Calculate final normalized baseline metrics (capped between 0 and 100)
        final_fatigue = (actual_fatigue_accumulated * active_drain_multiplier) - recovery_mitigation
        final_fatigue = max(0.0, min(100.0, final_fatigue))
        
        # 3. Determine dynamic risk thresholds based on execution state
        if final_fatigue < 35:
            risk_level = "Balanced"
        elif final_fatigue < 75:
            risk_level = "Moderate Fatigue"
        else:
            risk_level = "High Overload"
            
        # 4. Save the calculated reactive state into history for Claude's UI tracking
        cursor.execute("""
            INSERT INTO fatigue_history (user_id, fatigue_score, risk_level, recorded_at)
            VALUES (%s, %s, %s, NOW())
        """, (user_id, final_fatigue, risk_level))
        
        conn.commit()
        print(f"⚡ Engine Recalibration: Fatigue={final_fatigue:.1f} | State={risk_level}")
        
        return {
            "fatigue_score": round(final_fatigue, 1),
            "risk_level": risk_level,
            "potential_load": round(potential_load, 1)
        }
        
    except Exception as e:
        print(f"❌ Fatigue calculation execution crash: {e}")
        return None
    finally:
        cursor.close()
        conn.close() 