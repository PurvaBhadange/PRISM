import React, { useEffect, useState } from 'react';
import { useSearchParams, Link } from 'react-router-dom';
import { api } from '../services/api';
import { useAuth } from '../context/AuthContext';

export default function AuditLogPage() {
  const { user } = useAuth();
  const [searchParams, setSearchParams] = useSearchParams();
  const [logs, setLogs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [verifyStatus, setVerifyStatus] = useState(null);
  const [verifying, setVerifying] = useState(false);

  const alertId = searchParams.get('alert_id') || '';
  const incidentId = searchParams.get('incident_id') || '';

  const fetchLogs = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.getAuditLogs({
        alert_id: alertId || undefined,
        incident_id: incidentId || undefined,
      });
      setLogs(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchLogs();
  }, [alertId, incidentId]);

  const handleVerifyChain = async () => {
    setVerifying(true);
    setVerifyStatus(null);
    try {
      const res = await api.verifyAuditChain();
      setVerifyStatus(res);
    } catch (err) {
      setVerifyStatus({ valid: false, message: err.message });
    } finally {
      setVerifying(false);
    }
  };

  // Determine head hash
  const headHash = logs.length > 0 && logs[0].row_hash
    ? logs[0].row_hash
    : '0000000000000000000000000000000000000000000000000000000000000000 (GENESIS)';

  return (
    <div className="space-y-4 max-w-full overflow-x-hidden">
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-3">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Compliance Decision Audit Trail</h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Hash-chained HMAC-SHA256 ledger: every decision record cryptographically commits to the preceding row's hash. The current head hash below anchors the latest state.
          </p>
        </div>
        {user?.role === 'admin' && (
          <div>
            <button
              onClick={handleVerifyChain}
              disabled={verifying}
              className="px-3 py-1.5 bg-slate-900 hover:bg-slate-800 text-white text-xs font-mono rounded transition-colors disabled:opacity-50"
            >
              {verifying ? 'Verifying Hashes...' : 'Verify Chain Integrity'}
            </button>
          </div>
        )}
      </div>

      {/* Head Hash & Integrity Status Banner */}
      <div className="bg-slate-900 text-slate-100 rounded-md p-3.5 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 text-xs">
        <div className="space-y-1 min-w-0">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
            Chain Head Hash (HMAC-SHA256)
          </div>
          <div className="font-mono text-xs text-emerald-400 break-all select-all">
            {headHash}
          </div>
        </div>
        {verifyStatus && (
          <div className="shrink-0">
            {verifyStatus.valid ? (
              <span className="inline-flex items-center px-2.5 py-1 rounded bg-emerald-950 text-emerald-400 border border-emerald-800 text-xs font-mono">
                ✓ Cryptographic Chain Verified ({verifyStatus.total_records} rows)
              </span>
            ) : (
              <span className="inline-flex items-center px-2.5 py-1 rounded bg-rose-950 text-rose-400 border border-rose-800 text-xs font-mono">
                ✗ Integrity Tamper Detected: {verifyStatus.message}
              </span>
            )}
          </div>
        )}
      </div>

      {/* Filter Toolbar */}
      <div className="bg-white border border-slate-200 rounded-md p-3 flex flex-wrap items-center gap-2 sm:gap-3 text-xs">
        <div className="flex flex-col sm:flex-row sm:items-center gap-1 sm:space-x-1 w-full sm:w-auto">
          <label className="text-slate-500 font-medium">Filter Alert ID:</label>
          <input
            type="text"
            placeholder="e.g. ALERT_ML_00001"
            value={alertId}
            onChange={(e) => {
              const next = new URLSearchParams(searchParams);
              if (e.target.value) next.set('alert_id', e.target.value);
              else next.delete('alert_id');
              setSearchParams(next);
            }}
            className="border border-slate-200 rounded px-2 py-1 bg-white text-slate-900 font-mono w-full sm:w-44"
          />
        </div>

        <div className="flex flex-col sm:flex-row sm:items-center gap-1 sm:space-x-1 w-full sm:w-auto">
          <label className="text-slate-500 font-medium">Filter Incident ID:</label>
          <input
            type="text"
            placeholder="e.g. INC-0001"
            value={incidentId}
            onChange={(e) => {
              const next = new URLSearchParams(searchParams);
              if (e.target.value) next.set('incident_id', e.target.value);
              else next.delete('incident_id');
              setSearchParams(next);
            }}
            className="border border-slate-200 rounded px-2 py-1 bg-white text-slate-900 font-mono w-full sm:w-36"
          />
        </div>

        {(alertId || incidentId) && (
          <button
            onClick={() => setSearchParams({})}
            className="text-slate-500 hover:text-slate-900 underline ml-auto font-medium"
          >
            Clear filters
          </button>
        )}
      </div>

      {/* Table */}
      <div className="bg-white border border-slate-200 rounded-md overflow-hidden max-w-full">
        {loading ? (
          <div className="py-20 text-center text-xs text-slate-400 font-mono">Loading audit logs...</div>
        ) : error ? (
          <div className="p-6 text-center text-xs text-red-600 font-mono">Error: {error}</div>
        ) : logs.length === 0 ? (
          <div className="py-20 text-center text-xs text-slate-500">No decisions match criteria.</div>
        ) : (
          <div className="overflow-x-auto max-w-full">
            <table className="min-w-full divide-y divide-slate-200 text-xs">
              <thead className="bg-slate-50/75 text-slate-500 font-medium">
                <tr className="text-left">
                  <th className="py-2.5 px-3">Log ID</th>
                  <th className="py-2.5 px-3">Timestamp (UTC)</th>
                  <th className="py-2.5 px-3">Action</th>
                  <th className="py-2.5 px-3">Incident</th>
                  <th className="py-2.5 px-3">Alert</th>
                  <th className="py-2.5 px-3">Operator</th>
                  <th className="py-2.5 px-3">Justification Note</th>
                  <th className="py-2.5 px-3 font-mono">Row Hash</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 font-mono">
                {logs.map((log) => (
                  <tr key={log.id} className="hover:bg-slate-50/80">
                    <td className="py-2.5 px-3 font-semibold text-slate-900">{log.id}</td>
                    <td className="py-2.5 px-3 text-slate-500 whitespace-nowrap">{log.timestamp}</td>
                    <td className="py-2.5 px-3 font-sans">
                      <span
                        className={`px-1.5 py-0.5 rounded text-2xs uppercase font-bold ${
                          log.action === 'escalate'
                            ? 'bg-red-50 text-red-700 border border-red-200'
                            : log.action === 'dismiss'
                            ? 'bg-slate-100 text-slate-700'
                            : 'bg-amber-50 text-amber-800 border border-amber-200'
                        }`}
                      >
                        {log.action}
                      </span>
                    </td>
                    <td className="py-2.5 px-3">
                      <Link to={`/incidents/${log.incident_id}`} className="hover:underline text-slate-800">
                        {log.incident_id}
                      </Link>
                    </td>
                    <td className="py-2.5 px-3 text-slate-600">
                      {log.alert_id ? (
                        <Link to={`/alerts/${log.alert_id}`} className="hover:underline text-slate-800">
                          {log.alert_id}
                        </Link>
                      ) : (
                        <span className="text-slate-400 font-sans">N/A</span>
                      )}
                    </td>
                    <td className="py-2.5 px-3 text-slate-700 font-sans">
                      {log.user_id || log.analyst_id} {log.user_role ? `(${log.user_role})` : ''}
                    </td>
                    <td className="py-2.5 px-3 font-sans text-slate-800 max-w-xs truncate">{log.note}</td>
                    <td className="py-2.5 px-3 text-slate-400 font-mono text-[10px] max-w-[120px] truncate" title={log.row_hash}>
                      {log.row_hash ? log.row_hash.substring(0, 16) + '...' : '—'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
