from fastapi import APIRouter

from app.api.v1 import auth, clinics, doctor, health, mother, patient, symptoms

api_router = APIRouter()
api_router.include_router(health.router, prefix="/health", tags=["health"])
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(clinics.router, prefix="/clinics", tags=["clinics"])
api_router.include_router(patient.router, prefix="/patient", tags=["patient"])
api_router.include_router(doctor.router, prefix="/doctor", tags=["doctor"])
api_router.include_router(symptoms.router, tags=["symptoms"])
api_router.include_router(mother.router, tags=["mother"])
