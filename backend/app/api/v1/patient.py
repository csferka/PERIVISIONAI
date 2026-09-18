"""Mother-only endpoints. Identity always comes from the token, never the request body."""

from fastapi import APIRouter, Depends

from app.core.deps import CurrentPatient, DbSession, require_patient
from app.core.envelope import Envelope
from app.schemas.directory import RedeemCodeIn, RedeemCodeOut
from app.services import invite as invite_service

router = APIRouter(dependencies=[Depends(require_patient)])


@router.post("/redeem-code", response_model=Envelope[RedeemCodeOut])
def redeem_code(
    body: RedeemCodeIn, patient: CurrentPatient, session: DbSession
) -> Envelope[RedeemCodeOut]:
    return Envelope(data=invite_service.redeem(session, patient, body.code))
