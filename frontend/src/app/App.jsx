import { lazy, Suspense, useEffect } from 'react';
import { getAccessToken, getAuthUser } from '../lib/apiClient.js';

const LandingPage = lazy(() => import('../features/landing/LandingPage.jsx'));
const DesignSystemPage = lazy(() => import('../features/design-system/DesignSystemPage.jsx'));
const LoginPage = lazy(() => import('../features/auth/LoginPage.jsx'));
const RegisterPage = lazy(() => import('../features/auth/RegisterPage.jsx'));
const PatientDashboard = lazy(() => import('../features/patient/PatientDashboard.jsx'));
const BookingPage = lazy(() => import('../features/patient/BookingPage.jsx'));
const AppointmentConfirmation = lazy(() => import('../features/patient/AppointmentConfirmation.jsx'));
const ProfileSettingsPage = lazy(() => import('../features/patient/ProfileSettingsPage.jsx'));
const PatientMedicalHistoryPage = lazy(() => import('../features/patient/PatientMedicalHistoryPage.jsx'));
const ReceptionistDashboard = lazy(() => import('../features/receptionist/ReceptionistDashboard.jsx'));
const QueueManagementPage = lazy(() => import('../features/receptionist/QueueManagementPage.jsx'));
const AppointmentManagementPage = lazy(() => import('../features/receptionist/AppointmentManagementPage.jsx'));
const DoctorDashboard = lazy(() => import('../features/doctor/DoctorDashboard.jsx'));
const PatientRecordPage = lazy(() => import('../features/doctor/PatientRecordPage.jsx'));
const ClinicalNotesPage = lazy(() => import('../features/doctor/ClinicalNotesPage.jsx'));
const AdminDashboard = lazy(() => import('../features/admin/AdminDashboard.jsx'));
const StaffDirectoryPage = lazy(() => import('../features/admin/StaffDirectoryPage.jsx'));
const DoctorDirectoryPage = lazy(() => import('../features/admin/DoctorDirectoryPage.jsx'));
const AuditTrailPage = lazy(() => import('../features/admin/AuditTrailPage.jsx'));
const ClinicDashboardPage = lazy(() => import('../features/admin/ClinicDashboardPage.jsx'));
const StaffRolesPage = lazy(() => import('../features/admin/StaffRolesPage.jsx'));
const ClinicSettingsPage = lazy(() => import('../features/admin/ClinicSettingsPage.jsx'));
const AcceptInvitationPage = lazy(() => import('../features/auth/AcceptInvitationPage.jsx'));
const PlatformClinicsPage = lazy(() => import('../features/platform/PlatformClinicsPage.jsx'));
const PlatformActivityPage = lazy(() => import('../features/platform/PlatformActivityPage.jsx'));
const PatientDirectoryPage = lazy(() => import('../features/shared/PatientDirectoryPage.jsx'));

const screens = {
  landing: LandingPage,
  login: LoginPage,
  register: RegisterPage,
  'accept-invitation': AcceptInvitationPage,
  'patient-dashboard': PatientDashboard,
  booking: BookingPage,
  confirmation: AppointmentConfirmation,
  'profile-settings': ProfileSettingsPage,
  'patient-medical-history': PatientMedicalHistoryPage,
  'receptionist-dashboard': ReceptionistDashboard,
  queue: QueueManagementPage,
  'doctor-dashboard': DoctorDashboard,
  'patient-record': PatientRecordPage,
  'clinical-notes': ClinicalNotesPage,
  'admin-dashboard': AdminDashboard,
  'clinic-dashboard': ClinicDashboardPage,
  'staff-roles': StaffRolesPage,
  'clinic-settings': ClinicSettingsPage,
  'platform-clinics': PlatformClinicsPage,
  'platform-activity': PlatformActivityPage,
  'patient-directory': PatientDirectoryPage,
  'doctor-directory': DoctorDirectoryPage,
  'receptionist-directory': StaffDirectoryPage,
  'appointment-management': AppointmentManagementPage,
  'audit-trail': AuditTrailPage,
  'audit-logs': AuditTrailPage,
};

const authenticatedScreens = new Set([
  'patient-dashboard', 'booking', 'confirmation', 'profile-settings',
  'patient-medical-history', 'receptionist-dashboard', 'queue',
  'appointment-management', 'doctor-dashboard', 'patient-record',
  'clinical-notes', 'admin-dashboard', 'clinic-dashboard', 'staff-roles',
  'clinic-settings', 'patient-directory', 'doctor-directory',
  'receptionist-directory', 'audit-trail', 'audit-logs',
]);

function AuthenticatedScreen({ screen, children }) {
  const token = getAccessToken();
  const user = getAuthUser();
  const hasSession = Boolean(token && user);

  useEffect(() => {
    if (import.meta.env.DEV || hasSession) return;
    const authScreen = screen === 'booking' ? 'register' : 'login';
    const params = new URLSearchParams({ screen: authScreen, next: screen });
    window.location.replace(`?${params.toString()}`);
  }, [hasSession, screen]);

  if (!import.meta.env.DEV && !hasSession) {
    return <div className="screen-loading" role="status">Opening secure sign-in…</div>;
  }

  return children;
}

export default function App() {
  const params = new URLSearchParams(window.location.search);
  if (window.location.search && params.get('screen') !== 'landing') {
    let robots = document.querySelector('meta[name="robots"]');
    if (!robots) {
      robots = document.createElement('meta');
      robots.name = 'robots';
      document.head.appendChild(robots);
    }
    robots.content = 'noindex, nofollow';
  }
  if (params.has('design-system')) return <Suspense fallback={<div className="screen-loading" role="status">Loading ClinicFlow…</div>}><DesignSystemPage /></Suspense>;
  const screen = params.get('screen') || 'landing';
  const Screen = screens[screen] || LandingPage;
  const page = <Screen />;
  return <Suspense fallback={<div className="screen-loading" role="status">Loading ClinicFlow…</div>}>
    {authenticatedScreens.has(screen)
      ? <AuthenticatedScreen screen={screen}>{page}</AuthenticatedScreen>
      : page}
  </Suspense>;
}
