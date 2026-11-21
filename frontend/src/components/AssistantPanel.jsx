import React, { useState } from 'react';
import { api } from '../services/api';
import { useAuth } from '../context/AuthContext';

export default function AssistantPanel({ type = 'alert', id }) {
  const { user } = useAuth();
  const [question, setQuestion] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [response, setResponse] = useState(null);
  const [reviewed, setReviewed] = useState(false);
  const [reviewNotes, setReviewNotes] = useState('');

  const handleAsk = async (e) => {
    e?.preventDefault();
    if (loading) return;
    setLoading(true);
    setError(null);
    try {
      let res;
      if (type === 'alert') {
        res = await api.askAssistantAlert(id, question);
      } else {
        res = await api.askAssistantSAR(id, question);
      }
      setResponse(res);
      setReviewed(false);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleQuickQuestion = (q) => {
    setQuestion(q);
  };

  const handleMarkReviewed = async () => {
    if (!response || !response.grounding_audit) return;
    const sha = response.grounding_audit.evidence_pack_sha256;
    try {
      let res;
      if (type === 'alert') {
        res = await api.markAlertReviewed(id, { draft_sha256: sha, notes: reviewNotes || 'Analyst reviewed assistant explanation' });
      } else {
        res = await api.markIncidentReviewed(id, { draft_sha256: sha, notes: reviewNotes || 'Analyst verified generic suspicious activity report draft' });
      }
      setReviewed(true);
    } catch (err) {
      window.alert(`Review failed: ${err.message}`);
    }
  };

  const alertSuggestions = [
    'Why did this alert fire?',
    'What are the key entity risk factors?',
    'Summarize the counterparty transaction pattern.',
  ];

  const incidentSuggestions = [
    'Draft a suspicious activity report narrative.',
    'Explain the multi-hop flow pattern.',
    'Identify the core coordinating hub.',
  ];

  const suggestions = type === 'alert' ? alertSuggestions : incidentSuggestions;

  return (
    <div className="bg-white border border-slate-200 rounded-md p-4 sm:p-5 space-y-4 max-w-full overflow-x-hidden">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-slate-100 pb-3">
        <div className="flex items-center space-x-2">
          <span className="w-2.5 h-2.5 rounded-full bg-blue-600"></span>
          <h2 className="text-sm font-semibold text-slate-900">
            {type === 'alert' ? 'Grounded Alert Assistant' : 'Suspicious Activity Report Draft (Generic)'}
          </h2>
          <span className="px-1.5 py-0.5 rounded text-[10px] font-mono bg-blue-50 text-blue-700 border border-blue-200">
            Grounded AI
          </span>
        </div>
        <p className="text-xs text-slate-500">
          {type === 'alert'
            ? 'Strictly factual explanations bounded to alert evidence pack.'
            : 'Suspicious activity report draft (generic, not a regulatory filing format) generated from linked constituent alerts and topology.'}
        </p>
      </div>

      {/* Suggested Queries */}
      <div className="flex flex-wrap gap-1.5 text-xs">
        <span className="text-slate-400 self-center mr-1 text-2xs uppercase tracking-wider font-semibold">Suggested:</span>
        {suggestions.map((s) => (
          <button
            key={s}
            onClick={() => handleQuickQuestion(s)}
            className="px-2.5 py-1 bg-slate-50 hover:bg-slate-100 text-slate-700 rounded border border-slate-200 text-xs transition-colors"
          >
            {s}
          </button>
        ))}
      </div>

      {/* Input Box */}
      <form onSubmit={handleAsk} className="flex flex-col sm:flex-row gap-2">
        <input
          type="text"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder={type === 'alert' ? 'Ask a question about this alert...' : 'Request report drafting or flow analysis...'}
          className="flex-1 px-3 py-2 border border-slate-200 rounded text-xs focus:ring-1 focus:ring-slate-900 focus:outline-none"
        />
        <button
          type="submit"
          disabled={loading}
          className="px-4 py-2 bg-slate-900 hover:bg-slate-800 text-white rounded text-xs font-medium disabled:opacity-50 transition-colors"
        >
          {loading ? 'Synthesizing...' : 'Submit Query'}
        </button>
      </form>

      {error && (
        <div className="p-3 bg-red-50 border border-red-200 rounded text-red-800 text-xs font-mono">
          {error}
        </div>
      )}

      {/* Response Box */}
      {response && (
        <div className="space-y-4 pt-2">
          {/* Grounding Status Header */}
          <div className="p-3 bg-slate-50 border border-slate-200 rounded text-xs space-y-1">
            <div className="flex flex-wrap items-center justify-between gap-1 text-2xs text-slate-500 font-mono">
              <span>Source Engine: <strong>{response.engine || 'PRISM Grounded Engine'}</strong></span>
              <span>SHA-256: <code className="text-slate-700 select-all">{response.grounding_audit?.evidence_pack_sha256?.substring(0, 16)}...</code></span>
              <span className="px-1.5 py-0.5 rounded bg-emerald-50 text-emerald-800 border border-emerald-200 font-semibold">
                ✓ Non-Guilt Verified
              </span>
            </div>
          </div>

          {/* Narrative Content */}
          <div className="p-4 bg-white border border-slate-200 rounded text-xs leading-relaxed font-sans whitespace-pre-wrap text-slate-800">
            {type === 'alert' ? response.explanation : response.sar_draft}
          </div>

          {/* SAR Citations / Sections if Incident */}
          {type === 'incident' && response.sections && (
            <div className="space-y-2 border-t border-slate-100 pt-3">
              <div className="text-2xs font-semibold uppercase tracking-wider text-slate-500">Structured Report Sections</div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs">
                {Object.entries(response.sections).map(([secKey, secVal]) => (
                  <div key={secKey} className="p-2.5 bg-slate-50 rounded border border-slate-100">
                    <div className="font-semibold text-slate-900 capitalize text-2xs mb-1 font-mono">{secKey.replace('_', ' ')}</div>
                    <div className="text-slate-600 line-clamp-3 text-3xs font-sans">{secVal}</div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Mandatory Analyst Review Sign-off */}
          <div className="p-3 bg-amber-50/60 border border-amber-200 rounded text-xs flex flex-col sm:flex-row items-start sm:items-center justify-between gap-2">
            <div>
              <div className="font-semibold text-amber-950">Analyst Verification & Review Sign-off</div>
              <div className="text-amber-900 text-2xs">
                Mandatory: Generated draft requires independent analyst verification before regulatory action.
              </div>
            </div>
            {reviewed ? (
              <span className="px-3 py-1 bg-emerald-100 text-emerald-800 rounded font-mono text-xs font-semibold">
                ✓ Verified and Chained
              </span>
            ) : (
              <div className="flex items-center space-x-2 w-full sm:w-auto">
                <input
                  type="text"
                  placeholder="Review notes..."
                  value={reviewNotes}
                  onChange={(e) => setReviewNotes(e.target.value)}
                  className="px-2 py-1 text-xs border border-amber-300 rounded bg-white flex-1 sm:w-44"
                />
                <button
                  onClick={handleMarkReviewed}
                  className="px-3 py-1 bg-amber-900 hover:bg-amber-800 text-white rounded text-xs font-medium whitespace-nowrap"
                >
                  Verify Draft
                </button>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
