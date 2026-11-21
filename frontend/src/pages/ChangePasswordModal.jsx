import React, { useState } from 'react';
import { useAuth } from '../context/AuthContext';

export default function ChangePasswordModal() {
  const { user, changePassword, logout } = useAuth();
  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [errorMsg, setErrorMsg] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!currentPassword || !newPassword) {
      setErrorMsg('All fields are required.');
      return;
    }
    if (newPassword.length < 12 || newPassword.length > 128) {
      setErrorMsg('New password must be between 12 and 128 characters.');
      return;
    }
    if (newPassword === currentPassword) {
      setErrorMsg('New password cannot be the same as the current password.');
      return;
    }
    if (newPassword !== confirmPassword) {
      setErrorMsg('New passwords do not match.');
      return;
    }

    setSubmitting(true);
    setErrorMsg('');

    try {
      await changePassword(currentPassword, newPassword);
    } catch (err) {
      setErrorMsg(err.message || 'Failed to update password.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 backdrop-blur-sm p-4">
      <div className="max-w-md w-full bg-white rounded-lg border border-slate-300 shadow-xl p-6">
        <div className="mb-4">
          <div className="inline-flex items-center px-2 py-0.5 rounded text-xs font-semibold bg-amber-100 text-amber-800 mb-2">
            Password Update Required
          </div>
          <h2 className="text-lg font-bold text-slate-900">Mandatory Credential Reset</h2>
          <p className="text-xs text-slate-600 mt-1">
            Your account ({user?.username}) requires a password change before continuing.
          </p>
        </div>

        {errorMsg && (
          <div className="mb-4 p-3 bg-red-50 border border-red-200 rounded text-xs text-red-700">
            {errorMsg}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-3">
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Current Temporary Password
            </label>
            <input
              type="password"
              required
              value={currentPassword}
              onChange={(e) => setCurrentPassword(e.target.value)}
              className="w-full px-3 py-1.5 text-sm border border-slate-300 rounded font-mono focus:outline-none focus:ring-1 focus:ring-slate-800"
              disabled={submitting}
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              New Password (min 12 characters)
            </label>
            <input
              type="password"
              required
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              className="w-full px-3 py-1.5 text-sm border border-slate-300 rounded font-mono focus:outline-none focus:ring-1 focus:ring-slate-800"
              disabled={submitting}
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Confirm New Password
            </label>
            <input
              type="password"
              required
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              className="w-full px-3 py-1.5 text-sm border border-slate-300 rounded font-mono focus:outline-none focus:ring-1 focus:ring-slate-800"
              disabled={submitting}
            />
          </div>

          <div className="pt-2 flex justify-between items-center">
            <button
              type="button"
              onClick={logout}
              className="text-xs text-slate-500 hover:text-slate-800 underline"
            >
              Sign Out
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="py-1.5 px-4 bg-slate-900 hover:bg-slate-800 text-white text-xs font-medium rounded transition-colors disabled:opacity-50"
            >
              {submitting ? 'Updating...' : 'Set Password'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
