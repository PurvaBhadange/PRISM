import React, { useState, useEffect } from 'react';
import { useNavigate, useLocation } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';

export default function LoginPage() {
  const { user, login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [errorMsg, setErrorMsg] = useState('');
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    const params = new URLSearchParams(location.search);
    if (params.get('expired') === '1') {
      setErrorMsg('Session expired. Please sign in again.');
    }
  }, [location.search]);

  useEffect(() => {
    if (user && !user.must_change_password) {
      const from = location.state?.from?.pathname || '/';
      navigate(from, { replace: true });
    }
  }, [user, navigate, location.state]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!username.trim() || !password) {
      setErrorMsg('Username and password are required.');
      return;
    }

    setSubmitting(true);
    setErrorMsg('');

    try {
      await login(username.trim(), password);
    } catch (err) {
      if (err.status === 429) {
        setErrorMsg('Too many failed attempts. Account or IP temporarily locked for 15 minutes.');
      } else if (err.status === 401) {
        setErrorMsg('Invalid username or password.');
      } else {
        setErrorMsg(err.message || 'Authentication failed. Please verify credentials.');
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-slate-100 px-4 py-12">
      <div className="max-w-md w-full bg-white rounded-lg border border-slate-300 shadow-sm p-8">
        <div className="mb-6">
          <div className="flex items-center space-x-2">
            <span className="w-2.5 h-2.5 rounded-full bg-red-600"></span>
            <span className="font-semibold text-lg tracking-tight text-slate-900">PRISM</span>
            <span className="text-xs text-slate-500 border-l border-slate-300 pl-2">
              Transaction Surveillance
            </span>
          </div>
          <h1 className="text-xl font-bold text-slate-900 mt-4 tracking-tight">Sign In</h1>
          <p className="text-xs text-slate-500 mt-1">
            Institutional authentication required. All activity is logged and monitored.
          </p>
        </div>

        {errorMsg && (
          <div className="mb-4 p-3 bg-red-50 border border-red-200 rounded text-xs text-red-700 leading-relaxed">
            {errorMsg}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">
              Username
            </label>
            <input
              type="text"
              autoComplete="username"
              required
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              className="w-full px-3 py-2 text-sm border border-slate-300 rounded focus:outline-none focus:ring-1 focus:ring-slate-800 focus:border-slate-800 bg-white"
              placeholder="e.g. analyst_demo"
              disabled={submitting}
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 uppercase tracking-wider mb-1">
              Password
            </label>
            <input
              type="password"
              autoComplete="current-password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full px-3 py-2 text-sm border border-slate-300 rounded focus:outline-none focus:ring-1 focus:ring-slate-800 focus:border-slate-800 bg-white font-mono"
              placeholder="••••••••••••"
              disabled={submitting}
            />
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="w-full mt-2 py-2 px-4 bg-slate-900 hover:bg-slate-800 text-white text-sm font-medium rounded transition-colors disabled:opacity-50"
          >
            {submitting ? 'Verifying...' : 'Sign In'}
          </button>
        </form>

        <div className="mt-6 pt-4 border-t border-slate-200 text-center">
          <p className="text-xs text-slate-500">
            Internal Surveillance System &bull; Unauthorized Access Prohibited
          </p>
        </div>
      </div>
    </div>
  );
}
