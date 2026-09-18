from fastapi import APIRouter
from sqlalchemy import select

from app.core.deps import DbSession
from app.core.envelope import Envelope
from app.models import Clinic
from app.schemas.directory import ClinicOut

router = APIRouter()


@router.get("", response_model=Envelope[list[ClinicOut]])
def list_clinics(session: DbSession) -> Envelope[list[ClinicOut]]:
    """Public: the doctor picks one while registering (design D1)."""
    clinics = session.scalars(select(Clinic).order_by(Clinic.name)).all()
    return Envelope(data=[ClinicOut.model_validate(c) for c in clinics])
