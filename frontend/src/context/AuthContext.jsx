import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import { api, setCsrfToken } from '../services/api';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [authError, setAuthError] = useState(null);

  const refreshUser = useCallback(async () => {
    try {
      const res = await api.getMe();
      setUser(res.user);
      if (res.csrf_token) {
        setCsrfToken(res.csrf_token);
      }
      setAuthError(null);
      return res.user;
    } catch (err) {
      setUser(null);
      setCsrfToken('');
      if (err.status !== 401) {
        setAuthError(err.message);
      }
      return null;
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshUser();
  }, [refreshUser]);

  const login = async (username, password) => {
    setLoading(true);
    setAuthError(null);
    try {
      const res = await api.login({ username, password });
      setUser(res.user);
      if (res.csrf_token) {
        setCsrfToken(res.csrf_token);
      }
      return res.user;
    } catch (err) {
      setAuthError(err.message || 'Login failed');
      throw err;
    } finally {
      setLoading(false);
    }
  };

  const logout = async () => {
    try {
      await api.logout();
    } catch (_) {
      // Ignore network errors on logout
    } finally {
      setUser(null);
      setCsrfToken('');
      window.location.href = '/login';
    }
  };

  const changePassword = async (currentPassword, newPassword) => {
    const res = await api.changePassword({
      current_password: currentPassword,
      new_password: newPassword,
    });
    setUser(res.user);
    if (res.csrf_token) {
      setCsrfToken(res.csrf_token);
    }
    return res.user;
  };

  const value = {
    user,
    loading,
    authError,
    login,
    logout,
    changePassword,
    refreshUser,
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
}
