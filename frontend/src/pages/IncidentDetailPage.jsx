import React, { useEffect, useState } from 'react';
import { useParams, Link } from 'react-router-dom';
import { api } from '../services/api';
import { useAuth } from '../context/AuthContext';
import AssistantPanel from '../components/AssistantPanel';
import { FORMAT_CURRENCY } from '../constants';

export default function IncidentDetailPage() {
  const { id } = useParams();
  const [incident, setIncident] = useState(null);
  const [narrative, setNarrative] = useState(null);
  const [decisions, setDecisions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const { user } = useAuth();
  const [action, setAction] = useState('escalate');
  const [note, setNote] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [submitSuccess, setSubmitSuccess] = useState(false);

  const fetchData = async () => {
    setLoading(true);
    setError(null);
    try {
      const [incData, narrData, auditLogs] = await Promise.all([
        api.getIncident(id),
        api.getIncidentNarrative(id).catch(() => null),
        api.getAuditLogs({ incident_id: id }).catch(() => []),
      ]);
      setIncident(incData);
      setNarrative(narrData);
      setDecisions(auditLogs);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, [id]);

  const handleSubmitDecision = async (e) => {
    e.preventDefault();
    if (!note.trim()) return;
    setSubmitting(true);
    try {
      await api.postIncidentDecision(id, {
        action,
        note: note.trim(),
      });
      setSubmitSuccess(true);
      setNote('');
      const updatedLogs = await api.getAuditLogs({ incident_id: id });
      setDecisions(updatedLogs);
      setTimeout(() => setSubmitSuccess(false), 4000);
    } catch (err) {
      window.alert(`Disposition commit failed: ${err.message}`);
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) {
    return <div className="py-20 text-center text-xs text-slate-400 font-mono">Loading incident {id}...</div>;
  }

  if (error || !incident) {
    return (
      <div className="p-6 bg-red-50 border border-red-200 rounded text-red-800 text-xs font-mono">
        Failed to load incident: {error || 'Incident not found'}
      </div>
    );
  }

  return (
    <div className="space-y-6 max-w-full overflow-x-hidden">
      {/* Breadcrumb Navigation */}
      <div className="flex items-center space-x-2 text-xs text-slate-500">
        <Link to="/incidents" className="hover:underline text-slate-700">
          Incidents
        </Link>
        <span>/</span>
        <span className="font-mono text-slate-900 font-medium">{id}</span>
      </div>

      {/* Hero Header Card */}
      <div className="bg-white border border-slate-200 rounded-md p-4 sm:p-5 flex flex-col md:flex-row justify-between gap-4">
        <div className="space-y-2">
          <div className="flex flex-wrap items-center gap-1.5 sm:gap-2">
            <span
              className={`px-2 py-0.5 rounded text-xs font-semibold ${
                incident.worst_severity === 'CRITICAL'
                  ? 'bg-red-50 text-red-700 border border-red-200'
                  : 'bg-slate-100 text-slate-700'
              }`}
            >
              Worst Severity: {incident.worst_severity}
            </span>
            <span className="text-xs font-mono uppercase bg-slate-100 text-slate-600 px-2 py-0.5 rounded">
              Partitions: {incident.partitions?.join(', ') || 'Unknown'}
            </span>
            <span className="text-xs text-slate-500">
              Primary Pattern: <strong className="text-slate-800">{incident.primary_pattern}</strong>
            </span>
          </div>
          <h1 className="text-lg sm:text-xl font-bold font-mono text-slate-900 break-all">{incident.incident_id}</h1>
          <p className="text-xs text-slate-600 max-w-2xl">{incident.clustering_rationale}</p>
        </div>

        <div className="flex md:flex-col items-start md:items-end justify-between border-t md:border-t-0 md:border-l border-slate-100 pt-3 md:pt-0 md:pl-6 shrink-0">
          <div className="text-xs text-slate-400 font-medium">Clustered Distinct Flow</div>
          <div className="text-xl sm:text-2xl font-extrabold font-mono text-slate-900">
            {FORMAT_CURRENCY(incident.total_flow)}
          </div>
          <div className="text-2xs text-slate-500 font-mono mt-0.5">
            Max ML Score: {incident.max_ml_score.toFixed(4)}
          </div>
        </div>
      </div>

      {/* Metric Cards Row */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <div className="bg-white border border-slate-200 rounded-md p-4">
          <div className="text-xs text-slate-500">Constituent Alerts</div>
          <div className="text-xl font-bold font-mono text-slate-900 mt-1">
            {incident.alert_ids?.length || 0}
          </div>
          <div className="text-2xs text-slate-400 font-mono mt-0.5">Alert Cluster</div>
        </div>
        <div className="bg-white border border-slate-200 rounded-md p-4">
          <div className="text-xs text-slate-500">Involved Entities</div>
          <div className="text-xl font-bold font-mono text-slate-900 mt-1">
            {incident.entity_count || incident.entities?.length || 0}
          </div>
          <div className="text-2xs text-slate-400 font-mono mt-0.5">Accounts Involved</div>
        </div>
        <div className="bg-white border border-slate-200 rounded-md p-4">
          <div className="text-xs text-slate-500">Detected Typologies</div>
          <div className="text-xl font-bold font-mono text-slate-900 mt-1">
            {incident.patterns?.length || 0}
          </div>
          <div className="text-2xs text-slate-400 font-mono mt-0.5">Distinct Patterns</div>
        </div>
        <div className="bg-white border border-slate-200 rounded-md p-4">
          <div className="text-xs text-slate-500">Max Member ML Score</div>
          <div className="text-xl font-bold font-mono text-red-700 mt-1">
            {incident.max_ml_score.toFixed(4)}
          </div>
          <div className="text-2xs text-slate-400 font-mono mt-0.5">Uncalibrated Risk Peak</div>
        </div>
      </div>

      {/* Dossier Markdown Summary */}
      <div className="bg-white border border-slate-200 rounded-md p-4 sm:p-5 space-y-3">
        <div className="flex justify-between items-center border-b border-slate-100 pb-2">
          <h2 className="text-sm font-semibold text-slate-900">Incident Evidence Dossier</h2>
          <span className="text-2xs font-mono text-amber-800 bg-amber-50 px-2 py-0.5 rounded border border-amber-200/60">
            draft, requires analyst review
          </span>
        </div>
        <div className="prose prose-sm text-xs text-slate-700 whitespace-pre-wrap leading-relaxed max-w-none">
          {narrative?.summary_markdown || 'No narrative generated.'}
        </div>
      </div>

      {/* Suspicious Activity Report Draft Assistant Panel (analyst role and above only) */}
      {user?.role && user.role !== 'viewer' && <AssistantPanel type="incident" id={id} />}

      {/* Decision Panel & Audit Log */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <div className="bg-white border border-slate-200 rounded-md p-4 sm:p-5 space-y-4">
          <h2 className="text-sm font-semibold text-slate-900 border-b border-slate-100 pb-2">
            Record Incident Disposition
          </h2>
          {user?.role === 'viewer' ? (
            <div className="p-4 bg-slate-50 border border-slate-200 text-slate-600 rounded text-xs leading-relaxed">
              View-only role: analyst or admin credentials required to record compliance decisions.
            </div>
          ) : (
            <form onSubmit={handleSubmitDecision} className="space-y-4">
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">
                  Incident Action
                </label>
                <div className="grid grid-cols-3 gap-2">
                  <button
                    type="button"
                    onClick={() => setAction('escalate')}
                    className={`py-2 text-xs font-semibold rounded border transition-colors ${
                      action === 'escalate'
                        ? 'bg-red-50 text-red-700 border-red-300 ring-1 ring-red-300'
                        : 'bg-white text-slate-700 border-slate-200 hover:bg-slate-50'
                    }`}
                  >
                    Escalate
                  </button>
                  <button
                    type="button"
                    onClick={() => setAction('dismiss')}
                    className={`py-2 text-xs font-semibold rounded border transition-colors ${
                      action === 'dismiss'
                        ? 'bg-slate-100 text-slate-800 border-slate-300 ring-1 ring-slate-300'
                        : 'bg-white text-slate-700 border-slate-200 hover:bg-slate-50'
                    }`}
                  >
                    Dismiss
                  </button>
                  <button
                    type="button"
                    onClick={() => setAction('re-evaluate')}
                    className={`py-2 text-xs font-semibold rounded border transition-colors ${
                      action === 're-evaluate'
                        ? 'bg-amber-50 text-amber-800 border-amber-300 ring-1 ring-amber-300'
                        : 'bg-white text-slate-700 border-slate-200 hover:bg-slate-50'
                    }`}
                  >
                    Re-evaluate
                  </button>
                </div>
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">
                  Investigation Rationale (Logged with Cryptographic Chaining)
                </label>
                <textarea
                  rows="3"
                  value={note}
                  onChange={(e) => setNote(e.target.value)}
                  placeholder="Detail comprehensive incident review rationale..."
                  className="w-full text-xs border border-slate-200 rounded p-2 focus:ring-1 focus:ring-slate-900 focus:outline-none"
                  required
                />
              </div>

              {submitSuccess && (
                <div className="p-2.5 bg-emerald-50 text-emerald-800 border border-emerald-200 rounded text-xs font-mono">
                  ✓ Incident disposition logged and chained to immutable audit log.
                </div>
              )}

              <button
                type="submit"
                disabled={submitting || !note.trim()}
                className="w-full py-2 bg-slate-900 hover:bg-slate-800 text-white text-xs font-medium rounded transition disabled:opacity-50"
              >
                {submitting ? 'Committing Review...' : 'Commit Incident Disposition'}
              </button>
            </form>
          )}
        </div>

        <div className="bg-white border border-slate-200 rounded-md p-4 sm:p-5 space-y-4">
          <div className="flex justify-between items-center border-b border-slate-100 pb-2">
            <h2 className="text-sm font-semibold text-slate-900">Incident Audit Trail</h2>
            <span className="text-2xs font-mono text-slate-400">{decisions.length} entries</span>
          </div>

          <div className="space-y-2 max-h-60 overflow-y-auto pr-1">
            {decisions.length === 0 ? (
              <div className="py-8 text-center text-xs text-slate-400 font-mono">
                No decisions recorded for this incident yet.
              </div>
            ) : (
              decisions.map((d) => (
                <div key={d.id} className="p-2.5 bg-slate-50 rounded border border-slate-100 space-y-1 text-xs">
                  <div className="flex justify-between items-center font-mono text-2xs">
                    <span className="font-semibold text-slate-800">{d.action.toUpperCase()}</span>
                    <span className="text-slate-400">{d.timestamp}</span>
                  </div>
                  <div className="text-slate-700 font-sans text-xs">{d.note}</div>
                  <div className="text-slate-400 font-mono text-3xs flex justify-between pt-1">
                    <span>Analyst: {d.user_id || d.analyst_id}</span>
                    <span className="truncate max-w-[120px]" title={d.row_hash}>
                      Hash: {d.row_hash ? d.row_hash.substring(0, 10) + '...' : 'none'}
                    </span>
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
