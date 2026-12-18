"""HTTP regression checks for platform administration and role separation."""
from unittest.mock import patch
from uuid import uuid4
from urllib.parse import parse_qs, urlparse

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.security import hash_password
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models import Clinic, PlatformAdmin, User, UserRole


def test_platform_onboarding_and_token_boundaries():
    engine = create_engine('sqlite://', connect_args={'check_same_thread': False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine, expire_on_commit=False)
    password = 'FictionalPlatform!12345'
    with sessions() as db:
        clinic = Clinic(id=uuid4(), name='Fictional Clinic', slug='fictional-clinic', timezone='UTC', is_active=True)
        db.add(clinic)
        db.flush()
        db.add(PlatformAdmin(full_name='Platform Tester', email='platform@example.test',
                             hashed_password=hash_password(password), is_active=True))
        db.add(User(clinic_id=clinic.id, full_name='Clinic Tester', email='admin@example.test',
                    phone_number='+919876543210', hashed_password=hash_password(password),
                    role=UserRole.ADMIN, is_active=True, email_verified=True, phone_verified=True))
        db.commit()

    def test_db():
        with sessions() as db:
            yield db

    app.dependency_overrides[get_db] = test_db
    try:
        with (patch('app.core.request_limits.engine', engine),
              patch('app.api.v1.endpoints.platform.send_invitation_email') as email,
              TestClient(app) as client):
            base = '/api/v1/platform'
            assert client.get(base + '/clinics').status_code == 401
            assert client.get(base + '/activity').status_code == 401
            assert client.post(base + '/auth/login', json={'email': 'platform@example.test', 'password': 'wrong'}).status_code == 401
            login = client.post(base + '/auth/login', json={'email': 'platform@example.test', 'password': password})
            assert login.status_code == 200
            platform = {'Authorization': 'Bearer ' + login.json()['access_token']}
            clinic_login = client.post('/api/v1/auth/login', json={'identifier': 'admin@example.test', 'password': password})
            assert clinic_login.status_code == 200
            clinic_auth = {'Authorization': 'Bearer ' + clinic_login.json()['access_token']}
            assert client.get(base + '/clinics', headers=clinic_auth).status_code == 401
            assert client.get(base + '/activity', headers=clinic_auth).status_code == 401
            assert client.get('/api/v1/auth/me', headers=platform).status_code == 401
            listing = client.get(base + '/clinics', headers=platform)
            assert listing.status_code == 200 and listing.json()['total'] == 1
            payload = dict(name='Fictional New Clinic', registration_number='REG-TEST-123', city='Pune',
                           state='Maharashtra', phone_number='+919876543211', owner_email='owner@example.test')
            created = client.post(base + '/clinics', headers=platform, json=payload)
            assert created.status_code == 201
            row = created.json()
            assert row['status'] == 'pending' and row['invitation_sent'] is True
            email.assert_called_once()
            assert client.post(base + '/clinics', headers=platform, json=payload).status_code == 409
            assert client.get(base + '/clinics?search=Fictional%20New&status=pending', headers=platform).json()['total'] == 1
            status_path = base + '/clinics/' + row['id'] + '/status'
            assert client.patch(status_path, headers=clinic_auth, json={'status': 'active'}).status_code == 401
            invite_token = parse_qs(urlparse(email.call_args.args[3]).query)['token'][0]
            assert client.patch(status_path, headers=platform, json={'status': 'active'}).status_code == 409
            assert client.patch(status_path, headers=platform, json={'status': 'inactive'}).json()['status'] == 'inactive'
            assert client.patch(status_path, headers=platform, json={'status': 'active'}).status_code == 409
            accept = client.post('/api/v1/auth/invitations/accept', json={
                'token': invite_token, 'full_name': 'Fictional Owner', 'phone_number': '+919876543212',
                'password': 'FictionalOwner!12345',
            })
            assert accept.status_code == 403
            paused = client.get(base + '/clinics?status=inactive', headers=platform).json()['items'][0]
            assert paused['owner_setup_pending'] is True
            resumed = client.patch(status_path, headers=platform, json={'status': 'pending'})
            assert resumed.status_code == 200 and resumed.json()['status'] == 'pending'
            assert client.post('/api/v1/auth/invitations/accept', json={
                'token': invite_token, 'full_name': 'Fictional Owner', 'phone_number': '+919876543212',
                'password': 'FictionalOwner!12345',
            }).status_code == 200
            second = client.post(base + '/clinics', headers=platform, json={
                **payload, 'registration_number': 'REG-TEST-456', 'owner_email': 'second-owner@example.test',
            })
            assert second.status_code == 201
            token = parse_qs(urlparse(email.call_args.args[3]).query)['token'][0]
            accepted = client.post('/api/v1/auth/invitations/accept', json={
                'token': token, 'full_name': 'Fictional Owner', 'phone_number': '+919876543213',
                'password': 'FictionalOwner!12345',
            })
            assert accepted.status_code == 200
            second_status = base + '/clinics/' + second.json()['id'] + '/status'
            assert client.patch(second_status, headers=platform, json={'status': 'inactive'}).status_code == 200
            assert client.patch(second_status, headers=platform, json={'status': 'active'}).json()['status'] == 'active'
            activity = client.get(base + '/activity', headers=platform)
            assert activity.status_code == 200
            actions = {event['action'] for event in activity.json()}
            assert {'platform.login_failed', 'platform.login_succeeded', 'clinic.created', 'clinic.inactive', 'clinic.active'} <= actions
    finally:
        app.dependency_overrides.pop(get_db, None)
        engine.dispose()
