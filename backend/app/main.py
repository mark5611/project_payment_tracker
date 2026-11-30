from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException
from sqlmodel import Session, select

from .db import get_session
from .models import (
    DetailIn,
    Job,
    JobCreate,
    JobDetail,
    JobRead,
    Payment,
    PaymentRead,
    QuickPrice,
    QuickPriceCreate,
    QuickPriceRead,
    SavedDetail,
    SavedDetailRead,
)

app = FastAPI(title="PaymentTracker API")

SessionDep = Annotated[Session, Depends(get_session)]


def to_job_read(job: Job, details: list[JobDetail]) -> JobRead:
    return JobRead(
        **job.model_dump(),
        total=job.unit_price * job.quantity,
        details=[DetailIn(label=d.label, value=d.value) for d in details],
    )


def details_by_job(session: Session, job_ids: list[int]) -> dict[int, list[JobDetail]]:
    grouped: dict[int, list[JobDetail]] = {job_id: [] for job_id in job_ids}
    if job_ids:
        rows = session.exec(
            select(JobDetail).where(JobDetail.job_id.in_(job_ids)).order_by(JobDetail.position)
        ).all()
        for row in rows:
            grouped[row.job_id].append(row)
    return grouped


# ---------- Jobs ----------

@app.get("/api/jobs", response_model=list[JobRead])
def list_jobs(session: SessionDep):
    jobs = session.exec(select(Job).order_by(Job.completion_date.desc(), Job.id.desc())).all()
    details = details_by_job(session, [job.id for job in jobs])
    return [to_job_read(job, details[job.id]) for job in jobs]


@app.post("/api/jobs", response_model=JobRead, status_code=201)
def create_job(data: JobCreate, session: SessionDep):
    job = Job.model_validate(data.model_dump(exclude={"details"}))
    session.add(job)
    session.flush()  # gives job an id
    details = []
    for position, detail in enumerate(data.details):
        row = JobDetail(job_id=job.id, position=position, label=detail.label.strip(), value=detail.value.strip())
        session.add(row)
        details.append(row)
    session.commit()
    session.refresh(job)
    return to_job_read(job, details)


@app.delete("/api/jobs/{job_id}", status_code=204)
def delete_job(job_id: int, session: SessionDep):
    job = session.get(Job, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    if job.payment_id is not None:
        raise HTTPException(status_code=409, detail="Paid jobs cannot be deleted")
    for detail in session.exec(select(JobDetail).where(JobDetail.job_id == job_id)).all():
        session.delete(detail)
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


# ---------- Saved detail cards ----------

@app.get("/api/saved-details", response_model=list[SavedDetailRead])
def list_saved_details(session: SessionDep):
    return session.exec(select(SavedDetail).order_by(SavedDetail.id)).all()


@app.post("/api/saved-details", response_model=SavedDetailRead)
def add_saved_detail(data: DetailIn, session: SessionDep):
    label = data.label.strip()
    value = data.value.strip()
    existing = session.exec(
        select(SavedDetail).where(SavedDetail.label == label, SavedDetail.value == value)
    ).first()
    if existing is not None:
        return existing
    saved = SavedDetail(label=label, value=value)
    session.add(saved)
    session.commit()
    session.refresh(saved)
    return saved


@app.delete("/api/saved-details/{detail_id}", status_code=204)
def delete_saved_detail(detail_id: int, session: SessionDep):
    saved = session.get(SavedDetail, detail_id)
    if saved is None:
        raise HTTPException(status_code=404, detail="Saved detail not found")
    session.delete(saved)
    session.commit()
