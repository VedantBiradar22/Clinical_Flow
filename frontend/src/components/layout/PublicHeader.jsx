import { useState } from 'react';
import ClinicLogo from '../brand/ClinicLogo.jsx';
import Button from '../ui/Button.jsx';
import Icon from '../ui/Icon.jsx';

const links = [
  { label: 'Home', href: '#top' },
  { label: 'Features', href: '#features' },
  { label: 'How It Works', href: '#how-it-works' },
  { label: 'About', href: '#about' },
];

export default function PublicHeader() {
  const [menuOpen, setMenuOpen] = useState(false);

  return (
    <header className="site-header">
      <div className="container site-header__inner">
        <ClinicLogo />
        <nav className="site-nav" aria-label="Main navigation">
          {links.map((link) => <a key={link.href} href={link.href}>{link.label}</a>)}
        </nav>
        <div className="site-header__actions">
          <a className="site-header__login" href="?screen=login">Login</a>
          <Button href="?screen=register" size="small">Get Started</Button>
        </div>
        <button
          className="mobile-menu"
          type="button"
          aria-label={menuOpen ? 'Close navigation menu' : 'Open navigation menu'}
          aria-expanded={menuOpen}
          aria-controls="mobile-navigation"
          onClick={() => setMenuOpen((open) => !open)}
        >
          <Icon name={menuOpen ? 'close' : 'menu'} size={21} />
        </button>
      </div>
      {menuOpen && (
        <nav className="mobile-nav-panel container" id="mobile-navigation" aria-label="Mobile navigation">
          {links.map((link) => <a key={link.href} href={link.href} onClick={() => setMenuOpen(false)}>{link.label}</a>)}
          <div className="mobile-nav-panel__actions">
            <a href="?screen=login" onClick={() => setMenuOpen(false)}>Login</a>
            <Button href="?screen=register" size="small" onClick={() => setMenuOpen(false)}>Get Started</Button>
          </div>
        </nav>
      )}
    </header>
  );
}
