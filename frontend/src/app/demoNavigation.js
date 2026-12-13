const roleScreens = {
  patient: 'patient-dashboard',
  doctor: 'doctor-dashboard',
  receptionist: 'receptionist-dashboard',
  admin: 'admin-dashboard',
};

const storageKey = 'clinicflow-demo-role';

export function getSavedDemoRole() {
  if (typeof window === 'undefined') return 'patient';

  const savedRole = window.sessionStorage.getItem(storageKey);

  return Object.prototype.hasOwnProperty.call(roleScreens, savedRole)
    ? savedRole
    : 'patient';
}

export function openDemoDashboard(role = 'patient') {
  const safeRole = Object.prototype.hasOwnProperty.call(roleScreens, role)
    ? role
    : 'patient';

  window.sessionStorage.setItem(storageKey, safeRole);
  const requestedScreen = new URLSearchParams(window.location.search).get('next');
  const allowedPatientDestinations = new Set([
    'booking',
    'confirmation',
    'patient-dashboard',
  ]);
  const destination = safeRole === 'patient' && allowedPatientDestinations.has(requestedScreen)
    ? requestedScreen
    : roleScreens[safeRole];

  window.location.assign(`?screen=${destination}`);
}
