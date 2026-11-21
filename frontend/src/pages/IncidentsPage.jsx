import React, { useEffect, useState } from 'react';
import { useSearchParams, Link } from 'react-router-dom';
import { api } from '../services/api';
import { SEVERITY_RULE_DESCRIPTION, FORMAT_CURRENCY } from '../constants';

export default function IncidentsPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [incidents, setIncidents] = useState([]);
  const [total, setTotal] = useState(0);
  const [totalPages, setTotalPages] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const page = parseInt(searchParams.get('page') || '1', 10);
  const scope = searchParams.get('scope') || 'oos';
  const severity = searchParams.get('severity') || '';

  const fetchIncidents = async () => {
    setLoading(true);
    setError(null);
    try {
      const params = {
        page,
        page_size: 50,
        scope,
      };
      if (severity) params.severity = severity;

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
    if (val) {
      next.set(key, val);
    } else {
      next.delete(key);
    }
    next.set('page', '1');
    setSearchParams(next);
  };

  return (
    <div className="space-y-4 max-w-full overflow-x-hidden">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Surveillance Incident Clusters</h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Clustered topologically via Union-Find connected components across shared entities and alert linkages.
          </p>
          <p className="text-xs text-slate-500 mt-0.5">
            Severity rule: {SEVERITY_RULE_DESCRIPTION}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 bg-white border border-slate-200 rounded-md px-3 py-1.5 text-xs">
          <span className="text-slate-600 font-medium">Incident Scope:</span>
          <span className="px-2 py-0.5 rounded font-mono text-xs font-semibold bg-blue-100 text-blue-900">
            {scope === 'oos' && 'Out-of-Sample (Val / Test)'}
            {scope === 'train' && 'Training Only (In-Sample)'}
            {scope === 'all' && 'All Clusters (Full Period)'}
          </span>
        </div>
      </div>

      {/* Filter Toolbar */}
      <div className="bg-white border border-slate-200 rounded-md p-3 flex flex-wrap items-center gap-2 sm:gap-3 text-xs">
        <div className="flex items-center space-x-1">
          <label className="text-slate-500 font-medium">Scope:</label>
          <select
            value={scope}
            onChange={(e) => updateParam('scope', e.target.value)}
            className="border border-slate-200 rounded px-2 py-1 bg-white text-slate-900 font-mono"
          >
            <option value="oos">Out-of-sample (val/test alerts)</option>
            <option value="train">Training only (in-sample)</option>
            <option value="all">All incidents</option>
          </select>
        </div>

        <div className="flex items-center space-x-1">
          <label className="text-slate-500 font-medium">Worst Severity:</label>
          <select
            value={severity}
            onChange={(e) => updateParam('severity', e.target.value)}
            className="border border-slate-200 rounded px-2 py-1 bg-white text-slate-900 font-mono"
          >
            <option value="">All</option>
            <option value="CRITICAL">CRITICAL</option>
            <option value="HIGH">HIGH</option>
            <option value="MEDIUM">MEDIUM</option>
          </select>
        </div>

        {(scope !== 'oos' || severity) && (
          <button
            onClick={() => setSearchParams({ scope: 'oos' })}
            className="text-slate-500 hover:text-slate-900 underline ml-auto text-xs font-medium"
          >
            Reset Filters
          </button>
        )}
      </div>

      {/* Incidents Table */}
      <div className="bg-white border border-slate-200 rounded-md overflow-hidden max-w-full">
        {loading ? (
          <div className="py-20 text-center text-xs text-slate-400 font-mono">Loading incident clusters...</div>
        ) : error ? (
          <div className="p-6 text-center text-xs text-red-600 font-mono">Error: {error}</div>
        ) : incidents.length === 0 ? (
          <div className="py-20 text-center text-xs text-slate-500">No incidents match criteria.</div>
        ) : (
          <div className="overflow-x-auto max-w-full">
            <table className="min-w-full divide-y divide-slate-200 text-xs">
              <thead className="bg-slate-50/75 text-slate-500 font-medium">
                <tr className="text-left">
                  <th className="py-2.5 px-3">Incident ID</th>
                  <th className="py-2.5 px-3">Worst Severity</th>
                  <th className="py-2.5 px-3">Partitions</th>
                  <th className="py-2.5 px-3">Alerts</th>
                  <th className="py-2.5 px-3">Entities</th>
                  <th className="py-2.5 px-3">Primary Typology</th>
                  <th className="py-2.5 px-3">Max ML Score</th>
                  <th className="py-2.5 px-3 text-right">Clustered Distinct Flow</th>
                  <th className="py-2.5 px-3">Status</th>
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
                    <td className="py-2.5 px-3">
                      <span
                        className={`inline-block px-1.5 py-0.5 rounded font-sans text-2xs font-semibold ${
                          inc.worst_severity === 'CRITICAL'
                            ? 'bg-red-50 text-red-700 border border-red-200'
                            : 'bg-slate-100 text-slate-700'
                        }`}
                      >
                        {inc.worst_severity}
                      </span>
                    </td>
                    <td className="py-2.5 px-3 text-slate-600">
                      {inc.partitions?.join(', ') || 'N/A'}
                    </td>
                    <td className="py-2.5 px-3 text-slate-900 font-bold">{inc.alert_ids?.length || 0}</td>
                    <td className="py-2.5 px-3 text-slate-600">{inc.entity_count || inc.entities?.length || 0}</td>
                    <td className="py-2.5 px-3 font-sans text-slate-800">{inc.primary_pattern}</td>
                    <td className="py-2.5 px-3 font-bold text-red-700">{inc.max_ml_score.toFixed(4)}</td>
                    <td className="py-2.5 px-3 text-right text-slate-900">
                      {FORMAT_CURRENCY(inc.total_flow)}
                    </td>
                    <td className="py-2.5 px-3 font-sans">
                      {inc.latest_decision ? (
                        <span
                          className={`px-1.5 py-0.5 rounded text-2xs uppercase font-semibold ${
                            inc.latest_decision.action === 'escalate'
                              ? 'bg-red-50 text-red-700 border border-red-200'
                              : inc.latest_decision.action === 'dismiss'
                              ? 'bg-slate-100 text-slate-700'
                              : 'bg-amber-50 text-amber-800 border border-amber-200'
                          }`}
                        >
                          {inc.latest_decision.action}
                        </span>
                      ) : (
                        <span className="text-slate-400">Pending</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        <div className="bg-slate-50/75 border-t border-slate-200 px-4 py-3 flex flex-col sm:flex-row items-center justify-between gap-2 text-xs text-slate-600">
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
