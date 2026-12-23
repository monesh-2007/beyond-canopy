import React, { createContext, useContext, useEffect, useState } from 'react';
import { api } from '../api/client';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [authenticated, setAuthenticated] = useState(false);
  const [loading, setLoading] = useState(true);
  const [sessionError, setSessionError] = useState('');

  useEffect(() => {
    let cancelled = false;
    const handleUnauthorized = () => setAuthenticated(false);
    window.addEventListener('gpi:unauthorized', handleUnauthorized);
    api
      .getAuthSession()
      .then(({ authenticated: hasSession }) => {
        if (!cancelled) setAuthenticated(hasSession);
      })
      .catch((error) => {
        if (!cancelled) setSessionError(error.message);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
      window.removeEventListener('gpi:unauthorized', handleUnauthorized);
    };
  }, []);

  const login = async (email, password) => {
    await api.login(email, password);
    setSessionError('');
    setAuthenticated(true);
  };

  const logout = async () => {
    await api.logout();
    setAuthenticated(false);
  };

  return (
    <AuthContext.Provider
      value={{ authenticated, loading, sessionError, login, logout }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error('useAuth must be used inside AuthProvider');
  return context;
}
