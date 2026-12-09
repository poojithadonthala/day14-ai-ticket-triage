"""Insert deterministic synthetic demo data. Safe to rerun."""
from sqlalchemy import select

from app.database import SessionLocal
from app.models import Comment, Ticket, TicketPriority, TicketStatus, User


def main():
    with SessionLocal() as db:
        users = [
            ("Alex Example", "alex@example.test"),
            ("Sam Sample", "sam@example.test"),
            ("Taylor Demo", "taylor@example.test"),
        ]
        for name, email in users:
            if db.scalar(select(User).where(User.email == email)) is None:
                db.add(User(name=name, email=email))
        db.commit()

        user_by_email = {
            user.email: user
            for user in db.scalars(select(User).where(User.email.in_([u[1] for u in users]))).all()
        }
        examples = [
            ("Printer offline", "The shared printer is unavailable.", TicketStatus.OPEN, TicketPriority.HIGH, "alex@example.test"),
            ("VPN access request", "Requesting access to the company VPN.", TicketStatus.IN_PROGRESS, TicketPriority.MEDIUM, "sam@example.test"),
            ("Update profile details", "Profile details need correction.", TicketStatus.CLOSED, TicketPriority.LOW, "taylor@example.test"),
            ("Email sync issue", "Mail client is not synchronizing.", TicketStatus.OPEN, TicketPriority.MEDIUM, "alex@example.test"),
            ("Laptop setup", "New laptop setup assistance.", TicketStatus.IN_PROGRESS, TicketPriority.HIGH, "sam@example.test"),
        ]
        for title, description, status, priority, email in examples:
            exists = db.scalar(select(Ticket).where(Ticket.title == title))
            if exists is None:
                ticket = Ticket(
                    title=title,
                    description=description,
                    status=status,
                    priority=priority,
                    user_id=user_by_email[email].id,
                )
                db.add(ticket)
                db.flush()
                db.add(Comment(
                    content="Synthetic sample comment for demonstration.",
                    ticket_id=ticket.id,
                    user_id=user_by_email[email].id,
                ))
        db.commit()
    print("Synthetic demo data is ready.")


if __name__ == "__main__":
    main()
