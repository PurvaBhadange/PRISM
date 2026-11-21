import React, { useEffect, useState } from 'react';
import { useParams, Link } from 'react-router-dom';
import { api } from '../services/api';
import { useAuth } from '../context/AuthContext';
import AssistantPanel from '../components/AssistantPanel';

export default function IncidentDetailPage() {
  const { id } = useParams();
  const [incident, setIncident] = useState(null);
  const [narrative, setNarrative] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const { user } = useAuth();
  // Decision form
  const [action, setAction] = useState('escalate');
  const [note, setNote] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [submitSuccess, setSubmitSuccess] = useState(false);

  const fetchData = async () => {
    setLoading(true);
    setError(null);
    try {
      const [incData, narrData] = await Promise.all([
        api.getIncident(id),
        api.getIncidentNarrative(id).catch(() => null),
      ]);
      setIncident(incData);
      setNarrative(narrData);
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
      // Reload incident to show new decision in audit
      const updatedInc = await api.getIncident(id);
      setIncident(updatedInc);
      setTimeout(() => setSubmitSuccess(false), 4000);
    } catch (err) {
      alert(`Decision failed: ${err.message}`);
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) return <div className="py-20 text-center text-xs text-slate-400 font-mono">Loading incident {id}...</div>;
  if (error || !incident) return <div className="p-6 bg-red-50 text-red-700 text-xs font-mono">{error || 'Incident not found'}</div>;

  return (
    <div className="space-y-6">
      {/* Breadcrumb */}
      <div className="flex items-center space-x-2 text-xs text-slate-500">
        <Link to="/incidents" className="hover:underline text-slate-700">
          Incidents
        </Link>
        <span>/</span>
        <span className="font-mono text-slate-900 font-medium">{id}</span>
      </div>

      {/* Header */}
      <div className="bg-white border border-slate-200 rounded-md p-5 flex flex-col md:flex-row justify-between gap-4">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <span
              className={`px-2 py-0.5 rounded text-xs font-semibold ${incident.worst_severity === 'CRITICAL'
                ? 'bg-red-50 text-red-700 border border-red-200'
                : 'bg-amber-50 text-amber-800 border border-amber-200'
                }`}
            >
              {incident.worst_severity} Severity
            </span>
            <span className="text-xs text-slate-500">{incident.primary_pattern}</span>
            {incident.partitions?.map((p) => (
              <span
                key={p}
                className={`px-1.5 py-0.5 rounded font-mono uppercase text-xs font-semibold ${p === 'test'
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
          <h1 className="text-xl font-bold font-mono text-slate-900 mt-2">{incident.incident_id}</h1>
          <p className="text-xs text-slate-600 mt-1">{incident.clustering_rationale}</p>
        </div>

        <div className="flex md:flex-col items-end justify-center border-t md:border-t-0 md:border-l border-slate-100 pt-3 md:pt-0 md:pl-6">
          <div className="text-xs text-slate-400 font-medium">Aggregated Flow</div>
          <div className="text-2xl font-extrabold font-mono text-slate-900">
            ${incident.total_flow.toLocaleString(undefined, { minimumFractionDigits: 2 })}
          </div>
          <div className="text-xs font-mono text-slate-500 mt-0.5">
            Max ML Score: {incident.max_ml_score.toFixed(4)}
          </div>
        </div>
      </div>

      {/* Grid: Constituent Alerts & Entities */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {/* Constituent Alerts */}
        <div className="bg-white border border-slate-200 rounded-md p-5 space-y-3">
          <h2 className="text-sm font-semibold text-slate-900 border-b border-slate-100 pb-2">
            Constituent Alerts ({incident.alert_ids?.length || 0})
          </h2>
          <div className="space-y-1.5 max-h-60 overflow-y-auto font-mono text-xs">
            {incident.alert_ids?.map((a_id) => (
              <div key={a_id} className="p-2 bg-slate-50 rounded flex justify-between items-center">
                <Link to={`/alerts/${a_id}`} className="font-semibold text-slate-900 hover:underline">
                  {a_id}
                </Link>
                <span className="text-2xs text-slate-400">View Detail &rarr;</span>
              </div>
            ))}
          </div>
        </div>

        {/* Associated Accounts */}
        <div className="bg-white border border-slate-200 rounded-md p-5 space-y-3">
          <h2 className="text-sm font-semibold text-slate-900 border-b border-slate-100 pb-2">
            Involved Accounts ({incident.entities?.length || 0})
          </h2>
          <div className="space-y-1.5 max-h-60 overflow-y-auto font-mono text-xs">
            {incident.entities?.map((ent) => (
              <div key={ent} className="p-2 bg-slate-50 rounded flex justify-between items-center">
                <Link to={`/accounts/${ent}`} className="text-slate-800 hover:underline">
                  {ent}
                </Link>
                <Link to={`/accounts/${ent}/graph`} className="text-2xs text-slate-500 hover:text-slate-900">
                  Inspect Ego Graph
                </Link>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Aggregate Evidence Dossier */}
      <div className="bg-white border border-slate-200 rounded-md p-5 space-y-3">
        <div className="flex justify-between items-center border-b border-slate-100 pb-2">
          <h2 className="text-sm font-semibold text-slate-900">Aggregate Evidence Dossier</h2>
          <span className="text-2xs font-mono text-amber-800 bg-amber-50 px-2 py-0.5 rounded border border-amber-200/60">
            draft, requires analyst review
          </span>
        </div>
        <div className="prose prose-sm text-xs text-slate-700 whitespace-pre-wrap leading-relaxed">
          {narrative?.summary_markdown || 'No narrative generated.'}
        </div>
      </div>

      {/* FinCEN SAR Narrative Assistant Panel */}
      <AssistantPanel type="incident" id={id} />

      {/* Decision Panel & Audit Log */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <div className="bg-white border border-slate-200 rounded-md p-5 space-y-4">
          <h2 className="text-sm font-semibold text-slate-900 border-b border-slate-100 pb-2">
            Record Incident Disposition
          </h2>
          {user?.role === 'viewer' ? (
            <div className="p-4 bg-slate-50 border border-slate-200 text-slate-600 rounded text-xs leading-relaxed">
              View-only role: analyst or admin credentials required to record decisions.
            </div>
          ) : (
            <>
              {submitSuccess && (
                <div className="p-3 bg-emerald-50 border border-emerald-200 text-emerald-800 rounded text-xs font-medium">
                  Decision committed to audit trail.
                </div>
              )}
              <form onSubmit={handleSubmitDecision} className="space-y-3 text-xs">
                <div>
                  <label className="block text-slate-600 font-medium mb-1">Disposition Action</label>
                  <select
                    value={action}
                    onChange={(e) => setAction(e.target.value)}
                    className="w-full border border-slate-200 rounded px-3 py-1.5 bg-white text-slate-900 font-mono"
                  >
                    <option value="escalate">Escalate for Review (SAR Draft)</option>
                    <option value="dismiss">Dismiss as False Positive</option>
                    <option value="needs-info">Needs Additional Information (KYC / RFI)</option>
                  </select>
                </div>
                <div>
                  <label className="block text-slate-600 font-medium mb-1">Analyst Review Note</label>
                  <textarea
                    rows={3}
                    required
                    value={note}
                    onChange={(e) => setNote(e.target.value)}
                    placeholder="State verified factual reasoning and risk indicators observed..."
                    className="w-full border border-slate-200 rounded p-2 bg-white text-slate-900 font-sans"
                  />
                </div>
                <button
                  type="submit"
                  disabled={submitting || !note.trim()}
                  className="px-4 py-2 bg-slate-900 text-white rounded font-medium hover:bg-slate-800 disabled:opacity-40"
                >
                  {submitting ? 'Recording...' : 'Commit Incident Decision'}
                </button>
              </form>
            </>
          )}
        </div>

        {/* Audit Log for this Incident */}
        <div className="bg-white border border-slate-200 rounded-md p-5 space-y-4">
          <h2 className="text-sm font-semibold text-slate-900 border-b border-slate-100 pb-2">
            Incident Audit History ({incident.decisions?.length || 0})
          </h2>
          {incident.decisions?.length === 0 ? (
            <div className="py-12 text-center text-xs text-slate-400">
              No historical analyst reviews recorded yet for this incident.
            </div>
          ) : (
            <div className="space-y-3 font-mono text-xs">
              {incident.decisions?.map((d) => (
                <div key={d.id} className="p-3 bg-slate-50 border border-slate-100 rounded space-y-1">
                  <div className="flex justify-between items-center text-2xs text-slate-500">
                    <span className="font-bold text-slate-900 uppercase">{d.action}</span>
                    <span>{d.timestamp}</span>
                  </div>
                  <div className="text-slate-800 font-sans">{d.note}</div>
                  <div className="text-2xs text-slate-400">Operator: {d.user_id || d.analyst_id} {d.user_role ? `(${d.user_role})` : ''}</div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
