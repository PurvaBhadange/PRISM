import React, { useEffect, useState } from 'react';
import { useSearchParams, Link } from 'react-router-dom';
import { api } from '../services/api';

export default function IncidentsPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [incidents, setIncidents] = useState([]);
  const [total, setTotal] = useState(0);
  const [totalPages, setTotalPages] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const page = parseInt(searchParams.get('page') || '1', 10);
  const severity = searchParams.get('severity') || '';
  const pattern = searchParams.get('pattern') || '';
  const scope = searchParams.get('scope') || 'oos'; // Default: out-of-sample incidents

  const fetchIncidents = async () => {
    setLoading(true);
    setError(null);
    try {
      const params = { page, page_size: 50 };
      if (severity) params.severity = severity;
      if (pattern) params.pattern = pattern;
      if (scope === 'oos') params.out_of_sample_only = true;
      const res = await api.getIncidents(params);
      setIncidents(res.items || []);
      setTotal(res.total);
      setTotalPages(res.total_pages);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchIncidents();
  }, [searchParams]);

  const updateParam = (key, val) => {
    const next = new URLSearchParams(searchParams);
    if (val) next.set(key, val);
    else next.delete(key);
    next.set('page', '1');
    setSearchParams(next);
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Clustered Incidents</h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Connected subgraphs formed by Union-Find entity overlap with high-degree hub filtering.
          </p>
          <p className="text-2xs text-slate-500 font-mono mt-0.5">
            Severity rule: Worst severity among member alerts.
          </p>
        </div>

        {/* Scope selector */}
        <div className="flex items-center space-x-2 bg-white border border-slate-200 rounded-md px-3 py-1.5 text-xs">
          <span className="text-slate-600 font-medium">Evaluation Scope:</span>
          <select
            value={scope}
            onChange={(e) => updateParam('scope', e.target.value === 'oos' ? '' : e.target.value)}
            className="border border-slate-200 rounded px-2 py-0.5 bg-white text-slate-900 font-mono text-xs"
          >
            <option value="oos">Out-of-sample (val/test alerts)</option>
            <option value="all">All incidents (incl. training-only)</option>
          </select>
        </div>
      </div>

      {/* Filter toolbar */}
      <div className="bg-white border border-slate-200 rounded-md p-3 flex flex-wrap items-center gap-3 text-xs">
        <div className="flex items-center space-x-1">
          <label className="text-slate-500 font-medium">Worst Severity:</label>
          <select
            value={severity}
            onChange={(e) => updateParam('severity', e.target.value)}
            className="border border-slate-200 rounded px-2 py-1 bg-white text-slate-900"
          >
            <option value="">All Severities</option>
            <option value="CRITICAL">CRITICAL</option>
            <option value="HIGH">HIGH</option>
            <option value="MEDIUM">MEDIUM</option>
          </select>
        </div>

        <div className="flex items-center space-x-1">
          <label className="text-slate-500 font-medium">Search Pattern:</label>
          <input
            type="text"
            placeholder="e.g. Circular, Structuring"
            value={pattern}
            onChange={(e) => updateParam('pattern', e.target.value)}
            className="border border-slate-200 rounded px-2 py-1 bg-white text-slate-900 font-sans"
          />
        </div>

        {(severity || pattern || scope !== 'oos') && (
          <button
            onClick={() => setSearchParams({ page: '1' })}
            className="text-slate-500 hover:text-slate-900 underline ml-auto font-medium"
          >
            Clear filters
          </button>
        )}
      </div>

      {/* Incidents Table */}
      <div className="bg-white border border-slate-200 rounded-md overflow-hidden">
        {loading ? (
          <div className="py-20 text-center text-xs text-slate-400 font-mono">Loading incidents...</div>
        ) : error ? (
          <div className="p-6 text-center text-xs text-red-600 font-mono">Error: {error}</div>
        ) : incidents.length === 0 ? (
          <div className="py-20 text-center text-xs text-slate-500">No incidents match current filter.</div>
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-xs">
              <thead className="bg-slate-50/75 text-slate-500 font-medium">
                <tr className="text-left">
                  <th className="py-2.5 px-3">Incident ID</th>
                  <th className="py-2.5 px-3">Severity</th>
                  <th className="py-2.5 px-3">Partitions</th>
                  <th className="py-2.5 px-3">Alerts</th>
                  <th className="py-2.5 px-3">Entities</th>
                  <th className="py-2.5 px-3">Primary Pattern</th>
                  <th className="py-2.5 px-3">Max ML Score</th>
                  <th className="py-2.5 px-3 text-right">Total Flow (USD)</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 font-mono">
                {incidents.map((inc) => (
                  <tr key={inc.incident_id} className="hover:bg-slate-50/80 transition-colors">
                    <td className="py-2.5 px-3 font-semibold text-slate-900">
                      <Link to={`/incidents/${inc.incident_id}`} className="hover:underline">
                        {inc.incident_id}
                      </Link>
                    </td>
                    <td className="py-2.5 px-3 font-sans">
                      <span
                        className={`px-1.5 py-0.5 rounded text-2xs font-bold ${
                          inc.worst_severity === 'CRITICAL'
                            ? 'bg-red-50 text-red-700 border border-red-200'
                            : inc.worst_severity === 'HIGH'
                            ? 'bg-amber-50 text-amber-800 border border-amber-200'
                            : 'bg-slate-100 text-slate-700'
                        }`}
                      >
                        {inc.worst_severity}
                      </span>
                    </td>
                    <td className="py-2.5 px-3 font-mono text-2xs">
                      <div className="flex flex-wrap gap-1 items-center">
                        {inc.partitions?.map((p) => (
                          <span
                            key={p}
                            className={`px-1.5 py-0.5 rounded font-semibold uppercase text-3xs ${
                              p === 'test'
                                ? 'bg-blue-50 text-blue-700 border border-blue-200'
                                : p === 'val'
                                ? 'bg-purple-50 text-purple-700 border border-purple-200'
                                : 'bg-slate-100 text-slate-600'
                            }`}
                          >
                            {p}
                          </span>
                        ))}
                      </div>
                    </td>
                    <td className="py-2.5 px-3 font-semibold text-slate-800">{inc.alert_count}</td>
                    <td className="py-2.5 px-3 text-slate-600">{inc.entity_count}</td>
                    <td className="py-2.5 px-3 font-sans text-slate-800">{inc.primary_pattern}</td>
                    <td className="py-2.5 px-3 font-bold text-slate-900">{inc.max_ml_score.toFixed(4)}</td>
                    <td className="py-2.5 px-3 text-right text-slate-900">
                      ${inc.total_flow.toLocaleString(undefined, { minimumFractionDigits: 2 })}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {/* Pagination Bar */}
        <div className="bg-slate-50/75 border-t border-slate-200 px-4 py-3 flex items-center justify-between text-xs text-slate-600">
          <div>
            Page <span className="font-semibold text-slate-900 font-mono">{page}</span> of{' '}
            <span className="font-semibold text-slate-900 font-mono">{totalPages.toLocaleString()}</span> (
            <span className="font-mono">{total.toLocaleString()}</span> total incidents)
          </div>
          <div className="flex space-x-2">
            <button
              disabled={page <= 1}
              onClick={() => updateParam('page', (page - 1).toString())}
              className="px-2.5 py-1 bg-white border border-slate-200 rounded text-slate-700 disabled:opacity-40 disabled:cursor-not-allowed hover:bg-slate-50"
            >
              Previous
            </button>
            <button
              disabled={page >= totalPages}
              onClick={() => updateParam('page', (page + 1).toString())}
              className="px-2.5 py-1 bg-white border border-slate-200 rounded text-slate-700 disabled:opacity-40 disabled:cursor-not-allowed hover:bg-slate-50"
            >
              Next
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
