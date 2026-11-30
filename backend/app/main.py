from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException
from sqlmodel import Session, select

from .db import get_session
from .models import (
    Job,
    JobCreate,
    JobRead,
    Payment,
    PaymentRead,
    QuickPrice,
    QuickPriceCreate,
    QuickPriceRead,
)

app = FastAPI(title="PaymentTracker API")

SessionDep = Annotated[Session, Depends(get_session)]


def to_job_read(job: Job) -> JobRead:
    return JobRead(**job.model_dump(), total=job.unit_price * job.quantity)


# ---------- Jobs ----------

@app.get("/api/jobs", response_model=list[JobRead])
def list_jobs(session: SessionDep):
    jobs = session.exec(select(Job).order_by(Job.completion_date.desc(), Job.id.desc())).all()
    return [to_job_read(job) for job in jobs]


@app.post("/api/jobs", response_model=JobRead, status_code=201)
def create_job(data: JobCreate, session: SessionDep):
    job = Job.model_validate(data)
    session.add(job)
    session.commit()
    session.refresh(job)
    return to_job_read(job)


@app.delete("/api/jobs/{job_id}", status_code=204)
def delete_job(job_id: int, session: SessionDep):
    job = session.get(Job, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    if job.payment_id is not None:
        raise HTTPException(status_code=409, detail="Paid jobs cannot be deleted")
    session.delete(job)
    session.commit()


# ---------- Quick prices ----------

@app.get("/api/quick-prices", response_model=list[QuickPriceRead])
def list_quick_prices(session: SessionDep):
    return session.exec(select(QuickPrice).order_by(QuickPrice.id)).all()


@app.post("/api/quick-prices", response_model=QuickPriceRead)
def add_quick_price(data: QuickPriceCreate, session: SessionDep):
    existing = session.exec(
        select(QuickPrice).where(
            QuickPrice.amount == data.amount,
            QuickPrice.currency == data.currency,
        )
    ).first()
    if existing is not None:
        return existing
    price = QuickPrice.model_validate(data)
    session.add(price)
    session.commit()
    session.refresh(price)
    return price


@app.delete("/api/quick-prices/{price_id}", status_code=204)
def delete_quick_price(price_id: int, session: SessionDep):
    price = session.get(QuickPrice, price_id)
    if price is None:
        raise HTTPException(status_code=404, detail="Quick price not found")
    session.delete(price)
    session.commit()


# ---------- Payments ----------

@app.get("/api/payments", response_model=list[PaymentRead])
def list_payments(session: SessionDep):
    return session.exec(select(Payment).order_by(Payment.paid_at.desc(), Payment.id.desc())).all()


@app.post("/api/payments", response_model=PaymentRead, status_code=201)
def mark_unpaid_jobs_paid(session: SessionDep):
    unpaid = session.exec(select(Job).where(Job.payment_id.is_(None))).all()
    if not unpaid:
        raise HTTPException(status_code=409, detail="There are no unpaid jobs")
    payment = Payment(paid_at=datetime.now(UTC))
    session.add(payment)
    session.flush()  # gives payment an id
    for job in unpaid:
        job.payment_id = payment.id
        session.add(job)
    session.commit()
    session.refresh(payment)
    return payment


@app.delete("/api/payments/{payment_id}", status_code=204)
def undo_payment(payment_id: int, session: SessionDep):
    payment = session.get(Payment, payment_id)
    if payment is None:
        raise HTTPException(status_code=404, detail="Payment not found")
    jobs = session.exec(select(Job).where(Job.payment_id == payment_id)).all()
    for job in jobs:
        job.payment_id = None
        session.add(job)
    session.delete(payment)
    session.commit()
