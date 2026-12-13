from fastapi import APIRouter

from app.api.v1.endpoints import health
from app.api.v1.endpoints.auth import router as auth_router
from app.api.v1.endpoints.login_otp import router as login_otp_router
from app.api.v1.endpoints.password_reset import router as password_reset_router
from app.api.v1.endpoints.registration import router as registration_router

from app.api.v1.endpoints.appointments import router as appointments_router
from app.api.v1.endpoints.admin_doctors import router as admin_doctors_router

from app.api.v1.endpoints.admin_receptionists import (
    router as admin_receptionists_router,
)


from app.api.v1.endpoints.queue import router as queue_router

from app.api.v1.endpoints.patient_dashboard import (
    router as patient_dashboard_router,
)
from app.api.v1.endpoints.doctor_dashboard import (
    router as doctor_dashboard_router,
)

from app.api.v1.endpoints.patient_records import router as patient_records_router

from app.api.v1.endpoints.clinical_notes import router as clinical_notes_router
from app.api.v1.endpoints.admin_audit import router as admin_audit_router
from app.api.v1.endpoints.admin_appointments import router as admin_appointments_router
from app.api.v1.endpoints.admin_patients import router as admin_patients_router
from app.api.v1.endpoints.platform import router as platform_router
from app.api.v1.endpoints.invitations import router as invitations_router
from app.api.v1.endpoints.clinic_admin import router as clinic_admin_router

api_router = APIRouter()

api_router.include_router(health.router)
api_router.include_router(auth_router)
api_router.include_router(login_otp_router)
api_router.include_router(registration_router)
api_router.include_router(password_reset_router)
api_router.include_router(appointments_router)
api_router.include_router(admin_doctors_router)
api_router.include_router(admin_receptionists_router)
api_router.include_router(admin_audit_router)
api_router.include_router(admin_appointments_router)
api_router.include_router(admin_patients_router)
api_router.include_router(platform_router)
api_router.include_router(invitations_router)
api_router.include_router(clinic_admin_router)
api_router.include_router(queue_router)

api_router.include_router(patient_dashboard_router)
api_router.include_router(doctor_dashboard_router)
api_router.include_router(patient_records_router)
api_router.include_router(clinical_notes_router)
