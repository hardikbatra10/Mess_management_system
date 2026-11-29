from flask import Flask, jsonify, request, send_from_directory
import mysql.connector
from flask_cors import CORS
import os
from backend.db_config import get_db_connection
from backend.config import Config
from datetime import date, datetime, timedelta

# --------- App Setup ---------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FRONTEND_DIST_DIR = os.path.join(os.path.dirname(BASE_DIR), 'frontend', 'dist')

app = Flask(__name__, static_folder=FRONTEND_DIST_DIR, static_url_path='/')
# Allow the Vite dev server on any local port (it moves to 5174, 5175... if 5173 is busy).
CORS(app, origins=[r"http://localhost:\d+", r"http://127\.0\.0\.1:\d+"], supports_credentials=True)

def auto_mark_present():
    conn = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        now = datetime.now()
        two_hours_from_now = now + timedelta(hours=2)

        # Fetch meals starting in the next 2 hours
        cursor.execute("""
            SELECT meal_id
            FROM Meals M
            JOIN Meal_Timings T ON M.meal_type = T.meal_type
            WHERE TIME(T.start_time) BETWEEN %s AND %s
        """, (now.time(), two_hours_from_now.time()))
        meals = cursor.fetchall()

        for meal in meals:
            meal_id = meal['meal_id']

            # Auto-mark users with tickets but not cancelled as "present"
            cursor.execute("""
                INSERT INTO Attendance (user_id, meal_id, status, scan_time)
                SELECT user_id, %s, 'present', CURRENT_TIMESTAMP
                FROM Tickets
                WHERE meal_id = %s AND status != 'Cancelled'
                ON DUPLICATE KEY UPDATE status = 'present', scan_time = CURRENT_TIMESTAMP
            """, (meal_id, meal_id))
            conn.commit()

        print("Auto-mark present completed for meals starting soon.")
    except Exception as e:
        print("Error in auto-mark present:", e)
    finally:
        if conn:
            conn.close()

# --------- Frontend Serving ---------
@app.route('/')
def index():
    return "MessMate API is running."
@app.route('/<path:path>')
def serve(path):
    if path != "" and os.path.exists(os.path.join(FRONTEND_DIST_DIR, path)):
        return send_from_directory(FRONTEND_DIST_DIR, path)
    else:
        return send_from_directory(FRONTEND_DIST_DIR, 'index.html')

# --------- API Routes ---------
@app.route('/api/meals', methods=['GET'])
def get_meals_by_day():
    day = request.args.get('day')
    if not day:
        return jsonify({"error": "Day parameter is required"}), 400

    conn = get_db_connection()
    cursor = conn.cursor()
    query = """
        SELECT meal_type, menu 
        FROM Meals 
        WHERE day_of_week = %s 
        ORDER BY FIELD(meal_type, 'Breakfast', 'Lunch', 'Dinner')
    """
    cursor.execute(query, (day,))
    meals = cursor.fetchall()
    conn.close()

    response = {meal_type: menu for meal_type, menu in meals}
    return jsonify(response)

# ---------- Meal cancellation ----------
MEAL_TYPES = ('Breakfast', 'Lunch', 'Dinner')
MAX_RANGE_DAYS = 62


def _parse_date(value, default=None):
    """'YYYY-MM-DD' -> date. Empty -> default. Raises ValueError if malformed."""
    if not value:
        return default
    return datetime.strptime(str(value), '%Y-%m-%d').date()


def _cutoff_minutes():
    return int(Config.CANCEL_CUTOFF_HOURS * 60)


def _call_cancel(cursor, user_id, meal_type, meal_date):
    """Run CancelMealProcedure; returns {'result': ..., 'message': ...}."""
    cursor.callproc('CancelMealProcedure',
                    [user_id, meal_type, meal_date.isoformat(), _cutoff_minutes()])
    row = None
    for result in cursor.stored_results():
        fetched = result.fetchone()
        if fetched is not None:
            row = fetched if isinstance(fetched, dict) else dict(zip(result.column_names, fetched))
    return row or {'result': 'error', 'message': 'Unexpected response from database.'}


@app.route('/api/cancel_meal', methods=['POST'])
def cancel_meal():
    """Cancel one meal. Body: {user_id, meal_type, meal_date?: 'YYYY-MM-DD' (default today)}."""
    data = request.get_json() or {}
    user_id = data.get('user_id')
    meal_type = data.get('meal_type')
    if not user_id or meal_type not in MEAL_TYPES:
        return jsonify({'error': 'user_id and a valid meal_type are required.'}), 400
    try:
        meal_date = _parse_date(data.get('meal_date'), default=date.today())
    except ValueError:
        return jsonify({'error': 'meal_date must be YYYY-MM-DD.'}), 400

    conn = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        row = _call_cancel(cursor, user_id, meal_type, meal_date)
        conn.commit()
        if row['result'] == 'error':
            return jsonify({'error': row['message']}), 400
        return jsonify({'message': row['message'], 'result': row['result']}), 200
    except Exception as e:
        if conn:
            conn.rollback()
        print("Error cancelling meal:", e)
        return jsonify({'error': str(e)}), 500
    finally:
        if conn:
            conn.close()


@app.route('/api/cancel_meals', methods=['POST'])
def cancel_meals_range():
    """Cancel several meals over a date range.
    Body: {user_id, from_date, to_date?, meal_types: ['Breakfast', ...]}"""
    data = request.get_json() or {}
    user_id = data.get('user_id')
    meal_types = [m for m in (data.get('meal_types') or []) if m in MEAL_TYPES]
    if not user_id or not meal_types:
        return jsonify({'error': 'user_id and at least one meal type are required.'}), 400
    try:
        from_date = _parse_date(data.get('from_date'))
        to_date = _parse_date(data.get('to_date'), default=from_date)
    except ValueError:
        return jsonify({'error': 'Dates must be YYYY-MM-DD.'}), 400
    if not from_date:
        return jsonify({'error': 'from_date is required.'}), 400
    if to_date < from_date:
        from_date, to_date = to_date, from_date
    if (to_date - from_date).days + 1 > MAX_RANGE_DAYS:
        return jsonify({'error': f'Please choose at most {MAX_RANGE_DAYS} days.'}), 400

    conn = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        results = []
        day = from_date
        while day <= to_date:
            for meal_type in sorted(meal_types, key=MEAL_TYPES.index):
                row = _call_cancel(cursor, user_id, meal_type, day)
                results.append({'meal_date': day.isoformat(), 'meal_type': meal_type, **row})
            day += timedelta(days=1)
        conn.commit()

        counts = {k: sum(r['result'] == k for r in results) for k in ('cancelled', 'already', 'error')}
        parts = [f"{counts['cancelled']} meal(s) cancelled"]
        if counts['already']:
            parts.append(f"{counts['already']} already cancelled")
        if counts['error']:
            parts.append(f"{counts['error']} could not be cancelled")
        return jsonify({'message': ', '.join(parts) + '.', 'counts': counts, 'results': results}), 200
    except Exception as e:
        if conn:
            conn.rollback()
        print("Error cancelling meals:", e)
        return jsonify({'error': str(e)}), 500
    finally:
        if conn:
            conn.close()


@app.route('/api/restore_meal', methods=['POST'])
def restore_meal():
    """Undo a cancellation. Body: {user_id, meal_type, meal_date?}."""
    data = request.get_json() or {}
    user_id = data.get('user_id')
    meal_type = data.get('meal_type')
    if not user_id or meal_type not in MEAL_TYPES:
        return jsonify({'error': 'user_id and a valid meal_type are required.'}), 400
    try:
        meal_date = _parse_date(data.get('meal_date'), default=date.today())
    except ValueError:
        return jsonify({'error': 'meal_date must be YYYY-MM-DD.'}), 400
    if meal_date < date.today():
        return jsonify({'error': 'That date has passed.'}), 400

    conn = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cutoff = _cutoff_minutes()
        if cutoff > 0:
            cursor.execute("SELECT start_time FROM Meal_Timings WHERE meal_type = %s", (meal_type,))
            timing = cursor.fetchone()
            if timing:
                start = datetime.combine(meal_date, datetime.min.time()) + timing['start_time']
                if start - datetime.now() < timedelta(minutes=cutoff):
                    return jsonify({'error': 'Too close to the meal time to change it now.'}), 400

        cursor.execute("""
            UPDATE Tickets T
            JOIN Meals M ON M.meal_id = T.meal_id
            SET T.status = 'Reserved', T.purchase_date = CURRENT_TIMESTAMP
            WHERE T.user_id = %s AND M.meal_type = %s AND T.meal_date = %s
              AND T.status = 'Cancelled'
        """, (user_id, meal_type, meal_date))
        updated = cursor.rowcount
        conn.commit()
        label = f"{meal_type} on {meal_date:%a} {meal_date.day} {meal_date:%b}"
        if updated == 0:
            return jsonify({'error': f'{label} was not cancelled.'}), 404
        return jsonify({'message': f'{label} restored.'}), 200
    except Exception as e:
        if conn:
            conn.rollback()
        print("Error restoring meal:", e)
        return jsonify({'error': str(e)}), 500
    finally:
        if conn:
            conn.close()


@app.route('/api/my_cancellations', methods=['GET'])
def my_cancellations():
    """Upcoming cancelled meals for a user (today onwards)."""
    user_id = request.args.get('user_id')
    if not user_id:
        return jsonify({'error': 'user_id is required.'}), 400
    conn = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("""
            SELECT T.meal_date, M.meal_type
            FROM Tickets T
            JOIN Meals M ON M.meal_id = T.meal_id
            WHERE T.user_id = %s AND T.status = 'Cancelled' AND T.meal_date >= CURDATE()
            ORDER BY T.meal_date, FIELD(M.meal_type, 'Breakfast', 'Lunch', 'Dinner')
        """, (user_id,))
        rows = [{'meal_date': r['meal_date'].isoformat(), 'meal_type': r['meal_type']}
                for r in cursor.fetchall()]
        return jsonify({'cancellations': rows,
                        'cutoff_hours': Config.CANCEL_CUTOFF_HOURS}), 200
    except Exception as e:
        print("Error fetching cancellations:", e)
        return jsonify({'error': str(e)}), 500
    finally:
        if conn:
            conn.close()


@app.route('/api/meal_timings', methods=['GET'])
def get_meal_timings():
    conn = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        # Fetch all meal timings
        cursor.execute("SELECT * FROM Meal_Timings")
        timings = cursor.fetchall()

        # Convert timing fields to string format
        for timing in timings:
            timing["start_time"] = str(timing["start_time"])  # Convert to string
            timing["end_time"] = str(timing["end_time"])      # Convert to string

        return jsonify(timings)  # Return the modified result
    except Exception as e:
        print("Error fetching meal timings:", e)
        return jsonify({"error": str(e)}), 500
    finally:
        if conn:
            conn.close()



@app.route('/api/current_meal', methods=['GET'])
def get_current_meal():
    """Meal being served right now (today's day of week + current time), or null."""
    conn = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("""
            SELECT M.meal_id, M.meal_type, M.day_of_week, M.menu,
                   T.start_time, T.end_time
            FROM Meals M
            JOIN Meal_Timings T ON M.meal_type = T.meal_type
            WHERE M.day_of_week = DAYNAME(CURDATE())
              AND CURTIME() BETWEEN T.start_time AND T.end_time
            LIMIT 1
        """)
        meal = cursor.fetchone()
        if meal:
            meal["start_time"] = str(meal["start_time"])
            meal["end_time"] = str(meal["end_time"])
        return jsonify(meal)
    except Exception as e:
        print("Error fetching current meal:", e)
        return jsonify({"error": str(e)}), 500
    finally:
        if conn:
            conn.close()


@app.route('/api/mark_attendance', methods=['POST'])
def mark_attendance():
    data = request.get_json()
    user_id = data['user_id']
    meal_id = data['meal_id']
    status = data['status']

    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        if status == 'cancelled':
            penalty_points = 0
            penalty_type = 'Cancelled'
        elif status == 'attended':
            penalty_points = 50
            penalty_type = 'Attended'
        else:
            penalty_points = 20
            penalty_type = 'Missed'

        if status == 'attended':
            # A meal the student cancelled for today can't be attended.
            cursor.execute("""
                SELECT 1 FROM Tickets
                WHERE user_id = %s AND meal_id = %s AND meal_date = CURDATE()
                  AND status = 'Cancelled'
                LIMIT 1
            """, (user_id, meal_id))
            if cursor.fetchone():
                return jsonify({'error': 'You cancelled this meal. Undo the cancellation first.'}), 409

            # Don't charge twice for the same meal on the same day.
            cursor.execute("""
                SELECT 1 FROM Attendance
                WHERE user_id = %s AND meal_id = %s AND status = 'present'
                  AND DATE(scan_time) = CURDATE()
                LIMIT 1
            """, (user_id, meal_id))
            if cursor.fetchone():
                return jsonify({'error': 'Attendance already marked for this meal today.'}), 409

            cursor.execute("""
                INSERT INTO Attendance (user_id, meal_id, scan_time, status)
                VALUES (%s, %s, NOW(), 'present')
            """, (user_id, meal_id))

        cursor.execute("""
            INSERT INTO Penalties (user_id, meal_id, penalty_type, points)
            VALUES (%s, %s, %s, %s)
        """, (user_id, meal_id, penalty_type, penalty_points))

        cursor.execute("""
            UPDATE Tickets
            SET penalty_points = %s
            WHERE user_id = %s AND meal_id = %s
        """, (penalty_points, user_id, meal_id))

        conn.commit()
    except mysql.connector.Error as err:
        conn.rollback()
        return jsonify({'error': str(err)}), 500
    finally:
        cursor.close()
        conn.close()

    return jsonify({'message': 'Attendance marked and penalty applied successfully'}), 200

@app.route('/api/get_user_penalties', methods=['GET'])
def get_user_penalties():
    user_id = request.args.get('user_id')

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT SUM(points) FROM Penalties WHERE user_id = %s", (user_id,))
    total_penalty = cursor.fetchone()[0] or 0

    cursor.close()
    conn.close()

    return jsonify({'user_id': user_id, 'total_penalty_points': total_penalty}), 200

@app.route('/api/get_user_status', methods=['GET'])
def get_user_status():
    user_id = request.args.get('user_id')

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT SUM(points) FROM Penalties WHERE user_id = %s", (user_id,))
    total_penalty = cursor.fetchone()[0] or 0

    cursor.execute("SELECT max_semester_points FROM Users WHERE user_id = %s", (user_id,))
    max_semester_points = cursor.fetchone()[0]

    total_earned_points = max_semester_points - total_penalty

    cursor.close()
    conn.close()

    return jsonify({
        'user_id': user_id,
        'total_penalty_points': total_penalty,
        'total_earned_points': total_earned_points,
        'max_semester_points': max_semester_points
    }), 200
# Comment out these lines
# from backend.routes.attendance_routes import attendance_routes
# from backend.routes.auth_routes import auth_routes
# from backend.routes.meal_routes import meal_routes
# from backend.routes.ticket_routes import ticket_routes

# app.register_blueprint(attendance_routes, url_prefix='/api/attendance')
# app.register_blueprint(auth_routes, url_prefix='/api/auth')
# app.register_blueprint(meal_routes, url_prefix='/api/meals')
# app.register_blueprint(ticket_routes, url_prefix='/api/tickets')
   


# Add these routes directly in app.py
@app.route('/api/auth/login', methods=['POST'])
def login():
    data = request.get_json()

    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        # Fetch user details based on email
        cursor.execute(
            "SELECT user_id, full_name, roll_no, email, phone_number, role, hostel, password_hash "
            "FROM Users WHERE email=%s", (data.get('email'),)
        )
        row = cursor.fetchone()

        if row:
            print("User found:", row)  # Debugging log
        else:
            print("User not found for email:", data.get('email'))
            return jsonify({"success": False, "message": "Invalid credentials"}), 401

        # Compare passwords (plain-text for testing purposes only)
        if data.get('password') == row[7]:  # row[7] = password_hash column
            user = {
                "user_id": row[0],
                "full_name": row[1],
                "roll_no": row[2],
                "email": row[3],
                "phone_number": row[4],
                "role": row[5],
                "hostel": row[6]
            }
            return jsonify({"success": True, "user": user}), 200
        else:
            print("Password mismatch for email:", data.get('email'))
            return jsonify({"success": False, "message": "Invalid credentials"}), 401
    except Exception as e:
        print("Error during login:", e)  # Log any exceptions
        return jsonify({"success": False, "message": "Internal Server Error"}), 500
    finally:
        cursor.close()
        conn.close()


# Must match the hostel ENUM in database/schema.sql (Users.hostel).
HOSTELS = ['A', 'B', 'C', 'D', 'E', 'G', 'H', 'I', 'J', 'K', 'L', 'M', 'N', 'O',
           'PG', 'Q', 'FRF', 'FRG']


@app.route('/api/auth/SignupStudent', methods=['POST'])
def signup():
    data = request.get_json()
    print("Received Data:", data)  

    required = ['full_name', 'email', 'phone_number', 'password', 'role', 'hostel']
    missing = [field for field in required if not str(data.get(field) or '').strip()]
    if missing:
        print("Missing Fields:", missing)
        return jsonify({'success': False, 'message': 'Please fill in: ' + ', '.join(missing)}), 400

    if data['role'] not in ('Student', 'Staff'):
        return jsonify({'success': False, 'message': 'Role must be Student or Staff.'}), 400

    hostel = str(data['hostel']).strip().upper()
    if hostel not in HOSTELS:
        return jsonify({'success': False, 'message': 'Please choose a valid hostel.'}), 400
    data['hostel'] = hostel

    roll_no = data.get('roll_no')
    if data['role'] == 'Student':
        try:
            roll_no = int(roll_no)
        except (TypeError, ValueError):
            return jsonify({'success': False, 'message': 'Roll number must be a number.'}), 400
    else:
        roll_no = None
    data['roll_no'] = roll_no

    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("""
            INSERT INTO Users
              (full_name, roll_no, email, phone_number, password_hash, role, hostel)
            VALUES (%s,%s,%s,%s,%s,%s,%s)
        """, (
            data['full_name'],
            data['roll_no'],
            data['email'],
            data['phone_number'],
            data['password'],  
            data['role'],
            data['hostel']
        ))
        conn.commit()
        return jsonify({'success': True, 'message': 'User registered'}), 201

    except mysql.connector.IntegrityError as e:
        conn.rollback()
        print("Error during registration:", e)
        msg = str(e)
        if "email" in msg:
            friendly = "An account with this email already exists."
        elif "phone_number" in msg:
            friendly = "This contact number is already registered."
        elif "roll_no" in msg:
            friendly = "This roll number is already registered."
        else:
            friendly = "This account already exists."
        return jsonify({'success': False, 'message': friendly}), 409

    except Exception as e:
        conn.rollback()
        print("Error during registration:", e)
        return jsonify({'success': False, 'message': 'Could not create account. Please check your details.'}), 400

    finally:
        cursor.close()
        conn.close()

#will give you data on specific things could have been on admin/dashboard but im keeping it here 
@app.route('/api/AdminPage', methods=['GET'])
def admin_dashboard():
    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        # Example queries for admin dashboard data
        cursor.execute("SELECT COUNT(*) FROM Users WHERE role='Student'")
        total_students = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM Users WHERE role='Staff'")
        total_staff = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM Meals")
        total_meals = cursor.fetchone()[0]

        data = {
            "total_students": total_students,
            "total_staff": total_staff,
            "total_meals": total_meals,
        }
        return jsonify(data), 200
    except mysql.connector.Error as err:
        return jsonify({"error": str(err)}), 500
    finally:
        cursor.close()
        conn.close()

@app.route('/api/today-attendance', methods=['GET'])
def today_attendance():
    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        # Use scan_time from Attendance for filtering by today's date
        cursor.execute("""
            SELECT 
                M.meal_type,
                COUNT(
                    CASE 
                        WHEN A.scan_time IS NOT NULL 
                             AND TIME(A.scan_time) BETWEEN MT.start_time AND MT.end_time 
                        THEN 1 
                        ELSE NULL 
                    END
                ) AS attendance
            FROM Meals M
            JOIN Meal_Timings MT ON M.meal_type = MT.meal_type
            LEFT JOIN Attendance A 
                ON M.meal_id = A.meal_id 
                AND DATE(A.scan_time) = CURDATE()  -- Use scan_time for today's attendance
            GROUP BY M.meal_type;
        """)
        attendance = cursor.fetchall()
        
        # Format the result
        result = [
            {"meal_type": row[0], "attendance": row[1]}
            for row in attendance
        ]
        return jsonify(result), 200

    except Exception as e:
        print("Error fetching today's attendance:", e)
        return jsonify({"error": str(e)}), 500

    finally:
        cursor.close()
        conn.close()

@app.route('/api/attendance/<roll_no>', methods=['GET'])
def attendance_by_roll_no(roll_no):
    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        # Query to fetch meal_type, date from scan_time, and attendance status for the given roll number
        cursor.execute("""
            SELECT 
                M.meal_type,
                DATE(A.scan_time) AS attendance_date,  -- Extract date from scan_time
                A.status
            FROM Attendance A
            JOIN Meals M ON A.meal_id = M.meal_id
            JOIN Users U ON A.user_id = U.user_id
            WHERE U.roll_no = %s
        """, (roll_no,))
        attendance = cursor.fetchall()

        # Format the response
        result = {
            "roll_no": roll_no,
            "details": [
                {
                    "meal_type": row[0],
                    "meal_date": row[1],  # Extracted from scan_time
                    "status": row[2]
                } for row in attendance
            ]
        }
        return jsonify(result), 200

    except Exception as e:
        print("Error fetching attendance by roll number:", e)
        return jsonify({"error": str(e)}), 500

    finally:
        cursor.close()
        conn.close()

@app.route('/api/user_wallet', methods=['POST'])
def user_wallet():
    data = request.get_json()
    user_id = data.get('user_id')
    print("Received user_id:", user_id)  # Debugging: Check if user_id is received

    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        # Calculate balance using max_semester_points
        cursor.execute("""
            SELECT max_semester_points - IFNULL(SUM(points), 0) AS balance
            FROM Users U
            LEFT JOIN Penalties P ON U.user_id = P.user_id
            WHERE U.user_id = %s
            GROUP BY U.max_semester_points;
        """, (user_id,))
        result = cursor.fetchone()
        print("Balance query result:", result)  # Debugging

        balance = result[0] if result else 0  # Handle no result

        # Query to fetch penalty points
        cursor.execute("""
            SELECT IFNULL(SUM(points), 0) AS total_penalty_points
            FROM Penalties
            WHERE user_id = %s;
        """, (user_id,))
        penalty_points = cursor.fetchone()[0]
        print("Penalty points query result:", penalty_points)  # Debugging

        return jsonify({
            'balance': balance,
            'penalty_points': penalty_points
        }), 200

    except Exception as e:
        print("Error in user_wallet API:", str(e))  # Log the error
        return jsonify({'error': str(e)}), 500

    finally:
        cursor.close()
        conn.close()


# --------- App Run ---------
if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5001, debug=True)

