import '../../styles/patient.css';
import { useState } from 'react';
import DashboardLayout from '../../components/layout/DashboardLayout.jsx';
import Badge from '../../components/ui/Badge.jsx';
import Button from '../../components/ui/Button.jsx';
import Card from '../../components/ui/Card.jsx';
import Field from '../../components/ui/Field.jsx';
import Icon from '../../components/ui/Icon.jsx';
import PageHeader from '../../components/ui/PageHeader.jsx';
import { apiRequest, clearAuthSession, getAccessToken, getAuthUser, updateAuthUser } from '../../lib/apiClient.js';
import { getSavedDemoRole } from '../../app/demoNavigation.js';

const demoProfiles = {
  patient: { fullName: 'Rahul Menon', email: 'rahul.menon@example.test', phone: '+91 98204 51290', role: 'Patient', idLabel: 'Patient ID', id: '#CF-1042', memberSince: 'Mar 2025' },
  doctor: { fullName: 'Dr. Vikram Sharma', email: 'vikram.sharma@example.test', phone: '+91 98204 51291', role: 'Doctor', idLabel: 'Staff ID', id: 'DR-018', memberSince: 'Jan 2024' },
  receptionist: { fullName: 'Priya Verma', email: 'priya.verma@example.test', phone: '+91 98204 51292', role: 'Receptionist', idLabel: 'Staff ID', id: 'ST-009', memberSince: 'Jun 2024' },
  admin: { fullName: 'Anita Rao', email: 'anita.rao@example.test', phone: '+91 98204 51293', role: 'Clinic Admin', idLabel: 'Staff ID', id: 'AD-001', memberSince: 'Feb 2024' },
};

const preferencesByRole = {
  patient: [
    { title: 'Appointment Reminders', detail: 'Receive reminders before your scheduled visits.', enabled: true },
    { title: 'Live Queue & Check-In Alerts', detail: 'Get notified about check-in and queue progress.', enabled: true },
    { title: 'Clinical Visit Summaries', detail: 'Know when your doctor approves and publishes your visit summary.', enabled: true },
    { title: 'Clinic Announcements', detail: 'Updates about clinic hours, specialists, and health camps.', enabled: false },
  ],
  doctor: [
    { title: 'Appointment Schedule Changes', detail: 'Get notified when a patient books, reschedules, or cancels.', enabled: true },
    { title: 'Patient Queue Alerts', detail: 'Receive updates when checked-in patients are ready.', enabled: true },
    { title: 'Clinical Note Review', detail: 'Get reminders for drafts that need your review and approval.', enabled: true },
    { title: 'Clinic Announcements', detail: 'Updates about clinic hours, policies, and team notices.', enabled: false },
  ],
  receptionist: [
    { title: 'New and Changed Appointments', detail: 'Receive alerts for bookings, reschedules, and cancellations.', enabled: true },
    { title: 'Queue Status Changes', detail: 'Get notified when a patient checks in or consultation status changes.', enabled: true },
    { title: 'Doctor Availability Changes', detail: 'Know when a clinician’s schedule or availability changes.', enabled: true },
    { title: 'Clinic Announcements', detail: 'Updates about clinic hours, policies, and team notices.', enabled: false },
  ],
  admin: [
    { title: 'Clinic Appointment Activity', detail: 'Receive a daily digest of bookings and appointment changes.', enabled: true },
    { title: 'Staff and Access Alerts', detail: 'Get notified when staff access or roles change.', enabled: true },
    { title: 'Security and Audit Alerts', detail: 'Receive notices about security-related account activity.', enabled: true },
    { title: 'Clinic Announcements', detail: 'Updates about service changes and platform notices.', enabled: false },
  ],
};

export default function ProfileSettingsPage() {
  const authUser = getAuthUser();
  const currentRole = authUser?.role || getSavedDemoRole();
  const demoMode = import.meta.env.DEV && !getAccessToken();
  const layoutRole = currentRole === 'patient' ? 'patient-settings' : currentRole;
  const roleSubtitle = { patient: 'Patient Account', doctor: 'Doctor Account', receptionist: 'Receptionist Account', admin: 'Clinic Admin' }[currentRole] || 'ClinicFlow Account';
  const roleLabel = { patient: 'Patient', doctor: 'Doctor', receptionist: 'Receptionist', admin: 'Clinic Admin' }[currentRole] || 'ClinicFlow Account';
  const roleProfile = demoMode ? (demoProfiles[currentRole] || demoProfiles.patient) : {
    fullName: authUser?.full_name || '',
    email: authUser?.email || '',
    phone: authUser?.phone_number || authUser?.phone || '',
    role: roleLabel,
    idLabel: 'Account ID',
    id: authUser?.id || '—',
    memberSince: '—',
  };
  const [profile, setProfile] = useState(() => ({
    ...roleProfile,
    fullName: authUser?.full_name || roleProfile.fullName,
    email: authUser?.email || roleProfile.email,
    phone: authUser?.phone_number || authUser?.phone || roleProfile.phone,
  }));
  const [isEditingProfile, setIsEditingProfile] = useState(false);
  const [preferences, setPreferences] = useState(() => preferencesByRole[currentRole] || preferencesByRole.patient);

  const [profileMessage, setProfileMessage] = useState('');
  const [passwordMessage, setPasswordMessage] = useState('');
  const [preferenceMessage, setPreferenceMessage] = useState('');
  const [securityMessage, setSecurityMessage] = useState('');
  const [profileSaving, setProfileSaving] = useState(false);
  const [passwordSaving, setPasswordSaving] = useState(false);

  const initials = profile.fullName
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part[0])
    .join('')
    .toUpperCase();

  function updateProfile(field, value) {
    setProfile((current) => ({ ...current, [field]: value }));
  }

  function handleLogout() {
    clearAuthSession();
    window.sessionStorage.removeItem('clinicflow-demo-role');
    window.location.assign('?screen=login');
  }

  async function saveProfile(event) {
    event.preventDefault();
    setProfileMessage('');
    if (demoMode) {
      setIsEditingProfile(false);
      setProfileMessage('Profile updated in this local preview only.');
      return;
    }
    setProfileSaving(true);
    try {
      const updatedUser = await apiRequest('/auth/me', {
        method: 'PATCH',
        body: { full_name: profile.fullName.trim() },
      });
      updateAuthUser(updatedUser);
      setProfile({ ...profile, fullName: updatedUser.full_name });
      setIsEditingProfile(false);
      setProfileMessage('Profile name saved. Email and phone stay read-only until they are re-verified.');
    } catch (reason) {
      setProfileMessage(reason.message);
    } finally {
      setProfileSaving(false);
    }
  }

  async function updatePassword(event) {
    event.preventDefault();
    const formData = new FormData(event.currentTarget);
    const currentPassword = String(formData.get('currentPassword') || '');
    const newPassword = String(formData.get('newPassword') || '');
    const confirmPassword = String(formData.get('confirmPassword') || '');

    if (newPassword.length < 12) {
      setPasswordMessage('Use a new password with at least 12 characters.');
      return;
    }

    if (newPassword !== confirmPassword) {
      setPasswordMessage('The new passwords do not match.');
      return;
    }

    if (demoMode) {
      setPasswordMessage('Password validation passed in this local preview. No password was changed.');
      event.currentTarget.reset();
      return;
    }
    setPasswordSaving(true);
    try {
      await apiRequest('/auth/me/password', {
        method: 'PATCH',
        body: { current_password: currentPassword, new_password: newPassword },
      });
      clearAuthSession();
      window.location.assign('?screen=login&passwordChanged=1');
    } catch (reason) {
      setPasswordMessage(reason.message);
    } finally {
      setPasswordSaving(false);
    }
  }

  function togglePreference(index) {
    setPreferences((current) =>
      current.map((preference, preferenceIndex) =>
        preferenceIndex === index
          ? { ...preference, enabled: !preference.enabled }
          : preference
      )
    );
    setPreferenceMessage('');
  }

  return (
    <DashboardLayout
      role={layoutRole}
      active="profile-settings"
      userName={profile.fullName || roleSubtitle}
      subtitle={roleSubtitle}
      contextLink={`?screen=${currentRole === 'patient' ? 'patient-dashboard' : `${currentRole}-dashboard`}`}
      contextLabel="Back to Dashboard"
    >
      <PageHeader
        title="Profile & Settings"
        description={currentRole === 'admin' ? 'Manage your clinic administrator profile and security preferences.' : currentRole === 'doctor' ? 'Manage your clinician profile, schedule alerts, and account security.' : currentRole === 'receptionist' ? 'Manage your front-desk profile, queue alerts, and account security.' : 'Manage your patient profile, appointment alerts, and account security.'}
      />
      {!demoMode && <p className="inline-notice" role="status">Email and phone changes require contact re-verification. Notification preferences and active-session controls are preview-only until their account APIs are connected.</p>}

      <div className="settings-stack">
        <Card className="panel settings-card" id="profile">
          <form onSubmit={saveProfile}>
            <div className="panel__heading">
              <div>
                <h2>Profile Information</h2>
              <p>Your ClinicFlow identity and contact details</p>
              </div>

              {isEditingProfile ? (
                <div className="admin-actions">
                  <Button
                    size="small"
                    variant="secondary"
                    onClick={() => {
                      setProfile({ ...roleProfile, fullName: authUser?.full_name || roleProfile.fullName, email: authUser?.email || roleProfile.email, phone: authUser?.phone_number || authUser?.phone || roleProfile.phone });
                      setIsEditingProfile(false);
                      setProfileMessage('');
                    }}
                  >
                    Cancel
                  </Button>
                  <Button size="small" type="submit" disabled={profileSaving}>
                    {profileSaving ? 'Saving…' : 'Save Profile'}
                  </Button>
                </div>
              ) : (
                <Button
                  size="small"
                  disabled={profileSaving}
                  onClick={() => {
                    setIsEditingProfile(true);
                    setProfileMessage('');
                  }}
                  icon={<Icon name="user" size={15} />}
                >
                  Edit Profile
                </Button>
              )}
            </div>

            <div className="profile-identity">
              <span className="avatar avatar--photo">
                {initials}
                <button
                  type="button"
                  aria-label="Change profile photo"
                  title="Change profile photo"
                  onClick={() =>
                    setProfileMessage(
                      'Photo upload is not connected in this frontend demo.'
                    )
                  }
                >
                  <Icon name="plus" size={12} />
                </button>
              </span>

              <div>
                <strong>
                  {profile.fullName}
                  <Badge tone="success">{profile.role}</Badge>
                </strong>
                <small>{profile.idLabel}: {profile.id} · Member since {profile.memberSince}</small>
              </div>
            </div>

            <div className="profile-fields">
              <Field
                id="settings-full-name"
                label="Full Name"
                value={profile.fullName}
                readOnly={!isEditingProfile}
                required={isEditingProfile}
                onChange={(event) =>
                  updateProfile('fullName', event.target.value)
                }
              />

              <Field
                id="settings-email"
                label="Email Address"
                type="email"
                value={profile.email}
                readOnly={!isEditingProfile || !demoMode}
                required={isEditingProfile && demoMode}
                onChange={(event) =>
                  updateProfile('email', event.target.value)
                }
              />

              <Field
                id="settings-phone"
                label="Phone Number"
                type="tel"
                value={profile.phone}
                readOnly={!isEditingProfile || !demoMode}
                required={isEditingProfile && demoMode}
                onChange={(event) =>
                  updateProfile('phone', event.target.value)
                }
              />

              <Field
                id="settings-role"
                label="Account Role"
                value={profile.role}
                readOnly
              />
            </div>

            {profileMessage && (
              <p className="form-alert" role="status" aria-live="polite">
                {profileMessage}
              </p>
            )}
          </form>
        </Card>

        <Card className="panel settings-card" id="password">
          <div className="panel__heading">
            <div>
              <h2>Change Password</h2>
              <p>
                Use a new password with at least 12 characters.
              </p>
            </div>
          </div>

          <form
            onSubmit={updatePassword}
            className="password-settings-form"
          >
            <Field
              id="current-password"
              label="Current Password"
              type="password"
              name="currentPassword"
              placeholder="Enter current password"
              autoComplete="current-password"
              required
            />

            <Field
              id="new-password"
              label="New Password"
              type="password"
              name="newPassword"
              placeholder="Min. 12 characters"
              autoComplete="new-password"
              minLength={12}
              required
            />

            <Field
              id="confirm-password"
              label="Confirm New Password"
              type="password"
              name="confirmPassword"
              placeholder="Re-enter password"
              autoComplete="new-password"
              minLength={12}
              required
            />

            <div className="password-settings-form__action">
            <Button
                type="submit"
              disabled={passwordSaving}
                icon={<Icon name="lock" size={15} />}
              >
                {passwordSaving ? 'Updating…' : 'Update Password'}
              </Button>
            </div>

            {passwordMessage && (
              <p className="form-alert" role="status" aria-live="polite">
                {passwordMessage}
              </p>
            )}
          </form>
        </Card>

        <Card className="panel settings-card" id="notifications">
          <div className="panel__heading">
            <div>
              <h2>Notification Preferences</h2>
              <p>
                Choose how ClinicFlow updates you about appointments and queue
                status.
              </p>
            </div>
          </div>

          <div className="preference-list">
            {preferences.map((preference, index) => (
              <label className="preference-row" key={preference.title}>
                <span>
                  <strong>{preference.title}</strong>
                  <small>{preference.detail}</small>
                </span>
                <input
                  type="checkbox"
                  checked={preference.enabled}
              onChange={() => togglePreference(index)}
              disabled={!demoMode}
                  aria-label={preference.title}
                />
              </label>
            ))}
          </div>

          <div className="settings-card__action">
            <Button
              variant="secondary"
              disabled={!demoMode}
              onClick={() =>
                setPreferenceMessage(
                  'Preferences saved in this demo only. They are not sent to a backend.'
                )
              }
            >
              Save Preferences
            </Button>
          </div>

          {preferenceMessage && (
            <p className="form-alert" role="status" aria-live="polite">
              {preferenceMessage}
            </p>
          )}
        </Card>

        <Card className="panel settings-card" id="security">
          <div className="panel__heading">
            <div>
              <h2>Account Security</h2>
              <p>
                Manage two-factor authentication and active sessions for your
                account.
              </p>
            </div>
          </div>

          <div className="security-row">
            <span className="security-row__icon security-row__icon--green">
              <Icon name="shield" size={19} />
            </span>

            <span>
              <strong>
                Two-Factor Authentication (2FA)
                <Badge tone={demoMode ? 'success' : 'neutral'}>{demoMode ? 'Demo' : 'Not connected'}</Badge>
              </strong>
              <small>
                {demoMode ? `Verification destination: ${profile.phone.replace(/\d(?=\d{2})/g, '•')}` : 'Verification status will be loaded from the account security API.'}
              </small>
            </span>

            <Button
              size="small"
              variant="secondary"
              disabled={!demoMode}
              onClick={() =>
                setSecurityMessage(
                  '2FA management is not connected in this frontend demo.'
                )
              }
            >
              Manage 2FA
            </Button>
          </div>

          <div className="security-row">
            <span className="security-row__icon">
              <Icon name="user" size={18} />
            </span>

            <span>
              <strong>Active Sessions</strong>
              <small>{demoMode ? 'Current browser session · Active now' : 'Session status will load from the account security API.'}</small>
            </span>

            <Button
              size="small"
              variant="secondary"
              disabled={!demoMode}
              onClick={() =>
                setSecurityMessage(
                  'Session management is not connected in this frontend demo.'
                )
              }
            >
              Sign Out Other Devices
            </Button>
          </div>

          {securityMessage && (
            <p className="form-alert" role="status" aria-live="polite">
              {securityMessage}
            </p>
          )}
        </Card>

        <Card className="settings-logout">
          <div>
            <strong>Sign out of ClinicFlow</strong>
            <small>End your current session on this browser.</small>
          </div>

          <Button
            variant="danger"
            onClick={handleLogout}
            icon={<Icon name="logout" size={15} />}
          >
            Logout
          </Button>
        </Card>
      </div>
    </DashboardLayout>
  );
}
