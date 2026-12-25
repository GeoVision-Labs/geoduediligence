from collections.abc import Generator

from sqlalchemy.orm import Session, sessionmaker

from backend.app.core.database import engine

SessionLocal = sessionmaker(
    bind=engine,
    class_=Session,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,
)


def get_db() -> Generator[Session, None, None]:
    """Provide a database session to FastAPI endpoints."""

    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()
