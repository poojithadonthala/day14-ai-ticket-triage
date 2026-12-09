from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models import TicketPriority, TicketStatus


PASSWORD_MIN_LENGTH = 12
PASSWORD_MAX_LENGTH = 128

# A small, dependency-free denylist. This is not a substitute for a full
# breached-password corpus, but it blocks the most predictable lab passwords.
COMMON_PASSWORDS = {
    "123456789012",
    "1234567890123",
    "1qaz2wsx3edc",
    "abc123456789",
    "admin123456",
    "changeme1234",
    "iloveyou1234",
    "letmein12345",
    "password1234",
    "password12345",
    "passwordpassword",
    "qwerty123456",
    "qwertyuiop12",
    "qwertyuiop123",
    "qwertyuiopasd",
    "trustno1trustno1",
    "welcome12345",
}


class UserCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: str = Field(
        min_length=3,
        max_length=255,
        pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$",
    )
    password: str = Field(min_length=PASSWORD_MIN_LENGTH, max_length=PASSWORD_MAX_LENGTH)

    @field_validator("password")
    @classmethod
    def password_must_not_be_common(cls, value: str) -> str:
        if value.strip().lower() in COMMON_PASSWORDS:
            raise ValueError("Password is too common. Choose a less predictable password.")
        return value


class UserRead(BaseModel):
    id: int
    name: str
    email: str

    model_config = ConfigDict(from_attributes=True)


class TicketCreate(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    description: str = Field(default="", max_length=5000)
    category: str = Field(default="Other", max_length=50)
    status: TicketStatus = TicketStatus.OPEN
    priority: TicketPriority = TicketPriority.MEDIUM


class TicketReplace(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    description: str = Field(default="", max_length=5000)
    category: str = Field(default="Other", max_length=50)
    status: TicketStatus
    priority: TicketPriority


class TicketPatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=5000)
    category: str | None = Field(default=None, max_length=50)
    status: TicketStatus | None = None
    priority: TicketPriority | None = None


class TicketRead(BaseModel):
    id: int
    title: str
    description: str
    category: str
    status: TicketStatus
    priority: TicketPriority
    user_id: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class CommentCreate(BaseModel):
    content: str = Field(min_length=1, max_length=5000)


class CommentRead(BaseModel):
    id: int
    content: str
    ticket_id: int
    user_id: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)