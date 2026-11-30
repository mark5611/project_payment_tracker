import os
from collections.abc import Iterator
from pathlib import Path

from sqlmodel import Session, create_engine

# PAYMENTTRACKER_DB lets tests point at a separate database file
DB_PATH = Path(os.environ.get("PAYMENTTRACKER_DB", Path(__file__).resolve().parent.parent / "paymenttracker.db"))
DATABASE_URL = f"sqlite:///{DB_PATH}"

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})


def get_session() -> Iterator[Session]:
    with Session(engine) as session:
        yield session
