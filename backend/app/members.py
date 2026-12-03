"""Workers and companies: admins find workers by username and invite them; workers accept, refuse, block or leave.

A worker's account is their own. A company only gets to see their entries once they accept its invite.
"""
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, col, select

from . import changes
from .auth import AdminUser, SessionDep, WorkerUser, as_utc, find_user, limit_search, membership, name_key, now
from .models import (
    Company,
    CompanyMembership,
    InviteIn,
    MemberRead,
    Membership,
    MembershipStatus,
    Role,
    User,
    UserFound,
)

router = APIRouter()

SEARCH_RESULTS = 5
# After a refusal, the same company has to wait this long before inviting again
REINVITE_AFTER = timedelta(days=7)


def bump(row: Membership) -> None:
    """Both sides see the change on their open pages."""
    changes.bump(row.company_id)
    changes.bump_user(row.user_id)


# ---------- Admin side ----------

def like_pattern(text: str) -> str:
    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


@router.get("/api/users/search", response_model=list[UserFound], dependencies=[Depends(limit_search)])
def search_workers(q: str, admin: AdminUser, session: SessionDep):
    """Up to 5 worker accounts whose username contains the typed text; names that start with it come first."""
    key = name_key(q)[:50]
    if not key:
        return []
    users = session.exec(
        select(User)
        .where(User.role == Role.WORKER, User.active, col(User.username_key).like(like_pattern(key), escape="\\"))
        .order_by(User.username_key)
        .limit(200)
    ).all()
    # Names starting with the text first, then the rest; alphabetical within each
    users = sorted(users, key=lambda u: (not u.username_key.startswith(key), u.username_key))[:SEARCH_RESULTS]
    rows = {m.user_id: m for m in session.exec(
        select(Membership).where(Membership.company_id == admin.company_id, col(Membership.user_id).in_([u.id for u in users]))
    ).all()}
    return [UserFound(id=u.id, username=u.username, status=rows[u.id].status if u.id in rows else None) for u in users]


def member_read(row: Membership, user: User) -> MemberRead:
    return MemberRead(
        id=user.id,
        username=user.username,
        status=row.status,
        invited_at=row.invited_at,
        reminded_at=row.reminded_at,
        responded_at=row.responded_at,
        joined=row.joined_at is not None,
    )


@router.get("/api/workers", response_model=list[MemberRead])
def list_workers(admin: AdminUser, session: SessionDep):
    """Everyone the company has invited or worked with (cancelled invites left out)."""
    rows = session.exec(
        select(Membership, User)
        .join(User, User.id == Membership.user_id)
        .where(Membership.company_id == admin.company_id, Membership.status != MembershipStatus.CANCELLED)
        .order_by(User.username_key)
    ).all()
    return [member_read(row, user) for row, user in rows]


@router.post("/api/workers/invite", response_model=MemberRead)
def invite_worker(data: InviteIn, admin: AdminUser, session: SessionDep):
    worker = find_user(session, data.username)
    if worker is None or worker.role != Role.WORKER or not worker.active:
        raise HTTPException(status_code=404, detail="user_not_found")
    row = membership(session, admin.company_id, worker.id)
    current = now()
    if row is None:
        row = Membership(company_id=admin.company_id, user_id=worker.id, status=MembershipStatus.INVITED,
                         invited_at=current)
    else:
        if row.blocked:
            raise HTTPException(status_code=409, detail="blocked")
        if row.status == MembershipStatus.ACTIVE:
            raise HTTPException(status_code=409, detail="already_member")
        if row.status == MembershipStatus.INVITED:
            raise HTTPException(status_code=409, detail="already_invited")
        if (row.status == MembershipStatus.REFUSED and row.responded_at is not None
                and current - as_utc(row.responded_at) < REINVITE_AFTER):
            raise HTTPException(status_code=409, detail="refused_recently")
        # A fresh invite (after a refusal, leaving, removal or a cancelled invite); joined_at is kept
        row.status = MembershipStatus.INVITED
        row.invited_at = current
        row.reminded_at = None
        row.responded_at = None
    session.add(row)
    session.commit()
    bump(row)
    session.refresh(row)
    return member_read(row, worker)


def company_member(session: Session, admin: User, worker_id: int, status: MembershipStatus) -> tuple[Membership, User]:
    row = membership(session, admin.company_id, worker_id)
    if row is None or row.status != status:
        raise HTTPException(status_code=409, detail="status_changed")
    return row, session.get(User, worker_id)


@router.post("/api/workers/{worker_id}/remind", response_model=MemberRead)
def remind_worker(worker_id: int, admin: AdminUser, session: SessionDep):
    """One reminder per invite: it shows up again as a highlighted invite on the worker's Companies tab."""
    row, worker = company_member(session, admin, worker_id, MembershipStatus.INVITED)
    if row.reminded_at is not None:
        raise HTTPException(status_code=409, detail="already_reminded")
    row.reminded_at = now()
    session.add(row)
    session.commit()
    bump(row)
    session.refresh(row)
    return member_read(row, worker)


@router.post("/api/workers/{worker_id}/cancel-invite", response_model=MemberRead)
def cancel_invite(worker_id: int, admin: AdminUser, session: SessionDep):
    row, worker = company_member(session, admin, worker_id, MembershipStatus.INVITED)
    row.status = MembershipStatus.CANCELLED
    row.responded_at = now()
    session.add(row)
    session.commit()
    bump(row)
    session.refresh(row)
    return member_read(row, worker)


@router.post("/api/workers/{worker_id}/remove", response_model=MemberRead)
def remove_worker(worker_id: int, admin: AdminUser, session: SessionDep):
    """The worker can't make new entries for this company. Their jobs stay, and can still be paid."""
    row, worker = company_member(session, admin, worker_id, MembershipStatus.ACTIVE)
    row.status = MembershipStatus.REMOVED
    row.responded_at = now()
    session.add(row)
    session.commit()
    bump(row)
    session.refresh(row)
    return member_read(row, worker)


# ---------- Worker side ----------

def company_view(row: Membership, company: Company) -> CompanyMembership:
    return CompanyMembership(
        company_id=company.id,
        company_name=company.name,
        status=row.status,
        invited_at=row.invited_at,
        reminded_at=row.reminded_at,
        joined=row.joined_at is not None,
        blocked=row.blocked,
    )


@router.get("/api/companies", response_model=list[CompanyMembership])
def list_companies(worker: WorkerUser, session: SessionDep):
    """Open invites, the companies the worker works or worked for, and companies they blocked."""
    rows = session.exec(
        select(Membership, Company)
        .join(Company, Company.id == Membership.company_id)
        .where(Membership.user_id == worker.id)
        .order_by(Company.name_key)
    ).all()
    shown = []
    for row, company in rows:
        if row.status in (MembershipStatus.INVITED, MembershipStatus.ACTIVE) or row.joined_at is not None or row.blocked:
            shown.append(company_view(row, company))
    return shown


def own_membership(session: Session, worker: User, company_id: int, *statuses: MembershipStatus) -> Membership:
    row = membership(session, company_id, worker.id)
    if row is None or (statuses and row.status not in statuses):
        raise HTTPException(status_code=409, detail="status_changed")
    return row


def answer(session: Session, worker: User, row: Membership) -> CompanyMembership:
    session.add(row)
    session.commit()
    bump(row)
    session.refresh(row)
    return company_view(row, session.get(Company, row.company_id))


@router.post("/api/companies/{company_id}/accept", response_model=CompanyMembership)
def accept_invite(company_id: int, worker: WorkerUser, session: SessionDep):
    row = own_membership(session, worker, company_id, MembershipStatus.INVITED)
    row.status = MembershipStatus.ACTIVE
    row.responded_at = now()
    row.joined_at = row.joined_at or row.responded_at
    return answer(session, worker, row)


@router.post("/api/companies/{company_id}/refuse", response_model=CompanyMembership)
def refuse_invite(company_id: int, worker: WorkerUser, session: SessionDep, block: bool = False):
    """block=true also stops this company from inviting again."""
    row = own_membership(session, worker, company_id, MembershipStatus.INVITED)
    row.status = MembershipStatus.REFUSED
    row.responded_at = now()
    row.blocked = row.blocked or block
    return answer(session, worker, row)


@router.post("/api/companies/{company_id}/leave", response_model=CompanyMembership)
def leave_company(company_id: int, worker: WorkerUser, session: SessionDep):
    """No more entries for this company. Jobs already made stay with it, and can still be paid."""
    row = own_membership(session, worker, company_id, MembershipStatus.ACTIVE)
    row.status = MembershipStatus.LEFT
    row.responded_at = now()
    return answer(session, worker, row)


@router.post("/api/companies/{company_id}/unblock", response_model=CompanyMembership)
def unblock_company(company_id: int, worker: WorkerUser, session: SessionDep):
    row = own_membership(session, worker, company_id)
    row.blocked = False
    return answer(session, worker, row)
