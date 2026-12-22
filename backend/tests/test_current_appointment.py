from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from app.api.v1.endpoints.patient_records import _current_visit
from app.models.appointment import AppointmentStatus as Status


def test_current_visit_ignores_stale_bookings_and_selects_nearest_future():
    now = datetime.now(timezone.utc)
    old = SimpleNamespace(status=Status.BOOKED, appointment_at_utc=now-timedelta(days=10))
    near = SimpleNamespace(status=Status.CONFIRMED, appointment_at_utc=now+timedelta(hours=1))
    far = SimpleNamespace(status=Status.BOOKED, appointment_at_utc=now+timedelta(days=2))
    completed = SimpleNamespace(status=Status.COMPLETED, appointment_at_utc=now)
    assert _current_visit([far, completed, near, old], now) is near
    assert _current_visit([completed, old], now) is None


def test_current_visit_prioritizes_consultation_then_queue():
    now = datetime.now(timezone.utc)
    def visit(status, hours):
        return SimpleNamespace(status=status, appointment_at_utc=now+timedelta(hours=hours))
    future = visit(Status.CONFIRMED, 1)
    waiting = visit(Status.WAITING, -1)
    consultation = visit(Status.IN_CONSULTATION, -2)
    checked = visit(Status.CHECKED_IN, -3)
    assert _current_visit([future, checked, waiting, consultation], now) is consultation
    assert _current_visit([future, checked, waiting], now) is waiting
