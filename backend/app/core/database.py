from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from backend.app.core.config import settings
# Create SQLAlchemy database engine
engine: Engine = create_engine(
    settings.DATABASE_URL.get_secret_value(),
    pool_pre_ping=True,
    pool_size=settings.DB_POOL_SIZE,
    max_overflow=settings.DB_MAX_OVERFLOW,
    pool_timeout=settings.DB_POOL_TIMEOUT,
    pool_recycle=settings.DB_POOL_RECYCLE,
    connect_args={
        "connect_timeout": 5
    },
)
def check_database_connection() -> dict:
    """Check PostgreSQL and PostGIS connectivity."""
    with engine.connect() as connection:
        database_version = connection.execute(
            text("SELECT version()")
        ).scalar_one()
        postgis_version = connection.execute(
            text("SELECT PostGIS_Full_Version()")
        ).scalar_one()
        return {
            "database": "connected",
            "postgresql_version": database_version,
            "postgis_version": postgis_version,
       }
