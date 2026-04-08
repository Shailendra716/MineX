import streamlit as st
import sqlite3
import os
from datetime import date, datetime

# ── Database setup ──────────────────────────────────────────────────────────

DB_PATH = os.path.join(os.path.dirname(__file__), "minex.db")


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    conn = get_conn()
    c = conn.cursor()
    c.execute("""CREATE TABLE IF NOT EXISTS sites (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL UNIQUE
    )""")
    c.execute("""CREATE TABLE IF NOT EXISTS workers (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        site_id INTEGER NOT NULL,
        name TEXT NOT NULL,
        worker_code TEXT NOT NULL,
        mobile TEXT,
        date_added TEXT,
        FOREIGN KEY (site_id) REFERENCES sites(id) ON DELETE CASCADE,
        UNIQUE(site_id, worker_code)
    )""")
    c.execute("""CREATE TABLE IF NOT EXISTS attendance (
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
    )""")
    conn.commit()
    conn.close()


init_db()

# ── Theme ───────────────────────────────────────────────────────────────────

st.set_page_config(page_title="MineX Attendance", layout="wide")
st.markdown("""
<style>
    .stApp { background-color: #fff5f5; }
    header[data-testid="stHeader"] { background-color: #e8384f; }
    .block-container { padding-top: 2rem; }
    h1, h2, h3 { color: #c0392b; }
    .stButton > button {
        background-color: #e8384f; color: white; border: none; border-radius: 8px;
    }
    .stButton > button:hover { background-color: #c0392b; }
    div[data-testid="stMetric"] {
        background: white; padding: 12px; border-radius: 10px;
        border-left: 4px solid #e8384f; box-shadow: 0 1px 4px rgba(0,0,0,0.08);
    }
    .chat-msg { padding: 10px 14px; border-radius: 10px; margin: 6px 0; }
    .chat-user { background: #fce4e4; text-align: right; }
    .chat-bot { background: #ffffff; border: 1px solid #f0c0c0; }
</style>
""", unsafe_allow_html=True)

# ── Sidebar: Site selection ─────────────────────────────────────────────────

st.sidebar.title("MineX")
st.sidebar.markdown("---")

# Add site
with st.sidebar.expander("Add New Site"):
    new_site = st.text_input("Site Name", key="new_site")
    if st.button("Add Site", key="btn_add_site"):
        if new_site.strip():
            conn = get_conn()
            try:
                conn.execute("INSERT INTO sites (name) VALUES (?)", (new_site.strip(),))
                conn.commit()
                st.success(f"Site '{new_site.strip()}' added!")
                st.rerun()
            except sqlite3.IntegrityError:
                st.error("Site already exists!")
            finally:
                conn.close()

# Select site
conn = get_conn()
sites = [dict(r) for r in conn.execute("SELECT * FROM sites ORDER BY name").fetchall()]
conn.close()

if not sites:
    st.sidebar.warning("Add a site first to get started.")
    st.title("Welcome to MineX")
    st.info("Add a site from the sidebar to begin.")
    st.stop()

site_names = [s["name"] for s in sites]
selected_site_name = st.sidebar.selectbox("Select Site", site_names)
selected_site = next(s for s in sites if s["name"] == selected_site_name)
site_id = selected_site["id"]

# Navigation
page = st.sidebar.radio("Navigate", ["Workers", "Attendance", "Daily Summary", "Chatbot"])

# ── Page: Workers ───────────────────────────────────────────────────────────

if page == "Workers":
    st.title(f"Workers — {selected_site_name}")

    with st.expander("Add New Worker", expanded=False):
        col1, col2 = st.columns(2)
        w_name = col1.text_input("Worker Name")
        w_code = col2.text_input("Worker Code")
        col3, col4 = st.columns(2)
        w_mobile = col3.text_input("Mobile Number")
        w_date = col4.date_input("Date Added", value=date.today())

        if st.button("Add Worker"):
            if w_name.strip() and w_code.strip():
                conn = get_conn()
                try:
                    conn.execute(
                        "INSERT INTO workers (site_id, name, worker_code, mobile, date_added) VALUES (?,?,?,?,?)",
                        (site_id, w_name.strip(), w_code.strip(), w_mobile.strip(), w_date.isoformat())
                    )
                    conn.commit()
                    st.success(f"Worker '{w_name.strip()}' added!")
                    st.rerun()
                except sqlite3.IntegrityError:
                    st.error("Worker code already exists at this site!")
                finally:
                    conn.close()
            else:
                st.warning("Name and Code are required.")

    # Worker list
    conn = get_conn()
    workers = [dict(r) for r in conn.execute(
        "SELECT * FROM workers WHERE site_id=? ORDER BY name", (site_id,)
    ).fetchall()]
    conn.close()

    if workers:
        st.markdown(f"**Total Workers: {len(workers)}**")
        for w in workers:
            st.markdown(
                f"**{w['name']}** &nbsp; | &nbsp; Code: `{w['worker_code']}` &nbsp; | &nbsp; Mobile: {w['mobile'] or '-'}"
            )
    else:
        st.info("No workers added yet.")

# ── Page: Attendance ────────────────────────────────────────────────────────

elif page == "Attendance":
    st.title(f"Attendance — {selected_site_name}")

    att_date = st.date_input("Select Date", value=date.today(), key="att_date")

    conn = get_conn()
    workers = [dict(r) for r in conn.execute(
        "SELECT * FROM workers WHERE site_id=? ORDER BY name", (site_id,)
    ).fetchall()]
    conn.close()

    if not workers:
        st.warning("Add workers first from the Workers page.")
        st.stop()

    worker_names = [f"{w['name']} ({w['worker_code']})" for w in workers]
    selected_worker_label = st.selectbox("Select Worker", worker_names)
    selected_idx = worker_names.index(selected_worker_label)
    worker = workers[selected_idx]

    # Load existing attendance
    conn = get_conn()
    existing = conn.execute(
        "SELECT * FROM attendance WHERE worker_id=? AND log_date=?",
        (worker["id"], att_date.isoformat())
    ).fetchone()
    conn.close()
    existing = dict(existing) if existing else {}

    st.markdown(f"### {worker['name']} — {att_date.strftime('%d %b %Y')}")

    with st.form("attendance_form"):
        col1, col2 = st.columns(2)
        start_time = col1.text_input("Start Time (e.g. 08:00)", value=existing.get("start_time", ""))
        end_time = col2.text_input("End Time (e.g. 17:00)", value=existing.get("end_time", ""))

        col3, col4 = st.columns(2)
        wage = col3.number_input("Wage for Today (Rs.)", min_value=0.0, value=float(existing.get("wage", 0)), step=50.0)
        ot_hours = col4.number_input("Overtime Hours", min_value=0.0, value=float(existing.get("overtime_hours", 0)), step=0.5)

        col5, col6 = st.columns(2)
        ot_wage = col5.number_input("Overtime Wage (Rs.)", min_value=0.0, value=float(existing.get("overtime_wage", 0)), step=50.0)
        deduction = col6.number_input("Deduction (Rs.)", min_value=0.0, value=float(existing.get("deduction", 0)), step=10.0)

        bonus = st.number_input("Bonus (Rs.)", min_value=0.0, value=float(existing.get("bonus", 0)), step=10.0)
        notes = st.text_area("Notes", value=existing.get("notes", ""))

        total = wage + ot_wage + bonus - deduction
        st.markdown(f"### Total Payable: Rs. {total:,.2f}")

        submitted = st.form_submit_button("Save Attendance")
        if submitted:
            conn = get_conn()
            conn.execute("""
                INSERT INTO attendance (worker_id, log_date, start_time, end_time, wage,
                    overtime_hours, overtime_wage, deduction, bonus, notes, total_payable)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(worker_id, log_date) DO UPDATE SET
                    start_time=excluded.start_time, end_time=excluded.end_time,
                    wage=excluded.wage, overtime_hours=excluded.overtime_hours,
                    overtime_wage=excluded.overtime_wage, deduction=excluded.deduction,
                    bonus=excluded.bonus, notes=excluded.notes, total_payable=excluded.total_payable
            """, (worker["id"], att_date.isoformat(), start_time, end_time, wage,
                  ot_hours, ot_wage, deduction, bonus, notes, total))
            conn.commit()
            conn.close()
            st.success("Attendance saved!")
            st.rerun()

# ── Page: Daily Summary ────────────────────────────────────────────────────

elif page == "Daily Summary":
    st.title(f"Daily Summary — {selected_site_name}")

    summary_date = st.date_input("Select Date", value=date.today(), key="summary_date")

    conn = get_conn()
    logs = [dict(r) for r in conn.execute("""
        SELECT w.name, w.worker_code, a.*
        FROM attendance a JOIN workers w ON w.id = a.worker_id
        WHERE w.site_id=? AND a.log_date=? ORDER BY w.name
    """, (site_id, summary_date.isoformat())).fetchall()]

    totals = dict(conn.execute("""
        SELECT COUNT(*) as total_workers,
               COALESCE(SUM(a.total_payable),0) as total_payable,
               COALESCE(SUM(a.overtime_wage),0) as total_ot_wage,
               COALESCE(SUM(a.overtime_hours),0) as total_ot_hours
        FROM attendance a JOIN workers w ON w.id=a.worker_id
        WHERE w.site_id=? AND a.log_date=?
    """, (site_id, summary_date.isoformat())).fetchone())
    conn.close()

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Workers Present", totals["total_workers"])
    col2.metric("Total Payable", f"Rs. {totals['total_payable']:,.0f}")
    col3.metric("OT Hours", f"{totals['total_ot_hours']:.1f}")
    col4.metric("OT Payable", f"Rs. {totals['total_ot_wage']:,.0f}")

    if logs:
        st.markdown("---")
        for log in logs:
            with st.container():
                st.markdown(
                    f"**{log['name']}** (`{log['worker_code']}`) &nbsp;|&nbsp; "
                    f"{log['start_time']} - {log['end_time']} &nbsp;|&nbsp; "
                    f"Wage: Rs.{log['wage']:,.0f} &nbsp;|&nbsp; OT: {log['overtime_hours']}h / Rs.{log['overtime_wage']:,.0f} &nbsp;|&nbsp; "
                    f"Ded: Rs.{log['deduction']:,.0f} &nbsp;|&nbsp; Bonus: Rs.{log['bonus']:,.0f} &nbsp;|&nbsp; "
                    f"**Total: Rs.{log['total_payable']:,.0f}**"
                )
    else:
        st.info("No attendance records for this date.")

# ── Page: Chatbot ───────────────────────────────────────────────────────────

elif page == "Chatbot":
    st.title(f"Attendance Chatbot — {selected_site_name}")
    st.caption("Ask about attendance, salary, overtime, workers. Powered by Gemma.")

    if "chat_history" not in st.session_state:
        st.session_state.chat_history = []

    # Display chat history
    for msg in st.session_state.chat_history:
        if msg["role"] == "user":
            st.markdown(f'<div class="chat-msg chat-user">{msg["text"]}</div>', unsafe_allow_html=True)
        else:
            st.markdown(f'<div class="chat-msg chat-bot">{msg["text"]}</div>', unsafe_allow_html=True)

    user_input = st.chat_input("Ask something... e.g. 'Total salary payable today?'")

    if user_input:
        st.session_state.chat_history.append({"role": "user", "text": user_input})

        # Gather current data for context
        today = date.today().isoformat()
        conn = get_conn()

        all_workers = [dict(r) for r in conn.execute(
            "SELECT * FROM workers WHERE site_id=?", (site_id,)
        ).fetchall()]

        today_logs = [dict(r) for r in conn.execute("""
            SELECT w.name, w.worker_code, a.*
            FROM attendance a JOIN workers w ON w.id=a.worker_id
            WHERE w.site_id=? AND a.log_date=?
        """, (site_id, today)).fetchall()]

        today_totals = dict(conn.execute("""
            SELECT COUNT(*) as present,
                   COALESCE(SUM(a.total_payable),0) as total_payable,
                   COALESCE(SUM(a.overtime_wage),0) as ot_payable,
                   COALESCE(SUM(a.overtime_hours),0) as ot_hours,
                   COALESCE(SUM(a.wage),0) as total_wage
            FROM attendance a JOIN workers w ON w.id=a.worker_id
            WHERE w.site_id=? AND a.log_date=?
        """, (site_id, today)).fetchone())
        conn.close()

        # Build worker details string
        worker_details = ""
        for log in today_logs:
            worker_details += (
                f"- {log['name']} (Code: {log['worker_code']}): "
                f"Start={log['start_time']}, End={log['end_time']}, "
                f"Wage=Rs.{log['wage']}, OT={log['overtime_hours']}h, "
                f"OT Wage=Rs.{log['overtime_wage']}, Deduction=Rs.{log['deduction']}, "
                f"Bonus=Rs.{log['bonus']}, Total=Rs.{log['total_payable']}\n"
            )

        total_registered = len(all_workers)

        data_context = f"""Site: {selected_site_name}
Date: {today}
Total registered workers: {total_registered}
Workers present today: {today_totals['present']}
Total wage today: Rs.{today_totals['total_wage']}
Total overtime hours today: {today_totals['ot_hours']}
Total overtime payable today: Rs.{today_totals['ot_payable']}
Total salary payable today: Rs.{today_totals['total_payable']}

Individual worker attendance today:
{worker_details if worker_details else 'No attendance records for today.'}"""

        # Call Gemma via Ollama
        try:
            from langchain_ollama import ChatOllama
            from langchain_core.prompts import ChatPromptTemplate
            from langchain_core.output_parsers import StrOutputParser

            llm = ChatOllama(model="gemma3:1b", temperature=0.3)
            prompt = ChatPromptTemplate.from_messages([
                ("system", """You are MineX Attendance Assistant for a mining site. Answer questions about worker attendance, salary, overtime, and related data.
Use ONLY the data provided below. If the data doesn't have the answer, say so. Be concise and give numbers directly.

DATA:
{context}"""),
                ("human", "{question}")
            ])
            chain = prompt | llm | StrOutputParser()
            response = chain.invoke({"context": data_context, "question": user_input})
        except Exception as e:
            response = f"Error connecting to Gemma: {e}\n\nMake sure Ollama is running."

        st.session_state.chat_history.append({"role": "bot", "text": response})
        st.rerun()
