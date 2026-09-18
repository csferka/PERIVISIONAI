from fastapi import APIRouter, status
from sqlalchemy import select

from app.core.deps import CurrentPatient, CurrentPrincipal, DbSession
from app.core.envelope import Envelope
from app.models import Symptom
from app.schemas.patient import SymptomOut, SymptomReportIn, SymptomReportOut
from app.services import symptom_report

router = APIRouter()


@router.get("/symptoms", response_model=Envelope[list[SymptomOut]])
def list_symptoms(_: CurrentPrincipal, session: DbSession) -> Envelope[list[SymptomOut]]:
    """The Shikoyat list, red-flag section first. Weights stay server-side."""
    rows = session.scalars(select(Symptom).order_by(Symptom.sort_order)).all()
    return Envelope(
        data=[
            SymptomOut(
                id=s.id,
                code=s.code,
                label_uz=s.label_uz,
                emoji=s.emoji,
                urgent_section=s.is_red_flag,
            )
            for s in rows
        ]
    )


@router.post(
    "/symptom-reports",
    status_code=status.HTTP_201_CREATED,
    response_model=Envelope[SymptomReportOut],
)
def submit_symptom_report(
    body: SymptomReportIn, patient: CurrentPatient, session: DbSession
) -> Envelope[SymptomReportOut]:
    return Envelope(data=symptom_report.submit(session, patient, body.symptom_ids))
