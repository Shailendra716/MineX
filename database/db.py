import sqlite3
import os
from datetime import date

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "database", "minex.db")


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS sites (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            created_at TEXT DEFAULT (date('now'))
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS workers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            site_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            worker_code TEXT NOT NULL,
            mobile TEXT,
            date_added TEXT DEFAULT (date('now')),
            FOREIGN KEY (site_id) REFERENCES sites(id) ON DELETE CASCADE,
            UNIQUE(site_id, worker_code)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS attendance (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            worker_id INTEGER NOT NULL,
            log_date TEXT NOT NULL,
            start_time TEXT,
            end_time TEXT,
            wage REAL DEFAULT 0,
            overtime_hours REAL DEFAULT 0,
            overtime_wage REAL DEFAULT 0,
            deduction REAL DEFAULT 0,
            bonus REAL DEFAULT 0,
            notes TEXT DEFAULT '',
            total_payable REAL DEFAULT 0,
            FOREIGN KEY (worker_id) REFERENCES workers(id) ON DELETE CASCADE,
            UNIQUE(worker_id, log_date)
        )
    """)

    conn.commit()
    conn.close()


# --- Site operations ---

def add_site(name):
    conn = get_connection()
    try:
        conn.execute("INSERT INTO sites (name) VALUES (?)", (name,))
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()


def get_all_sites():
    conn = get_connection()
    rows = conn.execute("SELECT * FROM sites ORDER BY name").fetchall()
    conn.close()
    return [dict(r) for r in rows]


# --- Worker operations ---

def add_worker(site_id, name, worker_code, mobile, date_added=None):
    conn = get_connection()
    if date_added is None:
        date_added = date.today().isoformat()
    try:
        conn.execute(
            "INSERT INTO workers (site_id, name, worker_code, mobile, date_added) VALUES (?, ?, ?, ?, ?)",
            (site_id, name, worker_code, mobile, date_added)
        )
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()


def get_workers_by_site(site_id):
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM workers WHERE site_id = ? ORDER BY name", (site_id,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# --- Attendance operations ---

def save_attendance(worker_id, log_date, start_time, end_time, wage,
                    overtime_hours, overtime_wage, deduction, bonus, notes):
    total_payable = wage + overtime_wage + bonus - deduction
    conn = get_connection()
    conn.execute("""
        INSERT INTO attendance (worker_id, log_date, start_time, end_time, wage,
            overtime_hours, overtime_wage, deduction, bonus, notes, total_payable)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(worker_id, log_date) DO UPDATE SET
            start_time=excluded.start_time, end_time=excluded.end_time,
            wage=excluded.wage, overtime_hours=excluded.overtime_hours,
            overtime_wage=excluded.overtime_wage, deduction=excluded.deduction,
            bonus=excluded.bonus, notes=excluded.notes, total_payable=excluded.total_payable
    """, (worker_id, log_date, start_time, end_time, wage,
          overtime_hours, overtime_wage, deduction, bonus, notes, total_payable))
    conn.commit()
    conn.close()


def get_attendance(worker_id, log_date):
    conn = get_connection()
    row = conn.execute(
        "SELECT * FROM attendance WHERE worker_id = ? AND log_date = ?",
        (worker_id, log_date)
    ).fetchone()
    conn.close()
    return dict(row) if row else None


def get_daily_summary(site_id, log_date):
    conn = get_connection()
    rows = conn.execute("""
        SELECT w.name, w.worker_code, a.*
        FROM attendance a
        JOIN workers w ON w.id = a.worker_id
        WHERE w.site_id = ? AND a.log_date = ?
        ORDER BY w.name
    """, (site_id, log_date)).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_daily_total(site_id, log_date):
    conn = get_connection()
    row = conn.execute("""
        SELECT
            COUNT(*) as total_workers,
            COALESCE(SUM(a.total_payable), 0) as total_payable,
            COALESCE(SUM(a.overtime_wage), 0) as total_overtime_payable,
            COALESCE(SUM(a.overtime_hours), 0) as total_overtime_hours
        FROM attendance a
        JOIN workers w ON w.id = a.worker_id
        WHERE w.site_id = ? AND a.log_date = ?
    """, (site_id, log_date)).fetchone()
    conn.close()
    return dict(row)


def query_for_chatbot(site_id, sql_query, params=None):
    """Execute a read-only query for the chatbot. Returns list of dicts."""
    conn = get_connection()
    try:
        if params:
            rows = conn.execute(sql_query, params).fetchall()
        else:
            rows = conn.execute(sql_query).fetchall()
        return [dict(r) for r in rows]
    except Exception as e:
        return [{"error": str(e)}]
    finally:
        conn.close()
