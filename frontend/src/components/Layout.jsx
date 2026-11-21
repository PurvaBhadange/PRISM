import React from 'react';
import { NavLink } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import ChangePasswordModal from '../pages/ChangePasswordModal';

export default function Layout({ children }) {
  const { user, logout } = useAuth();

  return (
    <div className="min-h-screen flex flex-col bg-slate-50 text-slate-900 overflow-x-hidden">
      {/* Forced Password Reset if required */}
      {user && user.must_change_password && <ChangePasswordModal />}

      {/* Top Header / Navigation Bar */}
      <header className="border-b border-slate-200 bg-white sticky top-0 z-40">
        <div className="max-w-7xl mx-auto px-3 sm:px-6 lg:px-8">
          <div className="flex justify-between items-center h-14">
            <div className="flex items-center space-x-3 sm:space-x-6">
              <span className="font-semibold text-slate-900 tracking-tight text-base flex items-center shrink-0">
                <span className="w-2 h-2 rounded-full bg-red-600 mr-2"></span>
                PRISM
                <span className="hidden sm:inline text-xs font-normal text-slate-500 ml-2 border-l border-slate-200 pl-2">
                  Transaction Surveillance
                </span>
              </span>
              <nav className="hidden md:flex space-x-1 text-sm font-medium">
                <NavLink
                  to="/"
                  end
                  className={({ isActive }) =>
                    `px-3 py-1.5 rounded-md ${
                      isActive ? 'bg-slate-100 text-slate-900' : 'text-slate-600 hover:text-slate-900 hover:bg-slate-50'
                    }`
                  }
                >
                  Dashboard
                </NavLink>
                <NavLink
                  to="/alerts"
                  className={({ isActive }) =>
                    `px-3 py-1.5 rounded-md ${
                      isActive ? 'bg-slate-100 text-slate-900' : 'text-slate-600 hover:text-slate-900 hover:bg-slate-50'
                    }`
                  }
                >
                  Alerts Queue
                </NavLink>
                <NavLink
                  to="/incidents"
                  className={({ isActive }) =>
                    `px-3 py-1.5 rounded-md ${
                      isActive ? 'bg-slate-100 text-slate-900' : 'text-slate-600 hover:text-slate-900 hover:bg-slate-50'
                    }`
                  }
                >
                  Incidents
                </NavLink>
                <NavLink
                  to="/audit"
                  className={({ isActive }) =>
                    `px-3 py-1.5 rounded-md ${
                      isActive ? 'bg-slate-100 text-slate-900' : 'text-slate-600 hover:text-slate-900 hover:bg-slate-50'
                    }`
                  }
                >
                  Audit Trail
                </NavLink>
                <NavLink
                  to="/model-card"
                  className={({ isActive }) =>
                    `px-3 py-1.5 rounded-md ${
                      isActive ? 'bg-slate-100 text-slate-900' : 'text-slate-600 hover:text-slate-900 hover:bg-slate-50'
                    }`
                  }
                >
                  Model & Limitations
                </NavLink>
                {user?.role === 'admin' && (
                  <NavLink
                    to="/admin/users"
                    className={({ isActive }) =>
                      `px-3 py-1.5 rounded-md ${
                        isActive ? 'bg-slate-100 text-slate-900 font-semibold' : 'text-slate-600 hover:text-slate-900 hover:bg-slate-50'
                      }`
                    }
                  >
                    Users
                  </NavLink>
                )}
              </nav>
            </div>
            <div className="flex items-center space-x-2 sm:space-x-3 text-xs shrink-0">
              <span className="hidden lg:inline-flex items-center px-2 py-0.5 rounded bg-slate-100 text-slate-700 font-mono">
                Model: XGB_NoType_Seed_0 (Operational)
              </span>
              {user && (
                <div className="flex items-center space-x-1.5 sm:space-x-2 pl-2 sm:pl-3 border-l border-slate-200">
                  <span className="font-mono text-slate-700 font-medium truncate max-w-[70px] sm:max-w-[120px]">
                    {user.username}
                  </span>
                  <span
                    className={`inline-flex items-center px-1.5 py-0.5 rounded text-[10px] font-semibold uppercase tracking-wider ${
                      user.role === 'admin'
                        ? 'bg-purple-100 text-purple-800'
                        : user.role === 'analyst'
                        ? 'bg-blue-100 text-blue-800'
                        : 'bg-slate-100 text-slate-600'
                    }`}
                  >
                    {user.role}
                  </span>
                  <button
                    onClick={logout}
                    className="text-xs text-slate-500 hover:text-slate-900 ml-0.5 px-1 py-0.5 rounded hover:bg-slate-100"
                    title="Sign out"
                  >
                    Logout
                  </button>
                </div>
              )}
            </div>
          </div>
        </div>

        {/* Mobile Horizontal Navigation Row (<= md) */}
        <div className="md:hidden flex space-x-1 overflow-x-auto px-3 py-1.5 border-t border-slate-100 text-xs font-medium bg-slate-50/60 no-scrollbar">
          <NavLink
            to="/"
            end
            className={({ isActive }) =>
              `px-2.5 py-1 rounded whitespace-nowrap ${
                isActive ? 'bg-slate-900 text-white' : 'text-slate-600 hover:text-slate-900 hover:bg-slate-100'
              }`
            }
          >
            Dashboard
          </NavLink>
          <NavLink
            to="/alerts"
            className={({ isActive }) =>
              `px-2.5 py-1 rounded whitespace-nowrap ${
                isActive ? 'bg-slate-900 text-white' : 'text-slate-600 hover:text-slate-900 hover:bg-slate-100'
              }`
            }
          >
            Alerts
          </NavLink>
          <NavLink
            to="/incidents"
            className={({ isActive }) =>
              `px-2.5 py-1 rounded whitespace-nowrap ${
                isActive ? 'bg-slate-900 text-white' : 'text-slate-600 hover:text-slate-900 hover:bg-slate-100'
              }`
            }
          >
            Incidents
          </NavLink>
          <NavLink
            to="/audit"
            className={({ isActive }) =>
              `px-2.5 py-1 rounded whitespace-nowrap ${
                isActive ? 'bg-slate-900 text-white' : 'text-slate-600 hover:text-slate-900 hover:bg-slate-100'
              }`
            }
          >
            Audit
          </NavLink>
          <NavLink
            to="/model-card"
            className={({ isActive }) =>
              `px-2.5 py-1 rounded whitespace-nowrap ${
                isActive ? 'bg-slate-900 text-white' : 'text-slate-600 hover:text-slate-900 hover:bg-slate-100'
              }`
            }
          >
            Model
          </NavLink>
          {user?.role === 'admin' && (
            <NavLink
              to="/admin/users"
              className={({ isActive }) =>
                `px-2.5 py-1 rounded whitespace-nowrap ${
                  isActive ? 'bg-slate-900 text-white' : 'text-slate-600 hover:text-slate-900 hover:bg-slate-100'
                }`
              }
            >
              Users
            </NavLink>
          )}
        </div>
      </header>

      {/* Main Content Area */}
      <main className="flex-1 max-w-7xl w-full mx-auto px-3 sm:px-6 lg:px-8 py-5 sm:py-6 overflow-x-hidden">
        {children}
      </main>

      {/* Footer / Regulatory Notice */}
      <footer className="border-t border-slate-200 bg-white py-4 text-xs text-slate-500">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 flex flex-col md:flex-row justify-between items-center gap-2">
          <div>
            PRISM is a periodic batch surveillance system. Scores and narratives indicate topological risk anomalies, not legal proof of guilt.
          </div>
          <div className="font-mono text-slate-400">
            Mandatory: Requires human analyst review
          </div>
        </div>
      </footer>
    </div>
  );
}
