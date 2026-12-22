from flask import Flask, render_template, request, redirect, url_for, flash, Response
import sqlite3, csv, io
from pathlib import Path
from datetime import date

app = Flask(__name__)
app.secret_key = "studysphere-local-demo-key"
DB = Path(__file__).with_name("studysphere.db")

def connect():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    return con

def init_db():
    with connect() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS subjects(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            color TEXT DEFAULT '#4f8cff'
        );
        CREATE TABLE IF NOT EXISTS tasks(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            subject_id INTEGER,
            due_date TEXT,
            priority TEXT DEFAULT 'Medium',
            status TEXT DEFAULT 'Pending',
            notes TEXT,
            FOREIGN KEY(subject_id) REFERENCES subjects(id)
        );
        """)
        count = con.execute("SELECT COUNT(*) FROM subjects").fetchone()[0]
        if count == 0:
            con.executemany("INSERT INTO subjects(name,color) VALUES(?,?)", [
                ("Python", "#4f8cff"), ("Database Management", "#20a779"),
                ("Web Technology", "#e69a36"), ("Mathematics", "#9b72cf")
            ])
            con.executemany("""INSERT INTO tasks(title,subject_id,due_date,priority,status,notes)
                VALUES(?,?,?,?,?,?)""", [
                ("Revise Python functions",1,date.today().isoformat(),"High","Pending","Practice small programs"),
                ("Prepare SQL queries",2,date.today().isoformat(),"Medium","In Progress","Joins and aggregate functions"),
                ("Complete HTML assignment",3,date.today().isoformat(),"Low","Completed","Forms and tables")
            ])

@app.route("/")
def dashboard():
    with connect() as con:
        stats = {
            "total": con.execute("SELECT COUNT(*) FROM tasks").fetchone()[0],
            "completed": con.execute("SELECT COUNT(*) FROM tasks WHERE status='Completed'").fetchone()[0],
            "pending": con.execute("SELECT COUNT(*) FROM tasks WHERE status!='Completed'").fetchone()[0],
            "subjects": con.execute("SELECT COUNT(*) FROM subjects").fetchone()[0]
        }
        tasks = con.execute("""SELECT tasks.*, subjects.name AS subject
            FROM tasks LEFT JOIN subjects ON tasks.subject_id=subjects.id
            ORDER BY CASE status WHEN 'Pending' THEN 0 WHEN 'In Progress' THEN 1 ELSE 2 END,
            due_date LIMIT 8""").fetchall()
    stats["percent"] = round(stats["completed"] * 100 / stats["total"]) if stats["total"] else 0
    return render_template("dashboard.html", stats=stats, tasks=tasks, today=date.today().isoformat())

@app.route("/tasks", methods=["GET","POST"])
def task_list():
    if request.method == "POST":
        title = request.form.get("title","").strip()
        if not title:
            flash("Please enter a task title.")
        else:
            with connect() as con:
                con.execute("""INSERT INTO tasks(title,subject_id,due_date,priority,status,notes)
                    VALUES(?,?,?,?,?,?)""", (title, request.form.get("subject_id") or None,
                    request.form.get("due_date") or None, request.form.get("priority","Medium"),
                    request.form.get("status","Pending"), request.form.get("notes","").strip()))
            flash("Task added successfully.")
        return redirect(url_for("task_list"))
    with connect() as con:
        tasks = con.execute("""SELECT tasks.*, subjects.name AS subject FROM tasks
            LEFT JOIN subjects ON tasks.subject_id=subjects.id ORDER BY due_date""").fetchall()
        subjects = con.execute("SELECT * FROM subjects ORDER BY name").fetchall()
    return render_template("tasks.html", tasks=tasks, subjects=subjects)

@app.post("/task/<int:task_id>/status")
def update_status(task_id):
    status = request.form.get("status")
    if status in ("Pending","In Progress","Completed"):
        with connect() as con:
            con.execute("UPDATE tasks SET status=? WHERE id=?", (status,task_id))
        flash("Task status updated.")
    return redirect(request.referrer or url_for("task_list"))

@app.post("/task/<int:task_id>/delete")
def delete_task(task_id):
    with connect() as con:
        con.execute("DELETE FROM tasks WHERE id=?", (task_id,))
    flash("Task deleted.")
    return redirect(url_for("task_list"))

@app.route("/subjects", methods=["GET","POST"])
def subjects():
    if request.method == "POST":
        name = request.form.get("name","").strip()
        if name:
            try:
                with connect() as con:
                    con.execute("INSERT INTO subjects(name,color) VALUES(?,?)",
                                (name,request.form.get("color","#4f8cff")))
                flash("Subject added.")
            except sqlite3.IntegrityError:
                flash("That subject already exists.")
        return redirect(url_for("subjects"))
    with connect() as con:
        rows = con.execute("""SELECT subjects.*, COUNT(tasks.id) AS task_count
            FROM subjects LEFT JOIN tasks ON tasks.subject_id=subjects.id
            GROUP BY subjects.id ORDER BY subjects.name""").fetchall()
    return render_template("subjects.html", subjects=rows)

@app.get("/export")
def export_csv():
    with connect() as con:
        rows = con.execute("""SELECT tasks.title, subjects.name AS subject, tasks.due_date,
            tasks.priority, tasks.status, tasks.notes FROM tasks
            LEFT JOIN subjects ON tasks.subject_id=subjects.id ORDER BY tasks.due_date""").fetchall()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Task","Subject","Due Date","Priority","Status","Notes"])
    for row in rows:
        writer.writerow(list(row))
    return Response(output.getvalue(), mimetype="text/csv",
        headers={"Content-Disposition":"attachment; filename=studysphere_tasks.csv"})

if __name__ == "__main__":
    init_db()
    app.run(host="127.0.0.1", port=5000, debug=True)
