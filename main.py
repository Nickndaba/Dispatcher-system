# ============================================================
# EFD-CTS OPERATIONS DASHBOARD
# Enterprise Fleet Dispatch & Consignment Tracking System
# Python + Tkinter + MySQL (XAMPP)
# ============================================================

# Import Tkinter for the graphical interface.
import tkinter as tk
from tkinter import ttk, messagebox

# Import date and time utilities.
from datetime import datetime

# Import math to reject invalid values such as infinity and NaN.
import math

# Import traceback to show detailed errors in the terminal.
import traceback

# Import database services.
from dashboard_service import get_vehicles, get_depots, get_drivers
from dispatch_service import schedule_trip
from manifest_service import get_manifest_data, validate_manifest_capacity
from database import get_connection


# ============================================================
# APPLICATION SETTINGS
# ============================================================

root = tk.Tk()
root.title("EFD-CTS | Operations Dashboard")
root.geometry("1180x780")
root.minsize(950, 650)
root.configure(bg="#F2F5F9")

# Application colours.
BG = "#F2F5F9"
NAVY = "#16324F"
WHITE = "#FFFFFF"

# Status colours.
GREEN_BG = "#DCFCE7"
GREEN_FG = "#166534"

RED_BG = "#FEE2E2"
RED_FG = "#991B1B"

BLUE_BG = "#DBEAFE"
BLUE_FG = "#1D4ED8"

GREY_BG = "#F3F4F6"
GREY_FG = "#6B7280"

# IMPORTANT:
# Change this to the user_id of a real, active dispatcher in your users table.
# This is a temporary setting until your login system supplies the logged-in user ID.
DISPATCHER_USER_ID = 2

# Store the records currently loaded from MySQL.
vehicle_records = []

# Store the lookup records used by the dropdowns.
vehicle_lookup = {}
driver_lookup = {}
depot_lookup = {}


# ============================================================
# MESSAGE HANDLING
# ============================================================

def show_message(message, kind="info"):
    """Display a message on the dashboard."""

    colours = {
        "info": "#1D4ED8",
        "success": "#15803D",
        "error": "#B91C1C",
        "warning": "#B45309"
    }

    message_label.config(
        text=message,
        fg=colours.get(kind, "#1D4ED8")
    )

    # Immediately refresh the visible interface.
    root.update_idletasks()


def show_error_details(title, message, error):
    """Show an error on the dashboard and in a popup."""

    # Print the full error and traceback for debugging.
    print(f"\n{title}: {error}")
    traceback.print_exc()

    # Show the shorter error in the dashboard banner.
    show_message(message, "error")

    # Show the actual error in a popup so it is not missed.
    messagebox.showerror(
        title,
        f"{message}\n\nTechnical details:\n{error}",
        parent=root
    )


# ============================================================
# DATABASE HELPERS
# ============================================================

def get_vehicle_capacity(vehicle_id):
    """Return the maximum cargo weight for a vehicle."""

    connection = get_connection()
    if connection is None:
        raise RuntimeError("Could not connect to the database.")

    try:
        cursor = connection.cursor()
        try:
            cursor.execute(
                """
                SELECT vehicle_capacity_kg
                FROM vehicles
                WHERE vehicle_id = %s
                """,
                (vehicle_id,)
            )

            result = cursor.fetchone()
            if result is None:
                return None

            return float(result[0])
        finally:
            cursor.close()
    finally:
        connection.close()


def get_vehicle_status(vehicle_id):
    """Return the stored status of a vehicle in lowercase."""

    connection = get_connection()
    if connection is None:
        raise RuntimeError("Could not connect to the database.")

    try:
        cursor = connection.cursor()
        try:
            cursor.execute(
                """
                SELECT vehicle_status
                FROM vehicles
                WHERE vehicle_id = %s
                """,
                (vehicle_id,)
            )

            result = cursor.fetchone()
            if result is None:
                return None

            return str(result[0]).strip().lower()
        finally:
            cursor.close()
    finally:
        connection.close()


def get_schedule_status(vehicle_id):
    """
    Return Scheduled when the vehicle has an active future trip;
    otherwise return Unscheduled.

    This is a dashboard indicator, not a complete availability check
    for every possible requested time period.
    """

    connection = get_connection()
    if connection is None:
        raise RuntimeError("Could not connect to the database.")

    try:
        cursor = connection.cursor()
        try:
            cursor.execute(
                """
                SELECT COUNT(*)
                FROM dispatch_trips
                WHERE vehicle_id = %s
                  AND LOWER(trip_status) IN ('scheduled', 'dispatched')
                  AND end_time > NOW()
                """,
                (vehicle_id,)
            )

            result = cursor.fetchone()
            if result is not None and int(result[0]) > 0:
                return "Scheduled"

            return "Unscheduled"
        finally:
            cursor.close()
    finally:
        connection.close()


def has_overlapping_trip(vehicle_id, driver_id, start_time, end_time):
    """
    Check whether a vehicle or driver has an overlapping Scheduled
    or Dispatched trip.
    """

    connection = get_connection()
    if connection is None:
        raise RuntimeError("Could not connect to the database.")

    try:
        cursor = connection.cursor()
        try:
            # Check whether the vehicle is already booked.
            cursor.execute(
                """
                SELECT COUNT(*)
                FROM dispatch_trips
                WHERE vehicle_id = %s
                  AND LOWER(trip_status) IN ('scheduled', 'dispatched')
                  AND start_time < %s
                  AND end_time > %s
                """,
                (vehicle_id, end_time, start_time)
            )

            result = cursor.fetchone()
            vehicle_conflicts = int(result[0]) if result else 0
            if vehicle_conflicts > 0:
                return "vehicle"

            # Check whether the driver is already booked.
            cursor.execute(
                """
                SELECT COUNT(*)
                FROM dispatch_trips
                WHERE driver_id = %s
                  AND LOWER(trip_status) IN ('scheduled', 'dispatched')
                  AND start_time < %s
                  AND end_time > %s
                """,
                (driver_id, end_time, start_time)
            )

            result = cursor.fetchone()
            driver_conflicts = int(result[0]) if result else 0
            if driver_conflicts > 0:
                return "driver"

            return None
        finally:
            cursor.close()
    finally:
        connection.close()


# ============================================================
# DROPDOWN LOADING
# ============================================================

def populate_dropdowns():
    """Load vehicles, drivers and depots into the dropdowns."""

    global vehicle_lookup, driver_lookup, depot_lookup

    try:
        # Load depots.
        depots = get_depots() or []
        depot_lookup = {
            f"{depot['depot_id']} - {depot['depot_name']}":
                int(depot["depot_id"])
            for depot in depots
        }

        depot_values = list(depot_lookup.keys())
        depot_filter["values"] = depot_values
        depot_entry["values"] = depot_values

        # Load drivers.
        drivers = get_drivers() or []
        driver_lookup = {
            f"{driver['driver_id']} - {driver['full_name']}":
                int(driver["driver_id"])
            for driver in drivers
        }

        driver_values = list(driver_lookup.keys())
        driver_entry["values"] = driver_values
        driver_filter["values"] = driver_values

        # Load vehicles.
        vehicles = get_vehicles(None, None) or []
        vehicle_lookup = {
            f"{vehicle['vehicle_id']} - {vehicle['registration_number']}":
                int(vehicle["vehicle_id"])
            for vehicle in vehicles
        }

        vehicle_entry["values"] = list(vehicle_lookup.keys())

        show_message(
            f"Lists loaded: {len(vehicles)} vehicle(s), "
            f"{len(drivers)} driver(s), {len(depots)} depot(s).",
            "success"
        )

    except Exception as error:
        show_error_details(
            "Dropdown Loading Error",
            "Could not load the vehicle, driver and depot lists. "
            "Check the database connection and dashboard service.",
            error
        )


def get_selected_id(selection, lookup):
    """Convert a dropdown selection into a database ID."""

    selection = selection.strip()
    if not selection:
        raise ValueError(
            "Please select a vehicle, driver and origin depot."
        )

    # First, look for the exact dropdown selection.
    if selection in lookup:
        return int(lookup[selection])

    # Accept a numeric ID if one was entered manually.
    if selection.isdigit():
        return int(selection)

    raise ValueError("Please select a valid item from each dropdown.")


# ============================================================
# VEHICLE DASHBOARD
# ============================================================

def refresh_vehicles():
    """
    Reload the vehicle table.

    Red: unavailable vehicle.
    Blue: available vehicle with a future active trip.
    Grey: available vehicle without a future active trip.
    """

    global vehicle_records

    try:
        # Read the selected filters.
        depot_selection = depot_filter.get().strip()
        driver_selection = driver_filter.get().strip()

        # Convert filter selections into database IDs.
        depot_id = (
            get_selected_id(depot_selection, depot_lookup)
            if depot_selection else None
        )
        driver_id = (
            get_selected_id(driver_selection, driver_lookup)
            if driver_selection else None
        )

        # Retrieve records through the dashboard service.
        vehicle_records = get_vehicles(depot_id, driver_id) or []

        # Clear old rows before displaying new records.
        for item in vehicle_table.get_children():
            vehicle_table.delete(item)

        # Insert each vehicle.
        for vehicle in vehicle_records:
            vehicle_id = int(vehicle["vehicle_id"])
            raw_status = str(
                vehicle.get("vehicle_status", "")
            ).strip().lower()

            availability = (
                "● Available" if raw_status == "available"
                else "● Unavailable"
            )

            schedule_status = get_schedule_status(vehicle_id)
            schedule_label = (
                "● Scheduled" if schedule_status == "Scheduled"
                else "● Unscheduled"
            )

            # Unavailable takes priority over schedule status.
            if raw_status != "available":
                row_tag = "unavailable"
            elif schedule_status == "Scheduled":
                row_tag = "scheduled"
            else:
                row_tag = "unscheduled"

            capacity = float(vehicle["vehicle_capacity_kg"])

            vehicle_table.insert(
                "",
                "end",
                values=(
                    vehicle_id,
                    vehicle["registration_number"],
                    vehicle.get("vehicle_type", "Unknown"),
                    vehicle["depot_id"],
                    f"{capacity:,.2f}",
                    availability,
                    schedule_label
                ),
                tags=(row_tag,)
            )

        show_message(
            f"{len(vehicle_records)} vehicle(s) loaded successfully.",
            "success"
        )

    except ValueError as error:
        show_message(str(error), "warning")

    except Exception as error:
        show_error_details(
            "Vehicle Refresh Error",
            "Could not load vehicle records. Check the database "
            "and dashboard service.",
            error
        )


def show_all_vehicles():
    """Clear the filters and display all vehicles."""

    depot_filter.set("")
    driver_filter.set("")
    refresh_vehicles()


# ============================================================
# SCHEDULING VALIDATION
# ============================================================

def handle_schedule():
    """Validate and submit a scheduling request."""

    try:
        # 1. Validate dropdown selections.
        vehicle_id = get_selected_id(
            vehicle_entry.get(), vehicle_lookup
        )
        driver_id = get_selected_id(
            driver_entry.get(), driver_lookup
        )
        depot_id = get_selected_id(
            depot_entry.get(), depot_lookup
        )

        # 2. Validate cargo weight.
        cargo_text = weight_entry.get().strip()
        if not cargo_text:
            raise ValueError("Please enter the cargo weight in kg.")

        try:
            cargo_weight = float(cargo_text)
        except ValueError:
            raise ValueError(
                "Cargo weight must be a valid number, for example 500."
            )

        if not math.isfinite(cargo_weight) or cargo_weight <= 0:
            raise ValueError(
                "Cargo weight must be a finite number greater than zero."
            )

        # 3. Confirm that the vehicle exists and is available.
        vehicle_status = get_vehicle_status(vehicle_id)
        if vehicle_status is None:
            raise ValueError(
                "The selected vehicle does not exist in the database."
            )
        if vehicle_status != "available":
            raise ValueError(
                "This vehicle is marked unavailable. Choose a vehicle "
                "whose status is Available."
            )

        # 4. Check vehicle cargo capacity.
        capacity = get_vehicle_capacity(vehicle_id)
        if capacity is None:
            raise ValueError(
                "The selected vehicle's capacity could not be found."
            )
        if not math.isfinite(capacity) or capacity <= 0:
            raise ValueError(
                "The selected vehicle has an invalid cargo capacity."
            )
        if cargo_weight > capacity:
            raise ValueError(
                f"Cargo weight ({cargo_weight:g} kg) exceeds "
                f"vehicle capacity ({capacity:g} kg)."
            )

        # 5. Validate the departure and arrival times.
        start_text = start_entry.get().strip()
        end_text = end_entry.get().strip()
        if not start_text or not end_text:
            raise ValueError(
                "Please enter both departure and arrival dates and times."
            )

        try:
            start_time = datetime.strptime(
                start_text, "%Y-%m-%d %H:%M"
            )
            end_time = datetime.strptime(
                end_text, "%Y-%m-%d %H:%M"
            )
        except ValueError:
            raise ValueError(
                "Use the date format YYYY-MM-DD HH:MM, "
                "for example 2026-10-20 08:00."
            )

        if end_time <= start_time:
            raise ValueError(
                "Arrival date and time must be later than departure."
            )
        if start_time < datetime.now():
            raise ValueError(
                "Departure cannot be in the past. Choose a future time."
            )

        # 6. Check for vehicle and driver schedule conflicts.
        show_message(
            "Checking vehicle and driver availability...", "info"
        )

        conflict = has_overlapping_trip(
            vehicle_id, driver_id, start_time, end_time
        )
        if conflict == "vehicle":
            raise ValueError(
                "This vehicle already has a scheduled or dispatched "
                "trip that overlaps the requested time."
            )
        if conflict == "driver":
            raise ValueError(
                "This driver already has a scheduled or dispatched "
                "trip that overlaps the requested time."
            )

        # 7. Save the trip using dispatch_service.py.
        show_message(
            "Validation passed. Saving the trip to the database...",
            "info"
        )

        # Use the configured dispatcher ID. It must exist and be active
        # in the users table. Replace this with the logged-in user's ID
        # when login integration is available.
        trip_id = schedule_trip(
            vehicle_id=vehicle_id,
            driver_id=driver_id,
            origin_depot_id=depot_id,
            start_time=start_time,
            end_time=end_time,
            dispatcher_user_id=DISPATCHER_USER_ID,
            cargo_weight=cargo_weight
        )

        # Do not claim success unless the service returned a trip ID.
        if trip_id is None:
            show_message(
                "The service returned no trip ID. Check the database "
                "and dispatch_service.py before trying again.",
                "error"
            )
            messagebox.showwarning(
                "Trip Not Confirmed",
                "The scheduling service returned no trip ID.\n\n"
                "Check dispatch_service.py and the dispatch_trips table "
                "before retrying, to avoid duplicate trips.",
                parent=root
            )
            return

        # 8. Report success after the service has committed.
        show_message(
            f"Trip {trip_id} scheduled successfully.", "success"
        )
        messagebox.showinfo(
            "Trip Scheduled",
            f"Trip {trip_id} was scheduled successfully.",
            parent=root
        )

        # Refresh the dashboard.
        refresh_vehicles()

    except ValueError as error:
        show_message(str(error), "warning")
        messagebox.showwarning(
            "Check Your Entries",
            str(error),
            parent=root
        )

    except Exception as error:
        show_error_details(
            "Scheduling Error",
            "The trip could not be confirmed. Read the technical "
            "details in this popup and in the terminal.",
            error
        )


# ============================================================
# MANIFEST PREVIEW
# ============================================================

def handle_manifest():
    """Show the consignments assigned to a trip and enforce capacity."""
    try:
        trip_text = manifest_trip_entry.get().strip()
        if not trip_text.isdigit() or int(trip_text) <= 0:
            raise ValueError("Enter a valid positive Trip ID from the dispatch trips table.")

        trip_id = int(trip_text)
        manifest = get_manifest_data(trip_id)
        if manifest is None:
            raise ValueError(f"Trip {trip_id} was not found.")

        # The service rechecks capacity against current database values.
        capacity_result = validate_manifest_capacity(trip_id)
        total_weight = capacity_result["total_weight"]
        capacity = capacity_result["capacity"]
        if total_weight > capacity:
            show_message(
                f"Manifest blocked: {total_weight:,.2f} kg exceeds vehicle capacity of {capacity:,.2f} kg.",
                "error"
            )
            messagebox.showerror(
                "Manifest Blocked",
                f"Trip {trip_id} cannot be dispatched.\n\n"
                f"Consignment total: {total_weight:,.2f} kg\n"
                f"Vehicle capacity: {capacity:,.2f} kg\n\n"
                "Remove or reassign consignments until the total is within capacity.",
                parent=root
            )
            return

        # Open a separate preview window; no database status is changed here.
        window = tk.Toplevel(root)
        window.title(f"Manifest Preview - Trip {trip_id}")
        window.geometry("900x500")
        window.configure(bg=BG)

        tk.Label(
            window, text=f"TRIP {trip_id} — MANIFEST PREVIEW",
            font=("Arial", 16, "bold"), bg=NAVY, fg=WHITE, padx=16, pady=12
        ).pack(fill="x")

        summary = (
            f"Vehicle: {manifest['registration_number']}    |    "
            f"Status: {manifest['trip_status']}    |    "
            f"Total cargo: {total_weight:,.2f} kg / {capacity:,.2f} kg"
        )
        tk.Label(window, text=summary, font=("Arial", 10, "bold"), bg=BG, fg=NAVY, pady=10).pack()

        frame = tk.Frame(window, bg=BG, padx=12, pady=8)
        frame.pack(fill="both", expand=True)
        cols = ("tracking", "recipient", "address", "weight", "status")
        table = ttk.Treeview(frame, columns=cols, show="headings")
        headings = {
            "tracking": "Tracking Number", "recipient": "Recipient",
            "address": "Delivery Address", "weight": "Weight (kg)", "status": "Status"
        }
        widths = {"tracking": 150, "recipient": 160, "address": 300, "weight": 100, "status": 120}
        for col in cols:
            table.heading(col, text=headings[col])
            table.column(col, width=widths[col], anchor="w")
        for row in manifest["consignments"]:
            table.insert("", "end", values=(
                row["tracking_number"], row["recipient_name"], row["delivery_address"],
                f"{float(row['consignment_weight_kg']):,.2f}", row["status_name"]
            ))
        table.pack(fill="both", expand=True)

        if not manifest["consignments"]:
            show_message(f"Trip {trip_id} has no consignments assigned yet.", "warning")
        else:
            show_message(f"Manifest preview ready for Trip {trip_id}; capacity check passed.", "success")

    except ValueError as error:
        show_message(str(error), "warning")
        messagebox.showwarning("Manifest Check", str(error), parent=root)
    except Exception as error:
        show_error_details(
            "Manifest Error",
            "The manifest could not be loaded. Check the database connection and table structure.",
            error
        )


# ============================================================
# USER INTERFACE: HEADER
# ============================================================

header = tk.Frame(root, bg=NAVY, padx=22, pady=14)
header.pack(fill="x")

# Left side: dashboard title and company name.
header_left = tk.Frame(header, bg=NAVY)
header_left.pack(side="left", fill="x", expand=True)

tk.Label(
    header_left, text="EFD-CTS OPERATIONS DASHBOARD",
    font=("Arial", 19, "bold"), bg=NAVY, fg=WHITE
).pack(anchor="w")

tk.Label(
    header_left, text="GlobalTech Logistics International",
    font=("Arial", 10), bg=NAVY, fg="#DBEAFE"
).pack(anchor="w", pady=(4, 0))

# Right side: live digital date and time, refreshed every second.
clock_frame = tk.Frame(header, bg=NAVY)
clock_frame.pack(side="right", padx=(18, 0), anchor="e")

tk.Label(
    clock_frame, text="SYSTEM DATE & TIME",
    font=("Arial", 8, "bold"), bg=NAVY, fg="#BFDBFE"
).pack(anchor="e")

clock_label = tk.Label(
    clock_frame, text="", font=("Consolas", 16, "bold"),
    bg=NAVY, fg="#FFFFFF"
)
clock_label.pack(anchor="e", pady=(3, 0))

def update_digital_clock():
    """Update the header clock without blocking Tkinter."""
    now = datetime.now()
    clock_label.config(text=now.strftime("%d %b %Y  |  %H:%M:%S"))
    root.after(1000, update_digital_clock)

update_digital_clock()


# ============================================================
# USER INTERFACE: FILTERS
# ============================================================

filter_frame = tk.LabelFrame(
    root,
    text="Vehicle Filters",
    padx=12,
    pady=10,
    bg=BG
)
filter_frame.pack(fill="x", padx=16, pady=10)

tk.Label(filter_frame, text="Depot:", bg=BG).grid(
    row=0, column=0, padx=5, pady=5, sticky="w"
)

depot_filter = ttk.Combobox(
    filter_frame, width=20, state="readonly"
)
depot_filter.grid(row=0, column=1, padx=5, pady=5)

tk.Label(filter_frame, text="Driver:", bg=BG).grid(
    row=0, column=2, padx=5, pady=5, sticky="w"
)

driver_filter = ttk.Combobox(
    filter_frame, width=22, state="readonly"
)
driver_filter.grid(row=0, column=3, padx=5, pady=5)

ttk.Button(
    filter_frame, text="Apply Filters", command=refresh_vehicles
).grid(row=0, column=4, padx=8, pady=5)

ttk.Button(
    filter_frame, text="Show All", command=show_all_vehicles
).grid(row=0, column=5, padx=5, pady=5)


# ============================================================
# USER INTERFACE: VEHICLE TABLE
# ============================================================

table_frame = tk.LabelFrame(
    root,
    text="Vehicle Records",
    padx=10,
    pady=10,
    bg=BG
)
table_frame.pack(fill="both", expand=True, padx=16, pady=5)

columns = (
    "vehicle_id",
    "registration",
    "vehicle_type",
    "depot_id",
    "capacity",
    "availability",
    "schedule_status"
)

vehicle_table = ttk.Treeview(
    table_frame,
    columns=columns,
    show="headings",
    height=9
)

# Define the column headings.
vehicle_table.heading("vehicle_id", text="Vehicle ID")
vehicle_table.heading("registration", text="Registration")
vehicle_table.heading("vehicle_type", text="Vehicle Type")
vehicle_table.heading("depot_id", text="Depot ID")
vehicle_table.heading("capacity", text="Capacity (kg)")
vehicle_table.heading("availability", text="Availability")
vehicle_table.heading("schedule_status", text="Schedule Status")

# Set the column widths.
vehicle_table.column("vehicle_id", width=80, anchor="center")
vehicle_table.column("registration", width=130, anchor="center")
vehicle_table.column("vehicle_type", width=110, anchor="center")
vehicle_table.column("depot_id", width=80, anchor="center")
vehicle_table.column("capacity", width=115, anchor="center")
vehicle_table.column("availability", width=135, anchor="center")
vehicle_table.column("schedule_status", width=145, anchor="center")

# Configure row colours.
vehicle_table.tag_configure(
    "unavailable", background=RED_BG, foreground=RED_FG
)
vehicle_table.tag_configure(
    "scheduled", background=BLUE_BG, foreground=BLUE_FG
)
vehicle_table.tag_configure(
    "unscheduled", background=GREY_BG, foreground=GREY_FG
)

vehicle_table.pack(fill="both", expand=True)

# Explain the status colours.
legend_frame = tk.Frame(table_frame, bg=BG)
legend_frame.pack(fill="x", pady=(8, 0))

tk.Label(
    legend_frame,
    text="● Available",
    bg=BG,
    fg=GREEN_FG,
    font=("Arial", 9, "bold")
).pack(side="left", padx=8)

tk.Label(
    legend_frame,
    text="● Unavailable",
    bg=BG,
    fg=RED_FG,
    font=("Arial", 9, "bold")
).pack(side="left", padx=8)

tk.Label(
    legend_frame,
    text="● Scheduled",
    bg=BG,
    fg=BLUE_FG,
    font=("Arial", 9, "bold")
).pack(side="left", padx=8)

tk.Label(
    legend_frame,
    text="● Unscheduled",
    bg=BG,
    fg=GREY_FG,
    font=("Arial", 9, "bold")
).pack(side="left", padx=8)


# ============================================================
# USER INTERFACE: SCHEDULING FORM
# ============================================================

form = tk.LabelFrame(
    root,
    text="Schedule a Vehicle",
    padx=12,
    pady=10,
    bg=BG
)
form.pack(fill="x", padx=16, pady=10)


def add_combobox_field(label_text, row, column):
    """Create a label and dropdown field."""

    tk.Label(form, text=label_text, bg=BG).grid(
        row=row,
        column=column * 2,
        sticky="w",
        padx=5,
        pady=5
    )

    combo = ttk.Combobox(form, width=23, state="readonly")
    combo.grid(
        row=row,
        column=column * 2 + 1,
        padx=5,
        pady=5
    )
    return combo


def add_entry_field(label_text, row, column):
    """Create a label and text entry field."""

    tk.Label(form, text=label_text, bg=BG).grid(
        row=row,
        column=column * 2,
        sticky="w",
        padx=5,
        pady=5
    )

    entry = tk.Entry(form, width=25)
    entry.grid(
        row=row,
        column=column * 2 + 1,
        padx=5,
        pady=5
    )
    return entry


# Create dropdown fields.
vehicle_entry = add_combobox_field("Vehicle:", 0, 0)
driver_entry = add_combobox_field("Driver:", 0, 1)
depot_entry = add_combobox_field("Origin Depot:", 0, 2)

# Create cargo and time fields.
weight_entry = add_entry_field("Cargo Weight (kg):", 1, 0)
start_entry = add_entry_field("Departure:", 1, 1)
end_entry = add_entry_field("Arrival:", 1, 2)

# Set example dates for testing.
# Update these if the dates are no longer in the future.
start_entry.insert(0, "2026-10-20 08:00")
end_entry.insert(0, "2026-10-20 12:00")

# Show the required date format.
tk.Label(
    form,
    text="Date format: YYYY-MM-DD HH:MM",
    bg=BG,
    fg="#64748B",
    font=("Arial", 9)
).grid(
    row=2,
    column=0,
    columnspan=4,
    sticky="w",
    padx=5,
    pady=3
)

# Create the scheduling button.
ttk.Button(
    form,
    text="Schedule Trip",
    command=handle_schedule
).grid(
    row=2,
    column=4,
    columnspan=2,
    padx=5,
    pady=8
)

# Manifest tools use an existing trip ID from dispatch_trips.
tk.Label(form, text="Manifest Trip ID:", bg=BG).grid(
    row=3, column=0, sticky="w", padx=5, pady=5
)
manifest_trip_entry = tk.Entry(form, width=25)
manifest_trip_entry.grid(row=3, column=1, padx=5, pady=5, sticky="w")

ttk.Button(
    form, text="Generate Manifest Preview", command=handle_manifest
).grid(row=3, column=2, columnspan=2, padx=5, pady=8, sticky="w")


# ============================================================
# USER INTERFACE: MESSAGE BANNER
# ============================================================

message_label = tk.Label(
    root,
    text="Loading dashboard...",
    font=("Arial", 10, "bold"),
    bg=BG,
    fg="#1D4ED8",
    wraplength=1000,
    pady=8
)
message_label.pack(fill="x", padx=16, pady=(0, 10))


# ============================================================
# START THE APPLICATION
# ============================================================

# Load the database dropdowns.
populate_dropdowns()

# Load the initial vehicle records.
refresh_vehicles()

# Start Tkinter's event loop.
root.mainloop()
