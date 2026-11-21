import React, { useState, useEffect, useCallback } from 'react';
import { api } from '../services/api';

export default function AdminUsersPage() {
  const [users, setUsers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState('');
  const [successMsg, setSuccessMsg] = useState('');

  // Create User Modal State
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [newUsername, setNewUsername] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [newRole, setNewRole] = useState('analyst');
  const [createSubmitting, setCreateSubmitting] = useState(false);

  // Reset Password Modal State
  const [resetTargetUser, setResetTargetUser] = useState(null);
  const [resetPasswordVal, setResetPasswordVal] = useState('');
  const [resetSubmitting, setResetSubmitting] = useState(false);

  const fetchUsers = useCallback(async () => {
    try {
      setLoading(true);
      const res = await api.getUsers();
      setUsers(res);
      setErrorMsg('');
    } catch (err) {
      setErrorMsg(err.message || 'Failed to load users list.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchUsers();
  }, [fetchUsers]);

  const handleCreateUser = async (e) => {
    e.preventDefault();
    if (!newUsername.trim() || !newPassword) {
      setErrorMsg('Username and initial password are required.');
      return;
    }
    setCreateSubmitting(true);
    setErrorMsg('');
    try {
      await api.createUser({
        username: newUsername.trim(),
        password: newPassword,
        role: newRole,
        must_change_password: true,
      });
      setSuccessMsg(`User ${newUsername.trim()} created successfully.`);
      setShowCreateModal(false);
      setNewUsername('');
      setNewPassword('');
      setNewRole('analyst');
      await fetchUsers();
    } catch (err) {
      setErrorMsg(err.message || 'Failed to create user.');
    } finally {
      setCreateSubmitting(false);
    }
  };

  const handleRoleChange = async (userId, targetRole) => {
    setErrorMsg('');
    setSuccessMsg('');
    try {
      await api.updateUser(userId, { role: targetRole });
      setSuccessMsg(`User role updated to ${targetRole}.`);
      await fetchUsers();
    } catch (err) {
      setErrorMsg(err.message || 'Failed to update user role.');
    }
  };

  const handleToggleActive = async (user) => {
    setErrorMsg('');
    setSuccessMsg('');
    const newActiveState = !user.is_active;
    try {
      await api.updateUser(user.id, { is_active: newActiveState });
      setSuccessMsg(`User ${user.username} ${newActiveState ? 'activated' : 'disabled'}.`);
      await fetchUsers();
    } catch (err) {
      setErrorMsg(err.message || 'Failed to update user status.');
    }
  };

  const handleResetPassword = async (e) => {
    e.preventDefault();
    if (!resetPasswordVal || !resetTargetUser) return;
    setResetSubmitting(true);
    setErrorMsg('');
    try {
      await api.updateUser(resetTargetUser.id, {
        password: resetPasswordVal,
        must_change_password: true,
      });
      setSuccessMsg(`Password reset for ${resetTargetUser.username}. Forced reset enabled.`);
      setResetTargetUser(null);
      setResetPasswordVal('');
      await fetchUsers();
    } catch (err) {
      setErrorMsg(err.message || 'Failed to reset password.');
    } finally {
      setResetSubmitting(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 border-b border-slate-200 pb-4">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-slate-900">User Administration</h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Manage authenticated surveillance system operators, roles, and credential lifecycles.
          </p>
        </div>
        <div>
          <button
            onClick={() => setShowCreateModal(true)}
            className="inline-flex items-center px-3 py-1.5 bg-slate-900 hover:bg-slate-800 text-white text-xs font-medium rounded transition-colors"
          >
            + Create New User
          </button>
        </div>
      </div>

      {/* Notifications */}
      {errorMsg && (
        <div className="p-3 bg-red-50 border border-red-200 rounded text-xs text-red-700">
          {errorMsg}
        </div>
      )}
      {successMsg && (
        <div className="p-3 bg-emerald-50 border border-emerald-200 rounded text-xs text-emerald-800">
          {successMsg}
        </div>
      )}

      {/* Users Table */}
      <div className="bg-white border border-slate-200 rounded-lg shadow-sm overflow-hidden">
        <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
          <thead className="bg-slate-50 text-slate-600 font-semibold uppercase tracking-wider">
            <tr>
              <th className="px-4 py-3">User</th>
              <th className="px-4 py-3">Role</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3">Password State</th>
              <th className="px-4 py-3">Created</th>
              <th className="px-4 py-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {loading ? (
              <tr>
                <td colSpan="6" className="px-4 py-8 text-center text-slate-500">
                  Loading users...
                </td>
              </tr>
            ) : users.length === 0 ? (
              <tr>
                <td colSpan="6" className="px-4 py-8 text-center text-slate-500">
                  No users registered.
                </td>
              </tr>
            ) : (
              users.map((u) => (
                <tr key={u.id} className="hover:bg-slate-50/60 transition-colors">
                  <td className="px-4 py-3 font-mono font-medium text-slate-900">
                    {u.username}
                  </td>
                  <td className="px-4 py-3">
                    <select
                      value={u.role}
                      onChange={(e) => handleRoleChange(u.id, e.target.value)}
                      className="border border-slate-300 rounded px-2 py-1 text-xs bg-white text-slate-800 font-medium focus:ring-1 focus:ring-slate-800"
                    >
                      <option value="viewer">viewer</option>
                      <option value="analyst">analyst</option>
                      <option value="admin">admin</option>
                    </select>
                  </td>
                  <td className="px-4 py-3">
                    {u.is_active ? (
                      <span className="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium bg-emerald-50 text-emerald-700 border border-emerald-200">
                        Active
                      </span>
                    ) : (
                      <span className="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium bg-rose-50 text-rose-700 border border-rose-200">
                        Disabled
                      </span>
                    )}
                  </td>
                  <td className="px-4 py-3 text-slate-600">
                    {u.must_change_password ? (
                      <span className="text-amber-600 font-medium">Reset Required</span>
                    ) : (
                      <span className="text-slate-400">Normal</span>
                    )}
                  </td>
                  <td className="px-4 py-3 text-slate-500 font-mono text-[11px]">
                    {u.created_at ? u.created_at.replace('T', ' ').substring(0, 16) : '—'}
                  </td>
                  <td className="px-4 py-3 text-right space-x-2">
                    <button
                      onClick={() => setResetTargetUser(u)}
                      className="text-xs text-slate-600 hover:text-slate-900 underline"
                    >
                      Reset Password
                    </button>
                    <span className="text-slate-300">|</span>
                    <button
                      onClick={() => handleToggleActive(u)}
                      className={`text-xs ${
                        u.is_active
                          ? 'text-rose-600 hover:text-rose-800'
                          : 'text-emerald-600 hover:text-emerald-800'
                      } underline`}
                    >
                      {u.is_active ? 'Disable' : 'Enable'}
                    </button>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {/* Create User Modal */}
      {showCreateModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 backdrop-blur-sm p-4">
          <div className="max-w-md w-full bg-white rounded-lg border border-slate-300 shadow-xl p-6">
            <h2 className="text-base font-bold text-slate-900 mb-1">Create Operator Account</h2>
            <p className="text-xs text-slate-500 mb-4">
              Provision a new user account with enforced security parameters.
            </p>

            <form onSubmit={handleCreateUser} className="space-y-3">
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">Username</label>
                <input
                  type="text"
                  required
                  value={newUsername}
                  onChange={(e) => setNewUsername(e.target.value)}
                  placeholder="e.g. j_doe"
                  className="w-full px-3 py-1.5 text-xs border border-slate-300 rounded focus:ring-1 focus:ring-slate-800"
                  disabled={createSubmitting}
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">
                  Temporary Password (min 12 chars)
                </label>
                <input
                  type="password"
                  required
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  placeholder="••••••••••••"
                  className="w-full px-3 py-1.5 text-xs border border-slate-300 rounded font-mono focus:ring-1 focus:ring-slate-800"
                  disabled={createSubmitting}
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">Assigned Role</label>
                <select
                  value={newRole}
                  onChange={(e) => setNewRole(e.target.value)}
                  className="w-full px-3 py-1.5 text-xs border border-slate-300 rounded focus:ring-1 focus:ring-slate-800 bg-white"
                  disabled={createSubmitting}
                >
                  <option value="viewer">Viewer (Read-only)</option>
                  <option value="analyst">Analyst (Triage & Decisions)</option>
                  <option value="admin">Admin (System & User Management)</option>
                </select>
              </div>

              <div className="pt-3 flex justify-end space-x-2">
                <button
                  type="button"
                  onClick={() => setShowCreateModal(false)}
                  className="px-3 py-1.5 text-xs text-slate-600 hover:text-slate-800 border border-slate-300 rounded"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={createSubmitting}
                  className="px-3 py-1.5 bg-slate-900 hover:bg-slate-800 text-white text-xs font-medium rounded transition-colors disabled:opacity-50"
                >
                  {createSubmitting ? 'Creating...' : 'Create User'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Reset Password Modal */}
      {resetTargetUser && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 backdrop-blur-sm p-4">
          <div className="max-w-md w-full bg-white rounded-lg border border-slate-300 shadow-xl p-6">
            <h2 className="text-base font-bold text-slate-900 mb-1">
              Reset Password: {resetTargetUser.username}
            </h2>
            <p className="text-xs text-slate-500 mb-4">
              Enter a new temporary password. The user will be required to change it at their next login.
            </p>

            <form onSubmit={handleResetPassword} className="space-y-3">
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">
                  New Temporary Password (min 12 chars)
                </label>
                <input
                  type="password"
                  required
                  value={resetPasswordVal}
                  onChange={(e) => setResetPasswordVal(e.target.value)}
                  placeholder="••••••••••••"
                  className="w-full px-3 py-1.5 text-xs border border-slate-300 rounded font-mono focus:ring-1 focus:ring-slate-800"
                  disabled={resetSubmitting}
                />
              </div>

              <div className="pt-3 flex justify-end space-x-2">
                <button
                  type="button"
                  onClick={() => setResetTargetUser(null)}
                  className="px-3 py-1.5 text-xs text-slate-600 hover:text-slate-800 border border-slate-300 rounded"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={resetSubmitting}
                  className="px-3 py-1.5 bg-slate-900 hover:bg-slate-800 text-white text-xs font-medium rounded transition-colors disabled:opacity-50"
                >
                  {resetSubmitting ? 'Resetting...' : 'Confirm Reset'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
