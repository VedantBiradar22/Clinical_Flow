"""Disposable local browser-test server. Never connects to a live provider."""
import json
import os
import secrets
import sys
from pathlib import Path
from unittest.mock import patch

backend, temporary, port, origin = sys.argv[1:]
root = Path(temporary).resolve()
if not root.name.startswith('clinicflow-smoke-') or not root.is_dir():
    raise SystemExit('A fresh clinicflow-smoke temporary directory is required.')
database = root / 'browser.db'
if database.exists():
    raise SystemExit('Refusing to reuse an existing database.')
os.environ.update(
    APP_ENV='test', DATABASE_URL='sqlite:///' + database.as_posix(),
    MIGRATION_DATABASE_URL='', JWT_SECRET=secrets.token_urlsafe(48),
    OTP_PEPPER=secrets.token_urlsafe(48), CORS_ORIGINS=origin,
    CORS_ORIGIN_REGEX='', FRONTEND_BASE_URL=origin, CLINICAL_AI_ENABLED='true',
    CLINICAL_AI_PROVIDER='gemini', GEMINI_API_KEY='', GROQ_API_KEY='',
    BREVO_API_KEY='', SMS_OTP_ENABLED='false', TURNSTILE_ENABLED='false',
)
sys.path.insert(0, str(Path(backend).resolve() / 'src'))

from sqlalchemy import select
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.models import Appointment, DoctorProfile, User
from app.models.request_limit import RequestLimit  # register rate-limit table
from app.models.appointment import AppointmentStatus
from app.services.demo_data import DemoSeedOptions, seed_demo_data

Base.metadata.create_all(engine)
with SessionLocal() as db:
    seed_demo_data(db, DemoSeedOptions(clinics=4, patients_per_clinic=10,
                   doctors_per_clinic=5, receptionists_per_clinic=1,
                   appointments_per_clinic=10))
    row = db.execute(select(Appointment.id, User.email)
        .join(DoctorProfile, Appointment.doctor_profile_id == DoctorProfile.id)
        .join(User, DoctorProfile.user_id == User.id)
        .where(Appointment.status == AppointmentStatus.IN_CONSULTATION)).first()
    if not row:
        raise RuntimeError('No fictional consultation was seeded.')
    (root / 'fixture.json').write_text(json.dumps({'appointment': str(row.id), 'doctor': row.email}), encoding='utf-8')

from app.main import app
import uvicorn

summary = ('Chief Complaint:\nFictional fatigue.\n\nClinical Findings:\nFictional findings.\n\n'
           'Assessment:\nDocumented assessment.\n\nTreatment Plan:\nDocumented plan.\n\n'
           'Follow-up Recommendations:\nDocumented follow-up.')
with patch('app.api.v1.endpoints.clinical_notes.generate_clinical_summary', return_value=summary):
    uvicorn.run(app, host='127.0.0.1', port=int(port), access_log=False, log_level='warning')
