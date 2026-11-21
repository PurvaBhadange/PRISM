import React, { useEffect, useState } from 'react';
import { useParams, Link } from 'react-router-dom';
import { api } from '../services/api';
import { useAuth } from '../context/AuthContext';
import AssistantPanel from '../components/AssistantPanel';
import { FORMAT_CURRENCY } from '../constants';

export default function AlertDetailPage() {
  const { id } = useParams();
  const [alert, setAlert] = useState(null);
  const [explanation, setExplanation] = useState(null);
  const [narrative, setNarrative] = useState(null);
  const [decisions, setDecisions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const { user } = useAuth();
  // Form state
  const [action, setAction] = useState('escalate');
  const [note, setNote] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [submitSuccess, setSubmitSuccess] = useState(false);

  const fetchData = async () => {
    setLoading(true);
    setError(null);
    try {
      const [alertData, expData, narrData, auditLogs] = await Promise.all([
        api.getAlert(id),
        api.getAlertExplanation(id).catch(() => null),
        api.getAlertNarrative(id).catch(() => null),
        api.getAuditLogs({ alert_id: id }).catch(() => []),
      ]);
      setAlert(alertData);
      setExplanation(expData);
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
      await api.postAlertDecision(id, {
        action,
        note: note.trim(),
      });
      setSubmitSuccess(true);
      setNote('');
      // Refresh audit logs
      const updatedLogs = await api.getAuditLogs({ alert_id: id });
      setDecisions(updatedLogs);
      setTimeout(() => setSubmitSuccess(false), 4000);
    } catch (err) {
      window.alert(`Decision recording failed: ${err.message}`);
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) {
    return <div className="py-20 text-center text-xs text-slate-400 font-mono">Loading alert {id}...</div>;
  }

  if (error || !alert) {
    return (
      <div className="p-6 bg-red-50 border border-red-200 rounded text-red-800 text-xs font-mono">
        Failed to load alert: {error || 'Alert not found'}
      </div>
    );
  }

  const u = alert.entities[0] || 'Unknown';
  const v = alert.entities[1] || 'Unknown';

  return (
    <div className="space-y-6 max-w-full overflow-x-hidden">
      {/* Breadcrumb & Navigation */}
      <div className="flex items-center space-x-2 text-xs text-slate-500">
        <Link to="/alerts" className="hover:underline text-slate-700">
          Alerts Queue
        </Link>
        <span>/</span>
        <span className="font-mono text-slate-900 font-medium">{id}</span>
      </div>

      {/* Hero Header */}
      <div className="bg-white border border-slate-200 rounded-md p-4 sm:p-5 flex flex-col md:flex-row justify-between gap-4">
        <div className="space-y-2">
          <div className="flex flex-wrap items-center gap-1.5 sm:gap-2">
            <span
              className={`px-2 py-0.5 rounded text-xs font-semibold ${
                alert.tier === 1
                  ? 'bg-red-50 text-red-700 border border-red-200'
                  : alert.tier === 2
                  ? 'bg-slate-100 text-slate-700'
                  : 'bg-amber-50 text-amber-800 border border-amber-200'
              }`}
            >
              Tier {alert.tier}
            </span>
            <span className="text-xs font-mono uppercase bg-slate-100 text-slate-600 px-2 py-0.5 rounded">
              Partition: {alert.partition}
            </span>
            <span className="text-xs text-slate-500">{alert.recurrence_label}</span>
            {alert.incident_id && (
              <Link
                to={`/incidents/${alert.incident_id}`}
                className="text-xs font-mono bg-blue-50 text-blue-700 hover:bg-blue-100 border border-blue-200 px-2 py-0.5 rounded transition"
              >
                Incident: {alert.incident_id} &rarr;
              </Link>
            )}
          </div>
          <h1 className="text-lg sm:text-xl font-bold font-mono text-slate-900 break-all">{alert.alert_id}</h1>
          <p className="text-xs text-slate-600 max-w-2xl">{alert.description}</p>
        </div>

        <div className="flex md:flex-col items-start md:items-end justify-between border-t md:border-t-0 md:border-l border-slate-100 pt-3 md:pt-0 md:pl-6 shrink-0">
          <div className="text-xs text-slate-400 font-medium">Model score (uncalibrated)</div>
          <div className="text-2xl sm:text-3xl font-extrabold font-mono text-slate-900">
            {alert.ml_score.toFixed(4)}
          </div>
        </div>
      </div>

      {/* Grid: Context & Model Attribution */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {/* Counterparty Relationship */}
        <div className="bg-white border border-slate-200 rounded-md p-4 sm:p-5 space-y-4">
          <h2 className="text-sm font-semibold text-slate-900 border-b border-slate-100 pb-2">
            Counterparty Directed Edge
          </h2>

          <div className="space-y-3 font-mono text-xs">
            <div className="p-3 bg-slate-50 rounded border border-slate-100 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-2">
              <div className="min-w-0 max-w-full">
                <div className="text-slate-400 text-2xs uppercase">Sender Account</div>
                <Link to={`/accounts/${u}`} className="text-slate-900 font-bold hover:underline break-all">
                  {u}
                </Link>
              </div>
              <span className="text-slate-400 font-sans hidden sm:inline">&rarr;</span>
              <div className="min-w-0 max-w-full sm:text-right">
                <div className="text-slate-400 text-2xs uppercase">Receiver Account</div>
                <Link to={`/accounts/${v}`} className="text-slate-900 font-bold hover:underline break-all">
                  {v}
                </Link>
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs">
              <div className="p-2.5 bg-slate-50 rounded">
                <div className="text-slate-500 text-2xs">Total Flow Volume</div>
                <div className="font-bold text-slate-900 mt-0.5">
                  {FORMAT_CURRENCY(alert.total_flow)}
                </div>
              </div>
              <div className="p-2.5 bg-slate-50 rounded">
                <div className="text-slate-500 text-2xs">Corroborating Typologies</div>
                <div className="font-semibold text-slate-900 mt-0.5 font-sans">
                  {alert.corroborated_by?.length > 0 ? alert.corroborated_by.join(', ') : 'None (ML Only)'}
                </div>
              </div>
            </div>
          </div>
        </div>

        {/* SHAP Explainability Drivers */}
        <div className="bg-white border border-slate-200 rounded-md p-4 sm:p-5 space-y-4">
          <div className="border-b border-slate-100 pb-2 flex justify-between items-center">
            <h2 className="text-sm font-semibold text-slate-900">Key Model Drivers (TreeSHAP)</h2>
            <span className="text-2xs text-slate-400 font-mono">model drivers, not proof</span>
          </div>

          <div className="space-y-2">
            {explanation?.top_shap_features?.map((f) => (
              <div key={f.feature} className="p-2 rounded bg-slate-50 text-xs">
                <div className="flex justify-between items-center font-mono">
                  <span className="font-semibold text-slate-800">{f.feature}</span>
                  <span className="text-slate-500">+{f.importance}</span>
                </div>
                <div className="text-slate-500 text-2xs mt-0.5">{f.direction}</div>
              </div>
            ))}
          </div>
          <p className="text-2xs text-slate-400 italic">
            Notice: SHAP attributions reflect statistical decision path weights in XGBoost, not legal proof of fraud.
          </p>
        </div>
      </div>

      {/* Investigation Dossier (Markdown Narrative) */}
      <div className="bg-white border border-slate-200 rounded-md p-4 sm:p-5 space-y-3">
        <div className="flex justify-between items-center border-b border-slate-100 pb-2">
          <h2 className="text-sm font-semibold text-slate-900">Evidence Dossier</h2>
          <span className="text-2xs font-mono text-amber-800 bg-amber-50 px-2 py-0.5 rounded border border-amber-200/60">
            draft, requires analyst review
          </span>
        </div>

        <div className="prose prose-sm text-xs text-slate-700 font-sans max-w-none whitespace-pre-wrap leading-relaxed">
          {narrative?.summary_markdown || 'No narrative generated for this alert.'}
        </div>
      </div>

      {/* Grounded Investigation Assistant Panel (analyst role and above only) */}
      {user?.role && user.role !== 'viewer' && <AssistantPanel type="alert" id={id} />}

      {/* Compliance Decision Panel & Audit History */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {/* Record Decision */}
        <div className="bg-white border border-slate-200 rounded-md p-4 sm:p-5 space-y-4">
          <h2 className="text-sm font-semibold text-slate-900 border-b border-slate-100 pb-2">
            Record Analyst Review
          </h2>

          {user?.role === 'viewer' ? (
            <div className="p-4 bg-slate-50 border border-slate-200 text-slate-600 rounded text-xs leading-relaxed">
              View-only role: analyst or admin credentials required to record compliance decisions.
            </div>
          ) : (
            <form onSubmit={handleSubmitDecision} className="space-y-4">
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">
                  Compliance Action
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
                  Justification Rationale (Mandatory Audit Trail)
                </label>
                <textarea
                  rows="3"
                  value={note}
                  onChange={(e) => setNote(e.target.value)}
                  placeholder="Detail justification rationale for audit log..."
                  className="w-full text-xs border border-slate-200 rounded p-2 focus:ring-1 focus:ring-slate-900 focus:outline-none"
                  required
                />
              </div>

              {submitSuccess && (
                <div className="p-2.5 bg-emerald-50 text-emerald-800 border border-emerald-200 rounded text-xs font-mono">
                  ✓ Decision cryptographically committed to audit log.
                </div>
              )}

              <button
                type="submit"
                disabled={submitting || !note.trim()}
                className="w-full py-2 bg-slate-900 hover:bg-slate-800 text-white text-xs font-medium rounded transition disabled:opacity-50"
              >
                {submitting ? 'Signing and Logging...' : 'Commit Analyst Review'}
              </button>
            </form>
          )}
        </div>

        {/* Audit Log for this Alert */}
        <div className="bg-white border border-slate-200 rounded-md p-4 sm:p-5 space-y-4">
          <div className="flex justify-between items-center border-b border-slate-100 pb-2">
            <h2 className="text-sm font-semibold text-slate-900">Case Audit Trail</h2>
            <span className="text-2xs font-mono text-slate-400">{decisions.length} entries</span>
          </div>

          <div className="space-y-2 max-h-60 overflow-y-auto pr-1">
            {decisions.length === 0 ? (
              <div className="py-8 text-center text-xs text-slate-400 font-mono">
                No compliance decisions logged yet for this alert.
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
