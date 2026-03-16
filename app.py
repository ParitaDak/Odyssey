import os
import sqlite3
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, flash, session
from datetime import datetime
from contextlib import contextmanager
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "notes-secret-key-change-in-production")

DB_PATH = os.path.join(os.path.dirname(__file__), "notes.db")


@contextmanager
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db():
    with get_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS notes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                content TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT,
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """)
        # Add user_id to existing notes table if migrating
        try:
            conn.execute("ALTER TABLE notes ADD COLUMN user_id INTEGER")
        except sqlite3.OperationalError:
            pass


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            flash("You must enter the Map first. Reveal yourself!", "error")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated


def get_user_by_username(username):
    with get_db() as conn:
        row = conn.execute(
            "SELECT id, username, password FROM users WHERE username = ?",
            (username,),
        ).fetchone()
        return dict(row) if row else None


def create_user(username, password):
    created_at = datetime.now().strftime("%b %d, %Y · %I:%M %p")
    password_hash = generate_password_hash(password, method="pbkdf2:sha256")
    with get_db() as conn:
        cur = conn.execute(
            "INSERT INTO users (username, password, created_at) VALUES (?, ?, ?)",
            (username, password_hash, created_at),
        )
        return cur.lastrowid


def get_all_notes(user_id):
    with get_db() as conn:
        rows = conn.execute(
            """SELECT id, title, content, created_at, updated_at FROM notes
               WHERE user_id = ? ORDER BY id DESC""",
            (user_id,),
        ).fetchall()
        return [
            {
                "id": r["id"],
                "title": r["title"],
                "content": r["content"] or "",
                "created_at": r["created_at"],
                "updated_at": r["updated_at"],
            }
            for r in rows
        ]


def get_note(note_id, user_id):
    with get_db() as conn:
        row = conn.execute(
            """SELECT id, title, content, created_at, updated_at FROM notes
               WHERE id = ? AND user_id = ?""",
            (note_id, user_id),
        ).fetchone()
        if not row:
            return None
        return {
            "id": row["id"],
            "title": row["title"],
            "content": row["content"] or "",
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }


def add_note_db(user_id, title, content):
    created_at = datetime.now().strftime("%b %d, %Y · %I:%M %p")
    with get_db() as conn:
        cur = conn.execute(
            "INSERT INTO notes (user_id, title, content, created_at) VALUES (?, ?, ?, ?)",
            (user_id, title, content, created_at),
        )
        return cur.lastrowid


def update_note_db(note_id, user_id, title, content):
    updated_at = datetime.now().strftime("%b %d, %Y · %I:%M %p")
    with get_db() as conn:
        conn.execute(
            """UPDATE notes SET title = ?, content = ?, updated_at = ? 
               WHERE id = ? AND user_id = ?""",
            (title, content, updated_at, note_id, user_id),
        )


def delete_note_db(note_id, user_id):
    with get_db() as conn:
        conn.execute("DELETE FROM notes WHERE id = ? AND user_id = ?", (note_id, user_id))


# ============ Auth Routes ============

@app.route("/login", methods=["GET", "POST"])
def login():
    if "user_id" in session:
        return redirect(url_for("index"))

    if request.method == "POST":
        username = request.form.get("username", "").strip().lower()
        password = request.form.get("password", "")

        if not username or not password:
            flash("Wizard name and password are required.", "error")
            return redirect(url_for("login"))

        user = get_user_by_username(username)
        if not user or not check_password_hash(user["password"], password):
            flash("Invalid incantation. Try again!", "error")
            return redirect(url_for("login"))

        session["user_id"] = user["id"]
        session["username"] = user["username"]
        flash("Mischief managed! Welcome to the Map.", "success")
        return redirect(url_for("index"))

    return render_template("login.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if "user_id" in session:
        return redirect(url_for("index"))

    if request.method == "POST":
        username = request.form.get("username", "").strip().lower()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")

        if not username or not password:
            flash("Wizard name and password are required.", "error")
            return redirect(url_for("register"))

        if len(username) < 3:
            flash("Wizard name must be at least 3 characters.", "error")
            return redirect(url_for("register"))

        if len(password) < 4:
            flash("Password must be at least 4 characters.", "error")
            return redirect(url_for("register"))

        if password != confirm:
            flash("Passwords do not match.", "error")
            return redirect(url_for("register"))

        if get_user_by_username(username):
            flash("That wizard name is already taken.", "error")
            return redirect(url_for("register"))

        create_user(username, password)
        flash("You have been sorted! Enter the Map to begin.", "success")
        return redirect(url_for("login"))

    return render_template("register.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("Mischief managed. Until we meet again.", "success")
    return redirect(url_for("login"))


# ============ Notes Routes (protected) ============

@app.route("/")
@login_required
def index():
    notes = get_all_notes(session["user_id"])
    return render_template("index.html", notes=notes)


@app.route("/add", methods=["POST"])
@login_required
def add_note():
    title = request.form.get("title", "").strip()
    content = request.form.get("content", "").strip()

    if not title:
        flash("Scroll title is required.", "error")
        return redirect(url_for("index"))

    add_note_db(session["user_id"], title, content)
    flash("Scroll inscribed successfully! Mischief managed.", "success")
    return redirect(url_for("index"))


@app.route("/edit/<int:note_id>", methods=["GET", "POST"])
@login_required
def edit_note(note_id):
    note = get_note(note_id, session["user_id"])
    if not note:
        flash("Scroll not found in the Map.", "error")
        return redirect(url_for("index"))

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        content = request.form.get("content", "").strip()

        if not title:
            flash("Scroll title is required.", "error")
            return redirect(url_for("edit_note", note_id=note_id))

        update_note_db(note_id, session["user_id"], title, content)
        flash("Scroll updated! Mischief managed.", "success")
        return redirect(url_for("index"))

    return render_template("edit.html", note=note)


@app.route("/delete/<int:note_id>", methods=["POST"])
@login_required
def delete_note(note_id):
    delete_note_db(note_id, session["user_id"])
    flash("Scroll incinerated. Mischief managed.", "success")
    return redirect(url_for("index"))


if __name__ == "__main__":
    init_db()
    app.run(debug=True, port=5000)
