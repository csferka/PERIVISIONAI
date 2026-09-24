import uuid
from typing import Annotated

from fastapi import APIRouter, File, Response, UploadFile, status
from sqlalchemy import select
from starlette.concurrency import run_in_threadpool

from app.core.deps import CurrentPatient, CurrentPrincipal, DbSession
from app.core.envelope import Envelope
from app.core.errors import NotFoundError
from app.core.rate_limit import check_ai_rate
from app.models import Symptom
from app.models.enums import UserType
from app.schemas.clinical_ai import TranscriptionOut
from app.schemas.patient import SymptomOut, SymptomReportIn, SymptomReportOut
from app.services import ai_consent, clinical_ai, speech, symptom_report

router = APIRouter()


@router.get("/symptoms", response_model=Envelope[list[SymptomOut]])
def list_symptoms(principal: CurrentPrincipal, session: DbSession) -> Envelope[list[SymptomOut]]:
    """The Shikoyat list. Weights stay server-side.

    Red flags are left out of the patient's list (team decision 2026-09-23): an emergency
    belongs on the phone, not in a form. The doctor still gets the full catalogue, which is
    what labels his timeline and his checkup form.
    """
    query = select(Symptom).order_by(Symptom.sort_order)
    if principal.role is UserType.PATIENT:
        query = query.where(Symptom.is_red_flag.is_(False))
    rows = session.scalars(query).all()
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


@router.get("/symptoms/{symptom_id}/speech", response_class=Response)
def symptom_speech(symptom_id: uuid.UUID, _: CurrentPrincipal, session: DbSession) -> Response:
    """The catalogue line read aloud, for a patient who finds the list hard to read.

    The text is the same for everyone and holds no patient data, so no AI consent is
    needed and the generated audio is cached and shared.
    """
    symptom = session.get(Symptom, symptom_id)
    if symptom is None:
        raise NotFoundError("Symptom not found.", code="symptom_not_found")
    return Response(
        speech.synthesize(symptom.label_uz),
        media_type="audio/wav",
        headers={"Cache-Control": "public, max-age=86400"},
    )


@router.post(
    "/symptom-reports",
    status_code=status.HTTP_201_CREATED,
    response_model=Envelope[SymptomReportOut],
)
def submit_symptom_report(
    body: SymptomReportIn, patient: CurrentPatient, session: DbSession
) -> Envelope[SymptomReportOut]:
    return Envelope(
        data=symptom_report.submit(session, patient, body.symptom_ids, body.patient_note)
    )


@router.post("/symptom-reports/transcribe", response_model=Envelope[TranscriptionOut])
async def transcribe_symptom_report(
    patient: CurrentPatient,
    session: DbSession,
    file: Annotated[UploadFile, File()],
) -> Envelope[TranscriptionOut]:
    ai_consent.require(patient)
    await run_in_threadpool(check_ai_rate, "patient_voice", str(patient.id), 5)
    data = await file.read(clinical_ai.MAX_AUDIO_BYTES + 1)
    catalogue = session.scalars(select(Symptom).order_by(Symptom.sort_order)).all()
    result = await run_in_threadpool(
        clinical_ai.transcribe_symptoms, catalogue, data, file.content_type or ""
    )
    return Envelope(data=result)
