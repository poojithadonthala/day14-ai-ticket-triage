import json
import os
from typing import Literal

import httpx
from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.async_tickets import router as async_tickets_router
from app.auth import (
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)
from app.database import get_db
from app.errors import ConflictError, ResourceNotFound, install_error_handlers
from app.models import Comment, Ticket, TicketPriority, TicketStatus, User, UserRole
from app.observability import configure_logging, configure_tracing
from app.rate_limit import login_rate_limiter
from app.schemas import (
    CommentCreate,
    CommentRead,
    TicketCreate,
    TicketPatch,
    TicketRead,
    TicketReplace,
    UserCreate,
    UserRead,
)
from app.similar_tickets import router as similar_tickets_router
from app.triage import router as triage_router

configure_logging()

app = FastAPI(
    title="Ticket Management API",
    version="1.1.0",
    description="Ticket API with registration, JWT authentication and ownership authorization.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

install_error_handlers(app)
configure_tracing(app)


@app.get("/health", tags=["system"])
def health():
    return {"status": "healthy"}


# Registration is available through both paths.
@app.post("/users", response_model=UserRead, status_code=201, tags=["users"])
@app.post("/register", response_model=UserRead, status_code=201, tags=["users"])
def register_user(payload: UserCreate, db: Session = Depends(get_db)):
    user = User(
        name=payload.name,
        email=payload.email.lower(),
        password_hash=hash_password(payload.password),
        role=UserRole.EMPLOYEE,
    )
    db.add(user)

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("A user with this email already exists.") from exc

    db.refresh(user)
    return user


@app.get("/users", response_model=list[UserRead], tags=["users"])
def list_users(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    # Kept public for the existing Day11 user dropdown. Do not add
    # authentication here without updating that frontend integration.
    return db.scalars(
        select(User).order_by(User.id).offset(skip).limit(limit)
    ).all()


@app.post("/token", tags=["authentication"])
def login(
    request: Request,
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    login_rate_limiter.check(request, form_data.username)

    # OAuth2 form uses "username"; this API uses email as username.
    user = db.scalar(
        select(User).where(User.email == form_data.username.lower())
    )

    if (
        user is None
        or user.password_hash is None
        or not verify_password(form_data.password, user.password_hash)
    ):
        login_rate_limiter.record_failure(request, form_data.username)
        raise HTTPException(
            status_code=401,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    login_rate_limiter.reset_email(form_data.username)
    token = create_access_token(user.id)

    return {
        "access_token": token,
        "token_type": "bearer",
    }


def get_accessible_ticket(
    ticket_id: int,
    current_user: User,
    db: Session,
) -> Ticket:
    ticket = db.get(Ticket, ticket_id)

    if ticket is None:
        raise ResourceNotFound("Ticket", ticket_id)

    if current_user.role != UserRole.AGENT and ticket.user_id != current_user.id:
        raise HTTPException(
            status_code=403,
            detail="You do not have permission to access this ticket.",
        )

    return ticket


@app.post(
    "/tickets",
    response_model=TicketRead,
    status_code=201,
    tags=["tickets"],
)
def create_ticket(
    payload: TicketCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ticket = Ticket(
        **payload.model_dump(),
        user_id=current_user.id,
    )
    db.add(ticket)
    db.commit()
    db.refresh(ticket)
    return ticket


@app.get("/tickets", response_model=list[TicketRead], tags=["tickets"])
def list_tickets(
    skip: int = Query(0, ge=0, description="Number of records to skip"),
    limit: int = Query(20, ge=1, le=100, description="Maximum records to return"),
    status: TicketStatus | None = Query(None),
    priority: TicketPriority | None = Query(None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    statement = select(Ticket)

    if current_user.role != UserRole.AGENT:
        statement = statement.where(Ticket.user_id == current_user.id)

    if status is not None:
        statement = statement.where(Ticket.status == status)

    if priority is not None:
        statement = statement.where(Ticket.priority == priority)

    statement = statement.order_by(Ticket.id).offset(skip).limit(limit)
    return db.scalars(statement).all()


@app.get("/tickets/{ticket_id}", response_model=TicketRead, tags=["tickets"])
def get_ticket(
    ticket_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return get_accessible_ticket(ticket_id, current_user, db)


@app.put("/tickets/{ticket_id}", response_model=TicketRead, tags=["tickets"])
def replace_ticket(
    ticket_id: int,
    payload: TicketReplace,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ticket = get_accessible_ticket(ticket_id, current_user, db)

    for key, value in payload.model_dump().items():
        setattr(ticket, key, value)

    db.commit()
    db.refresh(ticket)
    return ticket


@app.patch("/tickets/{ticket_id}", response_model=TicketRead, tags=["tickets"])
def patch_ticket(
    ticket_id: int,
    payload: TicketPatch,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ticket = get_accessible_ticket(ticket_id, current_user, db)

    changes = payload.model_dump(exclude_unset=True)

    if not changes:
        raise ConflictError("At least one field must be provided for a partial update.")

    for key, value in changes.items():
        if value is None:
            raise ConflictError(f"{key} cannot be null.")
        setattr(ticket, key, value)

    db.commit()
    db.refresh(ticket)
    return ticket


@app.delete("/tickets/{ticket_id}", status_code=204, tags=["tickets"])
def delete_ticket(
    ticket_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ticket = get_accessible_ticket(ticket_id, current_user, db)
    db.delete(ticket)
    db.commit()
    return Response(status_code=204)


@app.post(
    "/tickets/{ticket_id}/comments",
    response_model=CommentRead,
    status_code=201,
    tags=["comments"],
)
def create_comment(
    ticket_id: int,
    payload: CommentCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_accessible_ticket(ticket_id, current_user, db)

    comment = Comment(
        ticket_id=ticket_id,
        user_id=current_user.id,
        content=payload.content,
    )
    db.add(comment)
    db.commit()
    db.refresh(comment)
    return comment


@app.get(
    "/tickets/{ticket_id}/comments",
    response_model=list[CommentRead],
    tags=["comments"],
)
def list_comments(
    ticket_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_accessible_ticket(ticket_id, current_user, db)

    statement = (
        select(Comment)
        .where(Comment.ticket_id == ticket_id)
        .order_by(Comment.id)
    )
    return db.scalars(statement).all()


# Day 14 FastAPI streaming chat endpoint
class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class ChatRequest(BaseModel):
    messages: list[ChatMessage]


@app.post("/chat", tags=["AI"])
async def chat(
    payload: ChatRequest,
    current_user: User = Depends(get_current_user),
):
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise HTTPException(
            status_code=500,
            detail="GROQ_API_KEY is not configured on the backend.",
        )

    client = httpx.AsyncClient(timeout=60.0)

    request = client.build_request(
        "POST",
        "https://api.groq.com/openai/v1/chat/completions",
        headers={"Authorization": f"Bearer {api_key}"},
        json={
            "model": "openai/gpt-oss-120b",
            "stream": True,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "You are a helpful employee IT support assistant. "
                        "Explain technical issues clearly and suggest practical "
                        "troubleshooting steps."
                    ),
                },
                *[
                    {"role": message.role, "content": message.content}
                    for message in payload.messages
                ],
            ],
        },
    )

    try:
        response = await client.send(request, stream=True)
    except httpx.HTTPError as exc:
        await client.aclose()
        raise HTTPException(
            status_code=502,
            detail="Unable to connect to the AI provider.",
        ) from exc

    if response.status_code != 200:
        await response.aread()
        await response.aclose()
        await client.aclose()
        raise HTTPException(
            status_code=502,
            detail="The AI provider returned an error.",
        )

    async def stream_response():
        try:
            async for line in response.aiter_lines():
                if not line.startswith("data:"):
                    continue

                data = line[5:].strip()
                if data == "[DONE]":
                    break

                try:
                    event = json.loads(data)
                    content = event["choices"][0]["delta"].get("content")
                    if content:
                        yield content
                except (ValueError, KeyError, IndexError, TypeError):
                    continue
        finally:
            await response.aclose()
            await client.aclose()

    return StreamingResponse(
        stream_response(),
        media_type="text/plain",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


app.include_router(triage_router)
app.include_router(async_tickets_router)
app.include_router(similar_tickets_router)

