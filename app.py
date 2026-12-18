
from flask import Flask, render_template, request, redirect, url_for, session, Response
from functools import wraps
import sqlite3
import csv
import os
from io import StringIO

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY")

ADMIN_USERNAME = os.environ.get("ADMIN_USERNAME")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD")


def login_required(function):
    @wraps(function)
    def wrapper(*args, **kwargs):
        if "admin" not in session:
            return redirect(url_for("login"))
        return function(*args, **kwargs)
    return wrapper


def get_db():
    conn = sqlite3.connect("students.db")
    conn.row_factory = sqlite3.Row
    return conn


def create_table():
    conn = get_db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            roll TEXT UNIQUE NOT NULL,
            department TEXT,
            email TEXT,
            phone TEXT
        )
    """)
    conn.commit()
    conn.close()


def get_dashboard_data():
    conn = get_db()

    students = conn.execute(
        "SELECT * FROM students ORDER BY id DESC"
    ).fetchall()

    total = conn.execute(
        "SELECT COUNT(*) FROM students"
    ).fetchone()[0]

    departments = conn.execute("""
        SELECT department, COUNT(*) AS count
        FROM students
        GROUP BY department
    """).fetchall()

    department_count = len(departments)
    conn.close()

    return students, total, departments, department_count


# LOGIN
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        if username == ADMIN_USERNAME and password == ADMIN_PASSWORD:
            session["admin"] = username
            return redirect(url_for("home"))

        return render_template(
            "login.html",
            error="Invalid username or password!"
        )

    return render_template("login.html")


# LOGOUT
@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


# HOME DASHBOARD
@app.route("/")
@login_required
def home():
    students, total, departments, department_count = get_dashboard_data()

    department = request.args.get("department", "")

    if department:
        students = [
            s for s in students
            if s["department"] == department
        ]

    return render_template(
        "index.html",
        students=students,
        total=total,
        departments=departments,
        department_count=department_count
    )


# ADD STUDENT
@app.route("/add", methods=["POST"])
@login_required
def add():
    name = request.form["name"].strip()
    roll = request.form["roll"].strip()
    department = request.form["department"]
    email = request.form["email"]
    phone = request.form["phone"]

    if not name or not roll:
        return "Name and Roll Number are required", 400

    conn = get_db()

    try:
        conn.execute("""
            INSERT INTO students
            (name, roll, department, email, phone)
            VALUES (?, ?, ?, ?, ?)
        """, (name, roll, department, email, phone))

        conn.commit()

    except sqlite3.IntegrityError:
        conn.close()
        return "Roll Number already exists!", 400

    conn.close()
    return redirect(url_for("home"))


# DELETE STUDENT
@app.route("/delete/<int:id>")
@login_required
def delete(id):
    conn = get_db()

    conn.execute(
        "DELETE FROM students WHERE id=?", (id,)
    )

    conn.commit()
    conn.close()

    return redirect(url_for("home"))


# EDIT STUDENT
@app.route("/edit/<int:id>", methods=["GET", "POST"])
@login_required
def edit(id):
    conn = get_db()

    student = conn.execute(
        "SELECT * FROM students WHERE id=?", (id,)
    ).fetchone()

    if student is None:
        conn.close()
        return "Student not found", 404

    if request.method == "POST":
        name = request.form["name"].strip()
        roll = request.form["roll"].strip()
        department = request.form["department"]
        email = request.form["email"]
        phone = request.form["phone"]

        try:
            conn.execute("""
                UPDATE students
                SET name=?, roll=?, department=?, email=?, phone=?
                WHERE id=?
            """, (name, roll, department, email, phone, id))

            conn.commit()

        except sqlite3.IntegrityError:
            conn.close()
            return "Roll Number already exists!", 400

        conn.close()
        return redirect(url_for("home"))

    conn.close()

    students, total, departments, department_count = get_dashboard_data()

    return render_template(
        "index.html",
        students=students,
        total=total,
        departments=departments,
        department_count=department_count,
        edit_student=student
    )


# SEARCH STUDENT
@app.route("/search")
@login_required
def search():
    keyword = request.args.get(
        "keyword",
        request.args.get("q", "")
    )

    conn = get_db()

    students = conn.execute("""
        SELECT * FROM students
        WHERE name LIKE ? OR roll LIKE ?
        ORDER BY id DESC
    """, (f"%{keyword}%", f"%{keyword}%")).fetchall()

    total = conn.execute(
        "SELECT COUNT(*) FROM students"
    ).fetchone()[0]

    departments = conn.execute("""
        SELECT department, COUNT(*) AS count
        FROM students
        GROUP BY department
    """).fetchall()

    department_count = len(departments)
    conn.close()

    return render_template(
        "index.html",
        students=students,
        total=total,
        departments=departments,
        department_count=department_count
    )


# EXPORT STUDENTS
@app.route("/export")
@login_required
def export_students():
    conn = get_db()

    students = conn.execute(
        "SELECT * FROM students"
    ).fetchall()

    conn.close()

    output = StringIO()
    writer = csv.writer(output)

    writer.writerow([
        "ID", "Name", "Roll",
        "Department", "Email", "Phone"
    ])

    for student in students:
        writer.writerow([
            student["id"],
            student["name"],
            student["roll"],
            student["department"],
            student["email"],
            student["phone"]
        ])

    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={
            "Content-Disposition":
            "attachment; filename=students.csv"
        }
    )


if __name__ == "__main__":
    create_table()
    app.run(debug=True)
