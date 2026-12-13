from app.database import SessionLocal
from app.models import User, Ticket, TicketStatus, TicketPriority

samples = [
    ("Email login failure", "User cannot sign in because the email login returns invalid credentials.", "Access"),
    ("Password reset link expired", "Password reset link expires before the user can complete the reset.", "Access"),
    ("Application crashes on startup", "Desktop application closes unexpectedly immediately after launch.", "Software"),
    ("Slow dashboard loading", "Dashboard takes too long to load reports and summary widgets.", "Performance"),
    ("Printer connection problem", "Office printer is not detected by the workstation.", "Hardware"),
    ("VPN connection failure", "Remote employee cannot connect to the company VPN.", "Network"),
    ("WiFi disconnects frequently", "Workstation repeatedly loses wireless network connectivity.", "Network"),
    ("Unable to upload documents", "Document upload fails with a server error.", "Software"),
    ("Database connection timeout", "Application reports a database connection timeout during requests.", "Database"),
    ("Account locked after attempts", "User account becomes locked after several unsuccessful login attempts.", "Access"),
]

db = SessionLocal()
try:
    user = db.query(User).order_by(User.id).first()
    if not user:
        raise RuntimeError("No user exists. Register a test user first.")

    created = 0
    for title, description, category in samples:
        demo_title = f"[DEMO-SIM] {title}"
        exists = db.query(Ticket).filter(
            Ticket.user_id == user.id,
            Ticket.title == demo_title,
        ).first()
        if exists:
            continue

        db.add(Ticket(
            title=demo_title,
            description=description,
            category=category,
            status=TicketStatus.CLOSED,
            priority=TicketPriority.MEDIUM,
            user_id=user.id,
        ))
        created += 1

    db.commit()
    print(f"Demo tickets created: {created}")
    print(f"Demo ticket owner: {user.email}")
    print("Total resolved tickets:", db.query(Ticket).filter(
        Ticket.user_id == user.id,
        Ticket.status == TicketStatus.CLOSED,
    ).count())
finally:
    db.close()
