import React, { useEffect, useState } from 'react';
import { useSearchParams, Link } from 'react-router-dom';
import { api } from '../services/api';

export default function AuditLogPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [logs, setLogs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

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

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Compliance Decision Audit Trail</h1>
        <p className="text-xs text-slate-500 mt-0.5">
          Tamper-evident chronological record of analyst investigative dispositions stored in SQLite (data/decisions.db).
        </p>
      </div>

      {/* Filter Toolbar */}
      <div className="bg-white border border-slate-200 rounded-md p-3 flex flex-wrap items-center gap-3 text-xs">
        <div className="flex items-center space-x-1">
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
            className="border border-slate-200 rounded px-2 py-1 bg-white text-slate-900 font-mono w-44"
          />
        </div>

        <div className="flex items-center space-x-1">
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
            className="border border-slate-200 rounded px-2 py-1 bg-white text-slate-900 font-mono w-36"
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
      <div className="bg-white border border-slate-200 rounded-md overflow-hidden">
        {loading ? (
          <div className="py-20 text-center text-xs text-slate-400 font-mono">Loading audit logs...</div>
        ) : error ? (
          <div className="p-6 text-center text-xs text-red-600 font-mono">Error: {error}</div>
        ) : logs.length === 0 ? (
          <div className="py-20 text-center text-xs text-slate-500">No decisions match criteria.</div>
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-xs">
              <thead className="bg-slate-50/75 text-slate-500 font-medium">
                <tr className="text-left">
                  <th className="py-2.5 px-3">Log ID</th>
                  <th className="py-2.5 px-3">Timestamp (UTC)</th>
                  <th className="py-2.5 px-3">Disposition Action</th>
                  <th className="py-2.5 px-3">Incident ID</th>
                  <th className="py-2.5 px-3">Alert ID</th>
                  <th className="py-2.5 px-3">Analyst</th>
                  <th className="py-2.5 px-3">Justification Note</th>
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
                    <td className="py-2.5 px-3 text-slate-700 font-sans">{log.analyst_id}</td>
                    <td className="py-2.5 px-3 font-sans text-slate-800 max-w-md truncate">{log.note}</td>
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
