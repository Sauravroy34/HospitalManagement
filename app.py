import streamlit as st
import sqlite3
import pandas as pd
from datetime import datetime

# --- DATABASE SETUP ---

def db_connect():
    """Establishes a connection to the SQLite database."""
    conn = sqlite3.connect('hospital_full.db', check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn

def setup_database(conn):
    """Creates the necessary tables if they don't already exist."""
    cursor = conn.cursor()
    # Department
    cursor.execute("CREATE TABLE IF NOT EXISTS Department (dept_id INTEGER PRIMARY KEY, dept_name TEXT NOT NULL UNIQUE)")
    # Staff (with department link)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS Staff (
            staff_id INTEGER PRIMARY KEY, name TEXT NOT NULL, role TEXT NOT NULL,
            dept_id INTEGER,
            FOREIGN KEY (dept_id) REFERENCES Department(dept_id))
    """)
    # Doctor (with department link)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS Doctor (
            doctor_id INTEGER PRIMARY KEY, name TEXT NOT NULL, specialty TEXT NOT NULL,
            contact_number TEXT, dept_id INTEGER,
            FOREIGN KEY (dept_id) REFERENCES Department(dept_id))
    """)
    # Insurance
    cursor.execute("CREATE TABLE IF NOT EXISTS Insurance (insurance_id INTEGER PRIMARY KEY, provider_name TEXT NOT NULL, policy_details TEXT)")
    # Patient (with insurance link)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS Patient (
            patient_id INTEGER PRIMARY KEY, name TEXT NOT NULL, contact_number TEXT,
            insurance_id INTEGER,
            FOREIGN KEY (insurance_id) REFERENCES Insurance(insurance_id))
    """)
    # Schedule (for doctors)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS Schedule (
            schedule_id INTEGER PRIMARY KEY, doctor_id INTEGER NOT NULL,
            sch_date TEXT NOT NULL, sch_time TEXT NOT NULL, availability TEXT DEFAULT 'Available',
            FOREIGN KEY (doctor_id) REFERENCES Doctor(doctor_id))
    """)
    # Appointment (with schedule link)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS Appointment (
            appointment_id INTEGER PRIMARY KEY, patient_id INTEGER NOT NULL, doctor_id INTEGER NOT NULL,
            appointment_date TEXT NOT NULL, appointment_time TEXT NOT NULL, status TEXT DEFAULT 'Scheduled',
            schedule_id INTEGER,
            FOREIGN KEY (patient_id) REFERENCES Patient(patient_id),
            FOREIGN KEY (doctor_id) REFERENCES Doctor(doctor_id),
            FOREIGN KEY (schedule_id) REFERENCES Schedule(schedule_id))
    """)
    # Medical Record
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS MedicalRecord (
            record_id INTEGER PRIMARY KEY, patient_id INTEGER NOT NULL,
            history TEXT NOT NULL, record_date TEXT NOT NULL,
            FOREIGN KEY (patient_id) REFERENCES Patient(patient_id))
    """)
    # Billing
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS Billing (
            billing_id INTEGER PRIMARY KEY, amount REAL NOT NULL, details TEXT,
            staff_id INTEGER NOT NULL, appointment_id INTEGER,
            FOREIGN KEY (staff_id) REFERENCES Staff(staff_id),
            FOREIGN KEY (appointment_id) REFERENCES Appointment(appointment_id))
    """)
    # Ambulance
    cursor.execute("CREATE TABLE IF NOT EXISTS Ambulance (ambulance_id INTEGER PRIMARY KEY, vehicle_number TEXT NOT NULL UNIQUE, status TEXT DEFAULT 'Available')")
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS AmbulanceBooking (
            booking_id INTEGER PRIMARY KEY, ambulance_id INTEGER NOT NULL UNIQUE, patient_id INTEGER NOT NULL,
            pickup_address TEXT, booking_time TEXT,
            FOREIGN KEY (ambulance_id) REFERENCES Ambulance(ambulance_id),
            FOREIGN KEY (patient_id) REFERENCES Patient(patient_id))
    """)
    # Pharmacy and Inventory
    cursor.execute("CREATE TABLE IF NOT EXISTS Pharmacy (pharmacy_id INTEGER PRIMARY KEY, name TEXT NOT NULL DEFAULT 'Central Pharmacy')")
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS Inventory (
            item_id INTEGER PRIMARY KEY, pharmacy_id INTEGER NOT NULL,
            item_name TEXT NOT NULL UNIQUE, stock INTEGER NOT NULL DEFAULT 0, price REAL DEFAULT 0.0,
            FOREIGN KEY (pharmacy_id) REFERENCES Pharmacy(pharmacy_id))
    """)
    # Populate default pharmacy if needed
    cursor.execute("INSERT OR IGNORE INTO Pharmacy (name) VALUES ('Central Pharmacy')")
    conn.commit()

# --- HELPER & QUERY FUNCTIONS ---

def execute_query(conn, query, params=()):
    """Executes a write query (INSERT, UPDATE, DELETE)."""
    cursor = conn.cursor()
    cursor.execute(query, params)
    conn.commit()

def get_data_as_df(conn, query, params=()):
    """Fetches data and returns it as a Pandas DataFrame."""
    return pd.read_sql_query(query, conn, params=params)

def get_names_dict(conn, table, id_col, name_col, where_clause="1=1"):
    """Fetches data as a dictionary {str(name): id} for select boxes."""
    query = f"SELECT {id_col}, {name_col} FROM {table} WHERE {where_clause}"
    df = get_data_as_df(conn, query)
    return {str(row[name_col]): row[id_col] for _, row in df.iterrows()}

def get_items_dict(conn):
    """Fetches inventory items {name: (id, price)}."""
    df = get_data_as_df(conn, "SELECT item_id, item_name, price FROM Inventory WHERE pharmacy_id = 1 AND stock > 0")
    return {str(row['item_name']): (row['item_id'], row['price']) for _, row in df.iterrows()}

def update_stock(conn, item_id, qty):
    """Updates stock for an item."""
    execute_query(conn, "UPDATE Inventory SET stock = stock - ? WHERE item_id = ?", (qty, item_id))

def populate_ambulances(conn, total_ambulances):
    """Ensures the ambulance table has the specified number of vehicles."""
    current_count = conn.execute("SELECT COUNT(*) FROM Ambulance").fetchone()[0]
    if current_count < total_ambulances:
        for i in range(current_count + 1, total_ambulances + 1):
            execute_query(conn, "INSERT OR IGNORE INTO Ambulance (vehicle_number) VALUES (?)", (f"AMB-{i:03d}",))

# --- MAIN APP UI ---

def main():
    st.set_page_config(page_title="Hospital Management System", layout="wide", page_icon="🏥")
    st.markdown("""<style> /* CSS for modern look */ </style>""", unsafe_allow_html=True)
    st.title("Hospital Management System")

    conn = db_connect()
    setup_database(conn)

    st.sidebar.title("Navigation")
    # Ambulance fleet size controller
    total_ambulances = st.sidebar.number_input("Total Ambulance Fleet", min_value=1, value=5, step=1)
    populate_ambulances(conn, total_ambulances)

    menu_options = ["Dashboard", "Staff", "Departments", "Doctors", "Patients", "Insurance", "Appointments", "Schedules", "Medical Records", "Ambulance", "Billing", "Pharmacy"]
    choice = st.sidebar.radio("Go to", menu_options)

    # --- DASHBOARD ---
    if choice == "Dashboard":
        st.header("Hospital Dashboard")
        col1, col2, col3, col4 = st.columns(4)
        col1.metric("Total Staff", conn.execute("SELECT COUNT(*) FROM Staff").fetchone()[0])
        col2.metric("Total Doctors", conn.execute("SELECT COUNT(*) FROM Doctor").fetchone()[0])
        col3.metric("Total Patients", conn.execute("SELECT COUNT(*) FROM Patient").fetchone()[0])
        col4.metric("Available Ambulances", conn.execute("SELECT COUNT(*) FROM Ambulance WHERE status = 'Available'").fetchone()[0])
        col5, col6 = st.columns(2)
        col5.metric("Total Appointments", conn.execute("SELECT COUNT(*) FROM Appointment").fetchone()[0])
        col6.metric("Total Billings", conn.execute("SELECT COUNT(*) FROM Billing").fetchone()[0])
        st.subheader("Upcoming Appointments")
        st.dataframe(get_data_as_df(conn, """
            SELECT p.name AS Patient, d.name AS Doctor, a.appointment_date AS Date, a.appointment_time AS Time, a.status
            FROM Appointment a JOIN Patient p ON a.patient_id = p.patient_id JOIN Doctor d ON a.doctor_id = d.doctor_id
            WHERE a.appointment_date >= date('now') ORDER BY a.appointment_date, a.appointment_time LIMIT 10
        """), use_container_width=True)

    # --- STAFF ---
    elif choice == "Staff":
        st.header("Staff Management")
        with st.expander("Add New Staff"):
            with st.form("staff_form", clear_on_submit=True):
                name = st.text_input("Staff Name")
                role = st.text_input("Role (e.g., Nurse, Receptionist)")
                depts = get_names_dict(conn, "Department", "dept_id", "dept_name")
                dept_name = st.selectbox("Department", options=list(depts.keys()))
                dept_id = depts.get(dept_name)
                if st.form_submit_button("Add Staff"):
                    execute_query(conn, "INSERT INTO Staff (name, role, dept_id) VALUES (?, ?, ?)", (name, role, dept_id))
                    st.success(f"Staff member '{name}' added.")
        st.subheader("Current Staff")
        st.dataframe(get_data_as_df(conn, """
            SELECT s.staff_id AS ID, s.name, s.role, d.dept_name AS Department
            FROM Staff s LEFT JOIN Department d ON s.dept_id = d.dept_id
        """), use_container_width=True)

    # --- DEPARTMENTS ---
    elif choice == "Departments":
        st.header("Department Management")
        with st.expander("Add New Department"):
            with st.form("dept_form", clear_on_submit=True):
                dept_name = st.text_input("Department Name")
                if st.form_submit_button("Add Department"):
                    execute_query(conn, "INSERT INTO Department (dept_name) VALUES (?)", (dept_name,))
                    st.success(f"Department '{dept_name}' added.")
        st.subheader("Hospital Departments")
        st.dataframe(get_data_as_df(conn, "SELECT dept_id AS ID, dept_name AS Department FROM Department"), use_container_width=True)

    # --- DOCTORS ---
    elif choice == "Doctors":
        st.header("Doctor Management")
        with st.expander("Add New Doctor"):
            with st.form("doctor_form", clear_on_submit=True):
                depts = get_names_dict(conn, "Department", "dept_id", "dept_name")
                name = st.text_input("Name")
                specialty = st.text_input("Specialty")
                contact = st.text_input("Contact Number")
                dept_name = st.selectbox("Department", options=list(depts.keys()))
                dept_id = depts.get(dept_name)
                if st.form_submit_button("Add Doctor"):
                    execute_query(conn, "INSERT INTO Doctor (name, specialty, contact_number, dept_id) VALUES (?, ?, ?, ?)", (name, specialty, contact, dept_id))
                    st.success(f"Doctor '{name}' added.")
        st.subheader("Current Doctors")
        st.dataframe(get_data_as_df(conn, """
            SELECT d.doctor_id AS ID, d.name, d.specialty, d.contact_number, IFNULL(p.dept_name, 'N/A') as Department
            FROM Doctor d LEFT JOIN Department p ON d.dept_id = p.dept_id
        """), use_container_width=True)

    # --- PATIENTS ---
    elif choice == "Patients":
        st.header("Patient Management")
        with st.expander("Add New Patient"):
            with st.form("patient_form", clear_on_submit=True):
                name = st.text_input("Patient Name")
                contact = st.text_input("Contact Number")
                insurances = get_names_dict(conn, "Insurance", "insurance_id", "provider_name")
                insurance_options = ["None"] + list(insurances.keys())
                insurance_provider = st.selectbox("Insurance Provider", options=insurance_options)
                insurance_id = insurances.get(insurance_provider) if insurance_provider != "None" else None
                if st.form_submit_button("Add Patient"):
                    execute_query(conn, "INSERT INTO Patient (name, contact_number, insurance_id) VALUES (?, ?, ?)", (name, contact, insurance_id))
                    st.success(f"Patient '{name}' added.")
        st.subheader("Registered Patients")
        st.dataframe(get_data_as_df(conn, """
            SELECT p.patient_id AS ID, p.name, p.contact_number, i.provider_name AS Insurance
            FROM Patient p LEFT JOIN Insurance i ON p.insurance_id = i.insurance_id
        """), use_container_width=True)

    # --- INSURANCE ---
    elif choice == "Insurance":
        st.header("Insurance Management")
        with st.expander("Add New Insurance Provider"):
            with st.form("insurance_form", clear_on_submit=True):
                provider = st.text_input("Provider Name")
                details = st.text_area("Policy Details")
                if st.form_submit_button("Add Insurance"):
                    execute_query(conn, "INSERT INTO Insurance (provider_name, policy_details) VALUES (?, ?)", (provider, details))
                    st.success(f"Insurance '{provider}' added.")
        st.subheader("Insurance Providers")
        st.dataframe(get_data_as_df(conn, "SELECT insurance_id AS ID, provider_name, policy_details FROM Insurance"), use_container_width=True)

    # --- APPOINTMENTS ---
    elif choice == "Appointments":
        st.header("Appointment Management")
        col1, col2 = st.columns(2)
        with col1:
            with st.expander("Schedule New Appointment"):
                with st.form("appt_form", clear_on_submit=True):
                    patients = get_names_dict(conn, "Patient", "patient_id", "name")
                    doctors = get_names_dict(conn, "Doctor", "doctor_id", "name")
                    patient_name = st.selectbox("Patient", list(patients.keys()))
                    doctor_name = st.selectbox("Doctor", list(doctors.keys()))
                    app_date = st.date_input("Date", min_value=datetime.today())
                    app_time = st.time_input("Time")
                    if st.form_submit_button("Schedule"):
                        execute_query(conn, """
                            INSERT INTO Appointment (patient_id, doctor_id, appointment_date, appointment_time)
                            VALUES (?, ?, ?, ?)
                        """, (patients[patient_name], doctors[doctor_name], app_date.strftime('%Y-%m-%d'), app_time.strftime('%H:%M:%S')))
                        st.success("Appointment scheduled.")
        with col2:
            with st.expander("Cancel Appointment"):
                with st.form("cancel_appt_form", clear_on_submit=True):
                    appts = get_names_dict(conn, "Appointment", "appointment_id", "appointment_id", where_clause="status = 'Scheduled'")
                    appt_id_str = st.selectbox("Select Appointment ID to Cancel", list(appts.keys()))
                    if st.form_submit_button("Cancel Appointment"):
                        if appt_id_str:
                            appt_id = appts[appt_id_str]
                            execute_query(conn, "UPDATE Appointment SET status = 'Cancelled' WHERE appointment_id = ?", (appt_id,))
                            st.warning(f"Appointment {appt_id} cancelled.")
        st.subheader("All Appointments")
        st.dataframe(get_data_as_df(conn, """
            SELECT a.appointment_id AS ID, p.name AS Patient, d.name AS Doctor,
                   a.appointment_date, a.appointment_time, a.status
            FROM Appointment a
            JOIN Patient p ON a.patient_id = p.patient_id
            JOIN Doctor d ON a.doctor_id = d.doctor_id
            ORDER BY a.appointment_date DESC
        """), use_container_width=True)

    # --- SCHEDULES ---
    elif choice == "Schedules":
        st.header("Doctor Schedules")
        with st.expander("Add New Schedule Slot"):
            with st.form("schedule_form", clear_on_submit=True):
                doctors = get_names_dict(conn, "Doctor", "doctor_id", "name")
                doctor_name = st.selectbox("Doctor", list(doctors.keys()))
                sch_date = st.date_input("Schedule Date", min_value=datetime.today())
                sch_time = st.time_input("Schedule Time")
                availability = st.selectbox("Availability", ['Available', 'Booked'])
                if st.form_submit_button("Add Schedule"):
                    execute_query(conn, """
                        INSERT INTO Schedule (doctor_id, sch_date, sch_time, availability)
                        VALUES (?, ?, ?, ?)
                    """, (doctors[doctor_name], sch_date.strftime('%Y-%m-%d'), sch_time.strftime('%H:%M:%S'), availability))
                    st.success("Schedule slot added.")
        st.subheader("Doctor Schedules")
        st.dataframe(get_data_as_df(conn, """
            SELECT s.schedule_id AS ID, d.name AS Doctor, s.sch_date AS Date, s.sch_time AS Time, s.availability
            FROM Schedule s JOIN Doctor d ON s.doctor_id = d.doctor_id
            ORDER BY s.sch_date, s.sch_time
        """), use_container_width=True)

    # --- MEDICAL RECORDS ---
    elif choice == "Medical Records":
        st.header("Medical Records Management")
        with st.expander("Add New Medical Record"):
            with st.form("record_form", clear_on_submit=True):
                patients = get_names_dict(conn, "Patient", "patient_id", "name")
                patient_name = st.selectbox("Patient", list(patients.keys()))
                history = st.text_area("Medical History")
                record_date = st.date_input("Record Date", value=datetime.today())
                if st.form_submit_button("Add Record"):
                    execute_query(conn, """
                        INSERT INTO MedicalRecord (patient_id, history, record_date)
                        VALUES (?, ?, ?)
                    """, (patients[patient_name], history, record_date.strftime('%Y-%m-%d')))
                    st.success("Medical record added.")
        st.subheader("Medical Records")
        st.dataframe(get_data_as_df(conn, """
            SELECT mr.record_id AS ID, p.name AS Patient, mr.history, mr.record_date
            FROM MedicalRecord mr JOIN Patient p ON mr.patient_id = p.patient_id
            ORDER BY mr.record_date DESC
        """), use_container_width=True)

    # --- AMBULANCE ---
    elif choice == "Ambulance":
        st.header("Ambulance Service ")
        col1, col2 = st.columns(2)
        with col1:
            with st.expander("Book an Ambulance"):
                with st.form("book_amb_form", clear_on_submit=True):
                    avail_ambs = get_names_dict(conn, "Ambulance", "ambulance_id", "vehicle_number", where_clause="status = 'Available'")
                    patients = get_names_dict(conn, "Patient", "patient_id", "name")
                    amb_v_num = st.selectbox("Available Ambulance", list(avail_ambs.keys()))
                    patient_name = st.selectbox("Patient", list(patients.keys()))
                    address = st.text_area("Pickup Address")
                    if st.form_submit_button("Book Ambulance"):
                        if amb_v_num and patient_name and address:
                            amb_id = avail_ambs[amb_v_num]
                            execute_query(conn, "UPDATE Ambulance SET status = 'In Use' WHERE ambulance_id = ?", (amb_id,))
                            execute_query(conn, """
                                INSERT INTO AmbulanceBooking (ambulance_id, patient_id, pickup_address, booking_time)
                                VALUES (?, ?, ?, ?)
                            """, (amb_id, patients[patient_name], address, datetime.now().strftime('%Y-%m-%d %H:%M:%S')))
                            st.success(f"{amb_v_num} booked for {patient_name}.")
        with col2:
            with st.expander("Cancel Ambulance Booking"):
                with st.form("cancel_amb_form", clear_on_submit=True):
                    booked_ambs = get_names_dict(conn, "AmbulanceBooking", "ambulance_id", "ambulance_id")
                    amb_id_str = st.selectbox("Select Booking to Cancel (by Ambulance ID)", list(booked_ambs.keys()))
                    if st.form_submit_button("Cancel Booking"):
                        if amb_id_str:
                            amb_id_to_cancel = booked_ambs[amb_id_str]
                            execute_query(conn, "DELETE FROM AmbulanceBooking WHERE ambulance_id = ?", (amb_id_to_cancel,))
                            execute_query(conn, "UPDATE Ambulance SET status = 'Available' WHERE ambulance_id = ?", (amb_id_to_cancel,))
                            st.warning(f"Booking for Ambulance ID {amb_id_to_cancel} cancelled.")
        st.subheader("Ambulance Fleet Status")
        st.dataframe(get_data_as_df(conn, """
            SELECT a.ambulance_id AS ID, a.vehicle_number, a.status,
                   p.name AS Patient, ab.pickup_address, ab.booking_time
            FROM Ambulance a
            LEFT JOIN AmbulanceBooking ab ON a.ambulance_id = ab.ambulance_id
            LEFT JOIN Patient p ON ab.patient_id = p.patient_id
        """), use_container_width=True)

    # --- BILLING ---
    elif choice == "Billing":
        st.header("Billing Management")
        if 'bill_items' not in st.session_state:
            st.session_state.bill_items = []
        
        # Add medicine to bill
        with st.expander("Add Medicine to Bill"):
            items_dict = get_items_dict(conn)
            if items_dict:
                col1, col2 = st.columns(2)
                with col1:
                    selected_item = st.selectbox("Medicine", list(items_dict.keys()))
                with col2:
                    qty = st.number_input("Qty", min_value=1, step=1)
                if st.button("Add to Bill") and selected_item:
                    item_id, price = items_dict[selected_item]
                    st.session_state.bill_items.append({"name": selected_item, "id": item_id, "qty": qty, "price": price})
                    st.success(f"Added {qty}x {selected_item}")
                    st.rerun()
            else:
                st.info("No items in stock.")
        
        # Display current bill items
        if st.session_state.bill_items:
            st.subheader("Current Bill Items")
            bill_df = pd.DataFrame(st.session_state.bill_items)
            bill_df['subtotal'] = bill_df['qty'] * bill_df['price']
            st.dataframe(bill_df[['name', 'qty', 'price', 'subtotal']], use_container_width=True)
            total_amount = bill_df['subtotal'].sum()
            st.metric("Total Amount", f"RS {total_amount:.2f}")
            
            if st.button("Clear Bill"):
                st.session_state.bill_items = []
                st.rerun()
        else:
            st.info("No items added to bill yet.")
        
        # Generate bill form
        with st.expander("Generate New Bill"):
            if st.session_state.bill_items:
                with st.form("billing_form", clear_on_submit=True):
                    staffs = get_names_dict(conn, "Staff", "staff_id", "name")
                    appts = get_names_dict(conn, "Appointment", "appointment_id", "appointment_id", where_clause="status != 'Cancelled'")
                    staff_name = st.selectbox("Handling Staff", list(staffs.keys()))
                    appt_id_str = st.selectbox("Related Appointment (optional)", options=["None"] + list(appts.keys()))
                    details = st.text_area("Additional Billing Details")
                    appt_id = appts.get(appt_id_str) if appt_id_str != "None" else None
                    submitted = st.form_submit_button("Generate Bill")
                    if submitted and staff_name:
                        # Prepare details
                        items_text = ", ".join([f"{item['name']} x{item['qty']}" for item in st.session_state.bill_items])
                        full_details = f"{items_text}. {details}".strip(". ")
                        execute_query(conn, """
                            INSERT INTO Billing (amount, details, staff_id, appointment_id)
                            VALUES (?, ?, ?, ?)
                        """, (total_amount, full_details, staffs[staff_name], appt_id))
                        # Update stocks
                        for item in st.session_state.bill_items:
                            update_stock(conn, item['id'], item['qty'])
                        st.success("Bill generated and stock updated.")
                        st.session_state.bill_items = []
                        st.rerun()
            else:
                st.warning("Add items to bill first.")
        
        st.subheader("Billing Records")
        st.dataframe(get_data_as_df(conn, """
            SELECT b.billing_id AS ID, b.amount, b.details,
                   s.name AS Staff, a.appointment_id, p.name AS Patient
            FROM Billing b
            JOIN Staff s ON b.staff_id = s.staff_id
            LEFT JOIN Appointment a ON b.appointment_id = a.appointment_id
            LEFT JOIN Patient p ON a.patient_id = p.patient_id
            ORDER BY b.billing_id DESC
        """), use_container_width=True)

    # --- PHARMACY ---
    elif choice == "Pharmacy":
        st.header("Pharmacy Inventory ")
        with st.expander("Add New Inventory Item"):
            with st.form("inventory_form", clear_on_submit=True):
                item_name = st.text_input("Item/Medicine Name")
                stock = st.number_input("Initial Stock Quantity", min_value=0, step=1)
                price = st.number_input("Price per Unit", min_value=0.0, step=0.01)
                if st.form_submit_button("Add Item"):
                    execute_query(conn, "INSERT INTO Inventory (pharmacy_id, item_name, stock, price) VALUES (1, ?, ?, ?)", (item_name, stock, price))
                    st.success(f"Added '{item_name}' to inventory.")
        st.subheader("Current Inventory")
        st.dataframe(get_data_as_df(conn, "SELECT item_id AS ID, item_name AS Medicine, stock, price FROM Inventory WHERE pharmacy_id = 1"), use_container_width=True)

    conn.close()

if __name__ == "__main__":
    main()