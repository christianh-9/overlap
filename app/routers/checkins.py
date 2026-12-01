from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import current_user
from app.blocking import blocked_ids
from app.config import settings
from app.db import get_db
from app.models import CheckIn, User, Wave
from app.schemas import CheckInIn, CheckInOut, CheckInsOut, FreeNowOut, ProfileOut

router = APIRouter(prefix="/checkins", tags=["checkins"])


def _now() -> datetime:
    return datetime.now(UTC)


def aware(moment: datetime) -> datetime:
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)


def end_of_day(now: datetime) -> datetime:
    local = now.astimezone(ZoneInfo(settings.timezone))
    midnight = datetime.combine(local.date() + timedelta(days=1), time(), local.tzinfo)
    return midnight.astimezone(UTC)


@router.put("/me", response_model=CheckInOut)
def check_in(body: CheckInIn, me: User = Depends(current_user), db: Session = Depends(get_db)):
    now = _now()
    checkin = db.get(CheckIn, me.id)
    if checkin is None:
        checkin = CheckIn(user_id=me.id)
        db.add(checkin)
    checkin.until = min(now + timedelta(minutes=body.minutes), end_of_day(now))
    checkin.place = body.place
    db.commit()
    return CheckInOut(until=aware(checkin.until), place=checkin.place)


@router.delete("/me", status_code=204)
def end_check_in(me: User = Depends(current_user), db: Session = Depends(get_db)):
    checkin = db.get(CheckIn, me.id)
    if checkin is not None:
        db.delete(checkin)
        db.commit()


@router.get("", response_model=CheckInsOut)
def free_now(me: User = Depends(current_user), db: Session = Depends(get_db)):
    now = _now()
    blocked = blocked_ids(db, me)
    waved = set(db.scalars(select(Wave.recipient_id).where(Wave.sender_id == me.id)))
    rows = db.execute(
        select(User, CheckIn)
        .join(CheckIn, CheckIn.user_id == User.id)
        .where(User.campus_id == me.campus_id, CheckIn.until > now)
        .order_by(CheckIn.until)
    ).all()

    mine, others = None, []
    for user, checkin in rows:
        until = aware(checkin.until)
        if user.id == me.id:
            mine = CheckInOut(until=until, place=checkin.place)
        elif user.id not in blocked:
            others.append(
                FreeNowOut(
                    profile=ProfileOut.model_validate(user),
                    until=until,
                    place=checkin.place,
                    waved=user.id in waved,
                )
            )
    return CheckInsOut(mine=mine, others=others)
