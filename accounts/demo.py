"""
The demo accounts created by `python manage.py seed_demo`.

In demo mode (settings.DEMO_MODE, on while DEBUG is on) the sign-in page and the account menu
let you switch between these accounts with one click, so a presentation can show every role.
Never turn demo mode on for a real deployment.
"""

DEMO_PASSWORD = "Antarctica@2026"

DEMO_USERS = [
    # username, first name, last name, role (Group name), station code
    ("hq_admin", "Anita", "Rao", "Administrator", None),
    ("maitri_leader", "Rajesh", "Kumar", "Station Leader", "MAI"),
    ("bharati_leader", "Sunita", "Nair", "Station Leader", "BHA"),
    ("maitri_operator", "Priya", "Sharma", "Operator", "MAI"),
    ("bharati_operator", "Vikram", "Singh", "Operator", "BHA"),
]

DEMO_USERNAMES = [row[0] for row in DEMO_USERS]
