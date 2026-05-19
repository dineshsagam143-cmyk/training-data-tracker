import streamlit as st
import pandas as pd
import sqlite3
from datetime import date, timedelta
from io import BytesIO

st.set_page_config(page_title="Training Data Tracker Portal", layout="wide")

conn = sqlite3.connect("training_portal.db", check_same_thread=False)

conn.execute("""
CREATE TABLE IF NOT EXISTS workers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT,
    mobile TEXT,
    contractor TEXT,
    category TEXT,
    department TEXT,
    status TEXT
)
""")

conn.execute("""
CREATE TABLE IF NOT EXISTS training_master (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    topic TEXT,
    training_type TEXT,
    frequency TEXT,
    trainer TEXT,
    duration TEXT,
    passing_score INTEGER
)
""")

conn.execute("""
CREATE TABLE IF NOT EXISTS attendance (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    worker_id INTEGER,
    training_id INTEGER,
    training_date TEXT,
    pre_score INTEGER,
    post_score INTEGER,
    result TEXT,
    certificate_issued TEXT,
    next_due_date TEXT
)
""")

conn.commit()

st.title("Training Data Tracker Portal")
st.caption("For Drivers and Contract Workmen")

menu = st.sidebar.radio(
    "Menu",
    [
        "Dashboard",
        "Add Worker",
        "View Workers",
        "Add Training",
        "Mark Attendance",
        "Training Records",
        "Export Reports"
    ]
)

def get_workers():
    return pd.read_sql_query("SELECT * FROM workers", conn)

def get_trainings():
    return pd.read_sql_query("SELECT * FROM training_master", conn)

def get_attendance():
    query = """
    SELECT 
        attendance.id,
        workers.name AS worker_name,
        workers.contractor,
        workers.category,
        training_master.topic,
        training_master.training_type,
        attendance.training_date,
        attendance.pre_score,
        attendance.post_score,
        attendance.result,
        attendance.certificate_issued,
        attendance.next_due_date
    FROM attendance
    LEFT JOIN workers ON attendance.worker_id = workers.id
    LEFT JOIN training_master ON attendance.training_id = training_master.id
    """
    return pd.read_sql_query(query, conn)

if menu == "Dashboard":
    st.subheader("Dashboard")

    workers = get_workers()
    attendance = get_attendance()

    col1, col2, col3, col4 = st.columns(4)

    col1.metric("Total Workers", len(workers))
    col2.metric("Drivers", len(workers[workers["category"] == "Driver"]) if not workers.empty else 0)
    col3.metric("Contract Workmen", len(workers[workers["category"] == "Contract Workman"]) if not workers.empty else 0)
    col4.metric("Training Records", len(attendance))

    st.divider()

    if not workers.empty:
        st.subheader("Contractor-wise Worker Count")
        contractor_count = workers.groupby("contractor").size().reset_index(name="count")
        st.bar_chart(contractor_count.set_index("contractor"))

    if not attendance.empty:
        st.subheader("Training Result Summary")
        result_count = attendance.groupby("result").size().reset_index(name="count")
        st.bar_chart(result_count.set_index("result"))

        st.subheader("Refresher Due / Overdue")
        today = pd.to_datetime(date.today())
        attendance["next_due_date_dt"] = pd.to_datetime(attendance["next_due_date"], errors="coerce")
        due_df = attendance[attendance["next_due_date_dt"] <= today + pd.Timedelta(days=30)]
        st.dataframe(due_df.drop(columns=["next_due_date_dt"]), use_container_width=True)

if menu == "Add Worker":
    st.subheader("Add Worker / Driver")

    name = st.text_input("Full Name")
    mobile = st.text_input("Mobile Number")
    contractor = st.text_input("Contractor Name")
    department = st.text_input("Department / Site")
    category = st.selectbox("Category", ["Driver", "Contract Workman"])
    status = st.selectbox("Status", ["Active", "Inactive"])

    if st.button("Save Worker"):
        conn.execute(
            "INSERT INTO workers(name, mobile, contractor, category, department, status) VALUES (?, ?, ?, ?, ?, ?)",
            (name, mobile, contractor, category, department, status)
        )
        conn.commit()
        st.success("Worker saved successfully")

if menu == "View Workers":
    st.subheader("Worker Records")

    df = get_workers()

    search = st.text_input("Search by name, mobile, contractor, or category")

    if search and not df.empty:
        df = df[
            df.astype(str)
            .apply(lambda row: row.str.contains(search, case=False, na=False).any(), axis=1)
        ]

    st.dataframe(df, use_container_width=True)

if menu == "Add Training":
    st.subheader("Add Training Master")

    topic = st.text_input("Training Topic")
    training_type = st.selectbox("Training Type", ["Induction", "Refresher", "Special", "Toolbox Talk"])
    frequency = st.selectbox("Frequency", ["One-time", "Monthly", "3 Monthly", "6 Monthly", "Annual"])
    trainer = st.text_input("Trainer Name")
    duration = st.text_input("Duration")
    passing_score = st.number_input("Passing Score", min_value=0, max_value=100, value=50)

    if st.button("Save Training"):
        conn.execute(
            "INSERT INTO training_master(topic, training_type, frequency, trainer, duration, passing_score) VALUES (?, ?, ?, ?, ?, ?)",
            (topic, training_type, frequency, trainer, duration, passing_score)
        )
        conn.commit()
        st.success("Training saved successfully")

if menu == "Mark Attendance":
    st.subheader("Mark Training Attendance")

    workers = get_workers()
    trainings = get_trainings()

    if workers.empty or trainings.empty:
        st.warning("Please add workers and training topics first.")
    else:
        worker_choice = st.selectbox(
            "Select Worker",
            workers["id"].astype(str) + " - " + workers["name"] + " - " + workers["category"]
        )

        training_choice = st.selectbox(
            "Select Training",
            trainings["id"].astype(str) + " - " + trainings["topic"]
        )

        worker_id = int(worker_choice.split(" - ")[0])
        training_id = int(training_choice.split(" - ")[0])

        training_date = st.date_input("Training Date", date.today())
        pre_score = st.number_input("Pre-Test Score", min_value=0, max_value=100, value=0)
        post_score = st.number_input("Post-Test Score", min_value=0, max_value=100, value=0)

        selected_training = trainings[trainings["id"] == training_id].iloc[0]
        passing_score = selected_training["passing_score"]
        frequency = selected_training["frequency"]

        result = "Pass" if post_score >= passing_score else "Fail"
        certificate_issued = st.selectbox("Certificate Issued", ["Yes", "No"])

        if frequency == "Monthly":
            next_due = training_date + timedelta(days=30)
        elif frequency == "3 Monthly":
            next_due = training_date + timedelta(days=90)
        elif frequency == "6 Monthly":
            next_due = training_date + timedelta(days=180)
        elif frequency == "Annual":
            next_due = training_date + timedelta(days=365)
        else:
            next_due = None

        st.info(f"Calculated Result: {result}")

        if next_due:
            st.info(f"Next Due Date: {next_due}")

        if st.button("Save Attendance"):
            conn.execute(
                """
                INSERT INTO attendance(
                    worker_id, training_id, training_date, pre_score, post_score,
                    result, certificate_issued, next_due_date
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    worker_id,
                    training_id,
                    str(training_date),
                    pre_score,
                    post_score,
                    result,
                    certificate_issued,
                    str(next_due) if next_due else ""
                )
            )
            conn.commit()
            st.success("Attendance saved successfully")

if menu == "Training Records":
    st.subheader("Training Attendance Records")

    df = get_attendance()

    search = st.text_input("Search training records")

    if search and not df.empty:
        df = df[
            df.astype(str)
            .apply(lambda row: row.str.contains(search, case=False, na=False).any(), axis=1)
        ]

    st.dataframe(df, use_container_width=True)

if menu == "Export Reports":
    st.subheader("Export Reports")

    workers = get_workers()
    trainings = get_trainings()
    attendance = get_attendance()

    output = BytesIO()

    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        workers.to_excel(writer, sheet_name="Workers", index=False)
        trainings.to_excel(writer, sheet_name="Training_Master", index=False)
        attendance.to_excel(writer, sheet_name="Attendance", index=False)

    st.download_button(
        label="Download Full Excel Report",
        data=output.getvalue(),
        file_name="training_data_tracker_report.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )