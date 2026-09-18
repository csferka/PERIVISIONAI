"""Doctor-only endpoints. The router-level dependency is the role gate (design §11 rule 1);
every query below is additionally scoped by the doctor id from the token (rule 2)."""

from fastapi import APIRouter, Depends, status

from app.core.deps import CurrentDoctor, DbSession, require_doctor
from app.core.envelope import Envelope
from app.schemas.directory import InviteCodeOut
from app.services import invite as invite_service

router = APIRouter(dependencies=[Depends(require_doctor)])


@router.post(
    "/invite-codes", status_code=status.HTTP_201_CREATED, response_model=Envelope[InviteCodeOut]
)
def create_invite_code(doctor: CurrentDoctor, session: DbSession) -> Envelope[InviteCodeOut]:
    return Envelope(data=invite_service.generate(session, doctor))


@router.get("/invite-codes", response_model=Envelope[list[InviteCodeOut]])
def list_invite_codes(doctor: CurrentDoctor, session: DbSession) -> Envelope[list[InviteCodeOut]]:
    return Envelope(data=invite_service.list_for_doctor(session, doctor))
