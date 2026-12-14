import os
from pathlib import Path

import chromadb
from fastapi import APIRouter, Depends, HTTPException, Query
from google import genai
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.models import Ticket, TicketStatus, User

router = APIRouter(prefix="/similar-tickets", tags=["Similar Tickets"])

client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
chroma = chromadb.PersistentClient(
    path=str(Path(__file__).resolve().parent.parent / "data" / "chroma")
)
collection = chroma.get_or_create_collection(
    name="resolved_tickets",
    metadata={"hnsw:space": "cosine"},
)


def embed(text: str) -> list[float]:
    response = client.models.embed_content(
        model="gemini-embedding-001",
        contents=text,
    )
    return response.embeddings[0].values


@router.get("")
def find_similar_tickets(
    title: str = Query(..., min_length=3, max_length=160),
    description: str = Query("", max_length=5000),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise HTTPException(status_code=503, detail="Embedding service is not configured.")

    tickets = db.query(Ticket).filter(
        Ticket.user_id == current_user.id,
        Ticket.status == TicketStatus.CLOSED,
    ).all()

    prefix = f"user-{current_user.id}-ticket-"
    existing = collection.get(
        where={"user_id": str(current_user.id)},
        include=["documents"],
    )
    existing_docs = dict(zip(existing["ids"], existing["documents"], strict=False))

    active_ids = set()

    for ticket in tickets:
        ticket_id = f"{prefix}{ticket.id}"
        active_ids.add(ticket_id)
        document = (
            f"Title: {ticket.title}\n"
            f"Description: {ticket.description}\n"
            f"Category: {ticket.category}"
        )

        if existing_docs.get(ticket_id) != document:
            collection.upsert(
                ids=[ticket_id],
                embeddings=[embed(document)],
                documents=[document],
                metadatas=[{
                    "user_id": str(current_user.id),
                    "ticket_id": ticket.id,
                    "title": ticket.title,
                    "category": ticket.category,
                    "status": "Closed",
                }],
            )

    stale_ids = set(existing["ids"]) - active_ids
    if stale_ids:
        collection.delete(ids=list(stale_ids))

    if not tickets:
        return {"suggestions": []}

    query_embedding = embed(f"Title: {title}\nDescription: {description}")

    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=min(3, len(tickets)),
        where={"user_id": str(current_user.id)},
        include=["metadatas", "distances"],
    )

    suggestions = []
    for metadata, distance in zip(
        results["metadatas"][0],
        results["distances"][0],
        strict=False,
    ):
        suggestions.append({
            "id": metadata["ticket_id"],
            "title": metadata["title"],
            "category": metadata["category"],
            "similarity_score": round(max(0.0, 1.0 - distance), 4),
        })

    return {"suggestions": suggestions}
