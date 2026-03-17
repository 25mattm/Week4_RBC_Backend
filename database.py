from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from dotenv import load_dotenv
import os

load_dotenv()

DATABASE_URL = (
    f"mysql+pymysql://{os.getenv('DB_USER')}:{os.getenv('DB_PASSWORD')}"
    f"@{os.getenv('DB_HOST', 'localhost')}:{os.getenv('DB_PORT', '3306')}"
    f"/{os.getenv('DB_NAME', 'rbc_banking_week3')}"
)

engine = create_engine(
    DATABASE_URL,
    pool_size=10,          # Number of persistent connections kept in the pool
    max_overflow=20,       # Extra connections allowed beyond pool_size under load
    pool_pre_ping=True,    # Test each connection before use to detect stale ones
    pool_recycle=3600,     # Recycle connections after 1 hour to avoid timeouts
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
