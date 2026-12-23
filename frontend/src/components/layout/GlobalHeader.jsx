import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { Menu, Search } from 'lucide-react';
import GlobalNavigation from './GlobalNavigation';
import { useAuth } from '../../context/AuthContext';

export default function GlobalHeader({ onOpenSearch, onOpenMobileMenu }) {
  const { authenticated, logout } = useAuth();
  const [logoutError, setLogoutError] = useState('');

  const handleLogout = async () => {
    setLogoutError('');
    try {
      await logout();
    } catch (error) {
      setLogoutError(error.message);
    }
  };

  return (
    <header className="top-nav ui-interactive">
      <Link to="/" className="brand-mark" style={{ textDecoration: 'none' }}>
        <span className="brand-dot" />
        <span>Ghost Population Intelligence</span>
      </Link>

      <GlobalNavigation />

      <div className="gpi-header-actions">
        {authenticated ? (
          <button type="button" className="gpi-icon-btn" onClick={handleLogout}>
            Sign out
          </button>
        ) : (
          <Link className="gpi-icon-btn" to="/login">Sign in</Link>
        )}
        <button
          type="button"
          className="gpi-icon-btn"
          onClick={onOpenSearch}
          aria-label="Search sites, species, and pages"
          title="Search (sites, species, pages)"
        >
          <Search size={15} />
          <span className="gpi-search-btn-label">Search</span>
        </button>

        <button
          type="button"
          className="gpi-icon-btn gpi-hamburger"
          onClick={onOpenMobileMenu}
          aria-label="Open navigation menu"
        >
          <Menu size={18} />
        </button>
      </div>
      {logoutError && <span className="gpi-auth-error" role="alert">{logoutError}</span>}
    </header>
  );
}
