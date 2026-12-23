import React, { useState } from 'react';
import { ArrowRight, Eye, EyeOff, Leaf, LoaderCircle, ShieldCheck } from 'lucide-react';
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';

function getReturnPath(location) {
  const from = location.state?.from;
  const path = from
    ? `${from.pathname || ''}${from.search || ''}${from.hash || ''}`
    : '/';
  return path.startsWith('/') && !path.startsWith('//') && !path.startsWith('/login')
    ? path
    : '/';
}

export default function LoginPage() {
  const { authenticated, loading, login, sessionError } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const returnPath = getReturnPath(location);

  if (loading) {
    return (
      <main className="login-shell" aria-busy="true">
        <p role="status">Checking your session...</p>
      </main>
    );
  }

  if (authenticated) return <Navigate to={returnPath} replace />;

  const handleSubmit = async (event) => {
    event.preventDefault();
    setSubmitting(true);
    setError('');
    try {
      await login(email, password);
      navigate(returnPath, { replace: true });
    } catch (loginError) {
      setError(loginError.message);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <main className="login-shell">
      <section className="login-visual" aria-label="Wildlife conservation">
        <div className="login-visual-shade" />
        <Link className="login-brand" to="/about" aria-label="About Ghost Population Intelligence">
          <span className="login-brand-mark"><Leaf size={19} aria-hidden="true" /></span>
          <span className="login-brand-copy">
            <strong>Ghost Population</strong>
            <small>Intelligence</small>
          </span>
        </Link>
        <div className="login-visual-copy">
          <p className="login-visual-eyebrow">Wildlife cannot be replaced.</p>
          <h2>Their future.<br /><em>Our responsibility.</em></h2>
          <p className="login-visual-subtitle">
            Intelligence that connects the dots.<br />
            Action that keeps the wild alive.
          </p>
        </div>
        <div className="login-visual-footer">
          <span className="login-status-dot" />
          <span>Conservation intelligence workspace</span>
          <span className="login-visual-divider" />
          <span>Protecting the unseen</span>
        </div>
      </section>

      <section className="login-panel" aria-labelledby="login-title">
        <div className="login-card">
          <div className="login-heading">
            <p className="login-kicker"><span /> The conservation workspace</p>
            <h1 id="login-title">Welcome back.</h1>
            <p>Sign in to your intelligence workspace.</p>
          </div>

          {(error || sessionError) && (
            <div className="login-error" role="alert">
              {error || sessionError}
            </div>
          )}

          <form className="login-form" onSubmit={handleSubmit}>
            <div className="login-field">
              <label htmlFor="login-email">Email</label>
              <input
                id="login-email"
                name="email"
                type="email"
                autoComplete="username"
                autoCapitalize="none"
                spellCheck="false"
                maxLength={254}
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                required
              />
            </div>

            <div className="login-field">
              <label htmlFor="login-password">Password</label>
              <div className="login-password-wrap">
                <input
                  id="login-password"
                  name="password"
                  type={showPassword ? 'text' : 'password'}
                  autoComplete="current-password"
                  maxLength={1024}
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                  required
                />
                <button
                  type="button"
                  className="login-password-toggle"
                  onClick={() => setShowPassword((visible) => !visible)}
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                  aria-pressed={showPassword}
                >
                  {showPassword
                    ? <EyeOff size={17} aria-hidden="true" />
                    : <Eye size={17} aria-hidden="true" />}
                </button>
              </div>
            </div>

            <button className="login-submit" type="submit" disabled={submitting}>
              {submitting && <LoaderCircle size={17} className="login-spinner" aria-hidden="true" />}
              {submitting
                ? 'Signing in…'
                : <>Enter command center <ArrowRight size={17} aria-hidden="true" /></>}
            </button>
          </form>

          <div className="login-security-note">
            <ShieldCheck size={15} aria-hidden="true" />
            <span>Authenticated access only</span>
            <span className="login-security-divider">·</span>
            <span>Secure session</span>
          </div>
          <Link className="login-back-link" to="/about">Learn about the mission</Link>
        </div>
      </section>
    </main>
  );
}
