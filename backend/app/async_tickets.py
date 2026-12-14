from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.async_database import AsyncSessionLocal
from app.auth import get_current_user
from app.database import get_db
from app.models import Ticket, User

router = APIRouter(prefix="/async/tickets", tags=["Async Tickets"])


@router.get("/sync-summary")
def sync_ticket_summary(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    result = db.execute(
        select(Ticket.status, func.count(Ticket.id))
        .where(Ticket.user_id == current_user.id)
        .group_by(Ticket.status)
    )

    counts = {
        status.value: count
        for status, count in result.all()
    }

    return {
        "total": sum(counts.values()),
        "by_status": counts,
        "operation": "sync",
    }


@router.get("/summary")
async def async_ticket_summary(
    current_user: User = Depends(get_current_user),
):
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(Ticket.status, func.count(Ticket.id))
            .where(Ticket.user_id == current_user.id)
            .group_by(Ticket.status)
        )

        counts = {
            status.value: count
            for status, count in result.all()
        }

    return {
        "total": sum(counts.values()),
        "by_status": counts,
        "operation": "async",
    }
