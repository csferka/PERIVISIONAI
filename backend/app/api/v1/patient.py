"""Mother-only endpoints. Identity always comes from the token, never the request body."""

from fastapi import APIRouter, Depends, status

from app.core.deps import CurrentPatient, DbSession, require_patient
from app.core.envelope import Envelope
from app.schemas.directory import RedeemCodeIn, RedeemCodeOut
from app.schemas.patient import (
    AiConsentIn,
    AiConsentOut,
    ConsentOut,
    EmergencyContactsOut,
    HealthConditionOut,
    HealthConditionsIn,
    HealthOptionOut,
    PregnancyIn,
    PregnancyOut,
    ProfileIn,
    ProfileOut,
)
from app.services import ai_consent, onboarding
from app.services import invite as invite_service

router = APIRouter(dependencies=[Depends(require_patient)])


@router.get("/ai-consent", response_model=Envelope[AiConsentOut])
def get_ai_consent(patient: CurrentPatient) -> Envelope[AiConsentOut]:
    return Envelope(data=ai_consent.current(patient))


@router.put("/ai-consent", response_model=Envelope[AiConsentOut])
def set_ai_consent(
    body: AiConsentIn, patient: CurrentPatient, session: DbSession
) -> Envelope[AiConsentOut]:
    return Envelope(data=ai_consent.set_enabled(session, patient, body.enabled))


@router.post("/redeem-code", response_model=Envelope[RedeemCodeOut])
def redeem_code(
    body: RedeemCodeIn, patient: CurrentPatient, session: DbSession
) -> Envelope[RedeemCodeOut]:
    return Envelope(data=invite_service.redeem(session, patient, body.code))


@router.put("/profile", response_model=Envelope[ProfileOut])
def update_profile(
    body: ProfileIn, patient: CurrentPatient, session: DbSession
) -> Envelope[ProfileOut]:
    return Envelope(data=onboarding.update_profile(session, patient, body))


@router.get("/health-conditions/options", response_model=Envelope[list[HealthOptionOut]])
def health_condition_options() -> Envelope[list[HealthOptionOut]]:
    return Envelope(data=onboarding.health_options())


@router.post("/health-conditions", response_model=Envelope[list[HealthConditionOut]])
def replace_health_conditions(
    body: HealthConditionsIn, patient: CurrentPatient, session: DbSession
) -> Envelope[list[HealthConditionOut]]:
    return Envelope(data=onboarding.replace_health_conditions(session, patient, body))


@router.get("/health-conditions", response_model=Envelope[list[HealthConditionOut]])
def list_health_conditions(
    patient: CurrentPatient, session: DbSession
) -> Envelope[list[HealthConditionOut]]:
    return Envelope(data=onboarding.list_health_conditions(session, patient))


@router.post("/consent", response_model=Envelope[ConsentOut])
def give_consent(patient: CurrentPatient, session: DbSession) -> Envelope[ConsentOut]:
    return Envelope(data=ConsentOut(consent_at=onboarding.give_consent(session, patient)))


@router.post(
    "/pregnancy", status_code=status.HTTP_201_CREATED, response_model=Envelope[PregnancyOut]
)
def create_pregnancy(
    body: PregnancyIn, patient: CurrentPatient, session: DbSession
) -> Envelope[PregnancyOut]:
    return Envelope(data=onboarding.create_pregnancy(session, patient, body))


@router.get("/pregnancy", response_model=Envelope[PregnancyOut])
def get_pregnancy(patient: CurrentPatient, session: DbSession) -> Envelope[PregnancyOut]:
    pregnancy = onboarding.active_pregnancy(session, patient)
    return Envelope(data=onboarding.pregnancy_out(session, pregnancy))


@router.get("/emergency-contacts", response_model=Envelope[EmergencyContactsOut])
def emergency_contacts(
    patient: CurrentPatient, session: DbSession
) -> Envelope[EmergencyContactsOut]:
    """Always available, independent of any report: clinic 24/7 line, her doctor, 103."""
    return Envelope(data=onboarding.emergency_contacts(session, patient))
