import os

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./tickets.db")

if not DATABASE_URL.startswith("sqlite:///"):
    raise RuntimeError("This async demo currently expects SQLite.")

ASYNC_DATABASE_URL = DATABASE_URL.replace(
    "sqlite:///", "sqlite+aiosqlite:///", 1
)

async_engine = create_async_engine(
    ASYNC_DATABASE_URL,
    connect_args={"timeout": 30},
)

AsyncSessionLocal = async_sessionmaker(
    bind=async_engine,
    expire_on_commit=False,
)
