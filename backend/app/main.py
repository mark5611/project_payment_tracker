from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException
from sqlmodel import Session, select

from .db import get_session
from .models import (
    Job,
    JobCreate,
    JobRead,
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
