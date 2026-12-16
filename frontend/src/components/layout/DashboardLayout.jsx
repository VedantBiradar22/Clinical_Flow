import '../../styles/dashboard.css';
import '../../styles/multiclinic.css';
import { useState } from 'react';
import ClinicLogo from '../brand/ClinicLogo.jsx';
import Icon from '../ui/Icon.jsx';
import { clearAuthSession } from '../../lib/apiClient.js';

const navigation = {
  patient: [
    ['Overview', 'patient-dashboard', 'menuGrid'],
    ['Book Appointment', 'booking', 'calendar'],
    ['My Appointments', 'patient-dashboard#appointments', 'clipboard'],
    ['Medical History', 'patient-medical-history', 'note'],
    ['My Profile', 'patient-dashboard#profile', 'user'],
    ['Settings', 'profile-settings', 'settings'],
  ],
  'patient-settings': [
    ['Overview', 'patient-dashboard', 'menuGrid'],
    ['Appointments', 'patient-dashboard#appointments', 'calendar'],
    ['Profile & Settings', 'profile-settings#profile', 'user'],
    ['Password', 'profile-settings#password', 'lock'],
    ['Notifications', 'profile-settings#notifications', 'bell'],
    ['Account Security', 'profile-settings#security', 'shield'],
  ],
  receptionist: [
    ['Dashboard', 'receptionist-dashboard', 'menuGrid'],
    ["Today's Appointments", 'receptionist-dashboard#appointments', 'calendar'],
    ['Patient Queue', 'queue', 'users'],
    ['Patients', 'patient-directory', 'user'],
    ['Doctors', 'doctor-directory', 'stethoscope'],
    ['Appointment History', 'appointment-management', 'history'],
    ['Settings', 'profile-settings', 'settings'],
  ],
  doctor: [
    ['Overview', 'doctor-dashboard', 'menuGrid'],
    ["Today's Appointments", 'doctor-dashboard#appointments', 'calendar'],
    ['Patient Queue', 'doctor-dashboard#appointments', 'users'],
    ['Patient Records', 'patient-record', 'clipboard'],
    ['Clinical Notes', 'clinical-notes', 'sparkle'],
    ['Settings', 'profile-settings', 'settings'],
  ],
  admin: [
    ['Clinic Overview', 'clinic-dashboard', 'menuGrid'],
    ['Doctors', 'doctor-directory', 'stethoscope'],
    ['Receptionists', 'receptionist-directory', 'user'],
    ['Patients', 'patient-directory', 'users'],
    ['Staff & Roles', 'staff-roles', 'user'],
    ['Appointments', 'appointment-management', 'calendar'],
    ['Analytics', 'admin-dashboard#reports', 'chart'],
    ['Audit Logs', 'audit-logs', 'history'],
    ['Clinic Settings', 'clinic-settings', 'settings'],
  ],
};

const route = (target) => {
  const [screen, section] = target.split('#');
  return `?screen=${screen}${section ? `#${section}` : ''}`;
};

export default function DashboardLayout({ role, active, userName, subtitle, searchPlaceholder, contextLink, contextLabel, navCounts = {}, children }) {
  const [menuOpen, setMenuOpen] = useState(false);
  const initials = userName.split(' ').map((part) => part[0]).slice(0, 2).join('').toUpperCase();
  const items = navigation[role] || navigation.patient;

  function handleLogout(event) {
    event.preventDefault();
    clearAuthSession();
    window.sessionStorage.removeItem('clinicflow-demo-role');
    window.location.assign('?screen=login');
  }

  return (
    <div className={`app-shell app-shell--${role}`}>
      <aside className={`app-sidebar${menuOpen ? ' app-sidebar--open' : ''}`}>
        <div className="app-sidebar__brand"><ClinicLogo /></div>
        <nav className="app-sidebar__nav" aria-label={`${role} navigation`}>
          {items.map(([label, target, icon]) => {
            const destination = target.split('#')[0];
            const section = target.split('#')[1] || '';
            const currentSection = window.location.hash.slice(1) || (role === 'patient-settings' && active === 'profile-settings' ? 'profile' : '');
            const isActive = active === destination && (section ? section === currentSection : !currentSection);
            return (
              <a key={label} href={route(target)} className={`app-nav-link${isActive ? ' app-nav-link--active' : ''}`} aria-current={isActive ? 'page' : undefined} onClick={() => setMenuOpen(false)}>
                <Icon name={icon} size={17} /><span>{label}</span>{Number(navCounts[label]) > 0 && <span className="app-nav-link__count">{navCounts[label]}</span>}
              </a>
            );
          })}
        </nav>
        <a className="app-sidebar__logout" href="?screen=login" onClick={handleLogout}><Icon name="logout" size={17} /> Logout</a>
      </aside>
      {menuOpen && <button className="sidebar-backdrop" type="button" aria-label="Close navigation" onClick={() => setMenuOpen(false)} />}
      <header className="app-topbar">
        <button className="app-menu-button" type="button" aria-label={menuOpen ? 'Close navigation' : 'Open navigation'} aria-expanded={menuOpen} onClick={() => setMenuOpen((open) => !open)}>
          <Icon name={menuOpen ? 'close' : 'menu'} size={20} />
        </button>
        {searchPlaceholder ? (
          <label className="app-search"><Icon name="search" size={17} /><span className="sr-only">Search</span><input placeholder={searchPlaceholder} /></label>
        ) : <a className="app-topbar__context" href={contextLink || `?screen=${active}`}>
          {contextLabel && <Icon name="arrowLeft" size={16} />}{contextLabel || subtitle}
        </a>}
        <div className="app-topbar__right">
          <button className="icon-button" type="button" aria-label="Notifications"><Icon name="bell" size={18} /><span className="notification-dot" /></button>
          <div className="app-user"><span className="app-user__avatar">{initials}</span><span><strong>{userName}</strong><small>{subtitle}</small></span></div>
        </div>
      </header>
      <main className="app-main">{children}</main>
    </div>
  );
}
