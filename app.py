from flask import Flask, render_template, request, redirect, session
import sqlite3
import pygame
from apscheduler.schedulers.background import BackgroundScheduler
from datetime import datetime
import qrcode
import os

app = Flask(__name__)
app.secret_key = "secret123"

# ================= AUDIO =================
pygame.mixer.init()

def play_bell():
    pygame.mixer.music.load("static/bell.mp3")
    pygame.mixer.music.play()

# ================= QR =================
def generate_qr(student_id):
    img = qrcode.make(str(student_id))
    path = f"static/qr_{student_id}.png"
    img.save(path)
    return path

# ================= DATABASE =================
def init_db():
    conn = sqlite3.connect("school.db")
    c = conn.cursor()

    c.execute('''CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT,
        password TEXT
    )''')

    c.execute('''CREATE TABLE IF NOT EXISTS students (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        section TEXT,
        qr TEXT
    )''')

    c.execute('''CREATE TABLE IF NOT EXISTS attendance (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id INTEGER,
        date TEXT,
        time_in TEXT,
        time_out TEXT
    )''')

    c.execute('''CREATE TABLE IF NOT EXISTS bell_schedule (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        time TEXT
    )''')

    # default admin
    c.execute("SELECT * FROM users WHERE username='admin'")
    if not c.fetchone():
        c.execute("INSERT INTO users (username, password) VALUES ('admin', 'admin')")

    conn.commit()
    conn.close()

init_db()

# ================= BELL CHECK =================
def check_bell():
    now = datetime.now().strftime("%H:%M")

    conn = sqlite3.connect("school.db")
    c = conn.cursor()

    c.execute("SELECT time FROM bell_schedule")
    times = c.fetchall()

    for t in times:
        if t[0] == now:
            print("🔔 Bell Ringing!")
            play_bell()

    conn.close()

scheduler = BackgroundScheduler()
scheduler.add_job(check_bell, 'interval', seconds=30)
scheduler.start()

# ================= LOGIN =================
@app.route("/", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        user = request.form["username"]
        pw = request.form["password"]

        conn = sqlite3.connect("school.db")
        c = conn.cursor()

        c.execute("SELECT * FROM users WHERE username=? AND password=?", (user, pw))
        result = c.fetchone()

        conn.close()

        if result:
            session["user"] = user
            return redirect("/dashboard")
        else:
            return "Invalid login"

    return render_template("login.html")

# ================= STUDENTS =================
@app.route("/students", methods=["GET", "POST"])
def students():
    if "user" not in session:
        return redirect("/")

    conn = sqlite3.connect("school.db")
    c = conn.cursor()

    if request.method == "POST":
        name = request.form["name"]
        section = request.form["section"]

        c.execute("INSERT INTO students (name, section) VALUES (?, ?)", (name, section))
        conn.commit()

        student_id = c.lastrowid

        qr_path = generate_qr(student_id)

        c.execute("UPDATE students SET qr=? WHERE id=?", (qr_path, student_id))
        conn.commit()

    c.execute("SELECT * FROM students")
    data = c.fetchall()

    conn.close()

    return render_template("students.html", students=data)

# ================= BELL =================
@app.route("/bell", methods=["GET", "POST"])
def bell():
    if "user" not in session:
        return redirect("/")

    conn = sqlite3.connect("school.db")
    c = conn.cursor()

    if request.method == "POST":
        time = request.form["time"]
        c.execute("INSERT INTO bell_schedule (time) VALUES (?)", (time,))
        conn.commit()

    c.execute("SELECT * FROM bell_schedule")
    data = c.fetchall()

    conn.close()

    return render_template("bell.html", schedules=data)

# ================= SCANNER =================
@app.route("/scanner")
def scanner():
    return render_template("scanner.html")

# ================= QR ATTENDANCE =================
@app.route("/qr_attendance")
def qr_attendance():
    student_id = request.args.get("student_id")

    if not student_id:
        return "Invalid QR"

    now = datetime.now()
    date = now.strftime("%Y-%m-%d")
    time = now.strftime("%H:%M:%S")

    conn = sqlite3.connect("school.db")
    c = conn.cursor()

    c.execute("SELECT id FROM students WHERE id=?", (student_id,))
    student = c.fetchone()

    if student:
        c.execute(
            "INSERT INTO attendance (student_id, date, time_in) VALUES (?, ?, ?)",
            (student_id, date, time)
        )
        conn.commit()

    conn.close()

    return "OK"

# ================= ATTENDANCE =================
@app.route("/attendance", methods=["GET", "POST"])
def attendance():
    if "user" not in session:
        return redirect("/")

    conn = sqlite3.connect("school.db")
    c = conn.cursor()

    c.execute("SELECT * FROM students")
    students = c.fetchall()

    if request.method == "POST":
        student_id = request.form["student_id"]
        action = request.form["action"]

        now = datetime.now()
        date = now.strftime("%Y-%m-%d")
        time = now.strftime("%H:%M:%S")

        c.execute("SELECT * FROM attendance WHERE student_id=? AND date=?", (student_id, date))
        record = c.fetchone()

        if action == "in":
            if not record:
                c.execute("INSERT INTO attendance (student_id, date, time_in) VALUES (?, ?, ?)",
                          (student_id, date, time))

        elif action == "out":
            if record:
                c.execute("UPDATE attendance SET time_out=? WHERE id=?",
                          (time, record[0]))

        conn.commit()

    c.execute("""
        SELECT attendance.id, students.name, attendance.date, attendance.time_in, attendance.time_out
        FROM attendance
        JOIN students ON attendance.student_id = students.id
        ORDER BY attendance.id DESC
    """)
    logs = c.fetchall()

    conn.close()

    return render_template("attendance.html", students=students, logs=logs)


# ================= DASHBOARD =================
@app.route("/dashboard")
def dashboard():
    if "user" not in session:
        return redirect("/")

    conn = sqlite3.connect("school.db")
    c = conn.cursor()

    c.execute("SELECT COUNT(*) FROM students")
    total_students = c.fetchone()[0]

    today = datetime.now().strftime("%Y-%m-%d")

    c.execute("SELECT COUNT(DISTINCT student_id) FROM attendance WHERE date=?", (today,))
    present = c.fetchone()[0]

    absent = total_students - present

    conn.close()

    return render_template(
        "dashboard.html",
        user=session["user"],
        total_students=total_students,
        present=present,
        absent=absent
    )
# ================= LOGOUT =================
@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")

# ================= RUN =================
if __name__ == "__main__":
    import os
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)