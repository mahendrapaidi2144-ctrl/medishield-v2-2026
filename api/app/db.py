"""Database layer. PostgreSQL in Docker Compose and Kubernetes, SQLite for unit tests."""
from datetime import date, datetime, timezone

from sqlalchemy import (Date, DateTime, Float, Integer, String, Text, create_engine,
                        select)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

from .config import settings

connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
engine = create_engine(settings.database_url, pool_pre_ping=True, connect_args=connect_args)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


def utcnow():
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class Policy(Base):
    __tablename__ = "policies"
    policy_number: Mapped[str] = mapped_column(String(20), primary_key=True)
    holder_name: Mapped[str] = mapped_column(String(120))
    plan: Mapped[str] = mapped_column(String(40))
    status: Mapped[str] = mapped_column(String(10))  # ACTIVE | LAPSED
    sum_insured: Mapped[float] = mapped_column(Float)
    used_amount: Mapped[float] = mapped_column(Float, default=0)
    valid_until: Mapped[date] = mapped_column(Date)


class Claim(Base):
    __tablename__ = "claims"
    id: Mapped[str] = mapped_column(String(12), primary_key=True)
    patient_name: Mapped[str] = mapped_column(String(120))
    policy_number: Mapped[str] = mapped_column(String(20), index=True)
    hospital: Mapped[str] = mapped_column(String(120))
    treatment_date: Mapped[date] = mapped_column(Date)
    claim_amount: Mapped[float] = mapped_column(Float)
    report_filename: Mapped[str] = mapped_column(String(200))
    report_sha256: Mapped[str] = mapped_column(String(64), index=True)
    status: Mapped[str] = mapped_column(String(20), index=True)  # APPROVED | REJECTED | MANUAL_REVIEW
    reason: Mapped[str] = mapped_column(Text)
    engine: Mapped[str] = mapped_column(String(20))  # rules | gemini | policy-check
    confidence: Mapped[float] = mapped_column(Float, default=0)
    treatments: Mapped[str] = mapped_column(Text, default="")
    flags: Mapped[str] = mapped_column(Text, default="")
    decided_by: Mapped[str] = mapped_column(String(60), default="ai")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


SEED_POLICIES = [
    # policy, holder, plan, status, sum insured (INR), used, valid until
    ("MS-1001", "Ravi Kumar", "Silver", "ACTIVE", 300000, 0, date(2027, 12, 31)),
    ("MS-1002", "Anitha Reddy", "Gold", "ACTIVE", 500000, 120000, date(2027, 6, 30)),
    ("MS-1003", "Suresh Babu", "Bronze", "LAPSED", 200000, 0, date(2026, 3, 31)),
    ("MS-1004", "Lakshmi Devi", "Platinum", "ACTIVE", 1000000, 0, date(2028, 1, 31)),
    ("MS-1005", "Imran Khan", "Silver", "ACTIVE", 300000, 290000, date(2027, 9, 30)),
]


def init_db():
    Base.metadata.create_all(engine)
    with SessionLocal() as s:
        if s.scalar(select(Policy).limit(1)) is None:
            for p in SEED_POLICIES:
                s.add(Policy(policy_number=p[0], holder_name=p[1], plan=p[2], status=p[3],
                             sum_insured=p[4], used_amount=p[5], valid_until=p[6]))
            s.commit()
