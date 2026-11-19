import React, { useEffect, useState } from 'react';
import { api } from '../services/api';

export default function ModelCardPage() {
  const [modelCard, setModelCard] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    setLoading(true);
    api.getModelCard()
      .then(setModelCard)
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <div className="py-20 text-center text-xs text-slate-400 font-mono">Loading model governance card...</div>;
  if (error || !modelCard) return <div className="p-6 bg-red-50 text-red-700 text-xs font-mono">{error || 'Model card not available'}</div>;

  const { operational_model = {}, governance_limits = {} } = modelCard;
  const valMetrics = operational_model.validation_metrics || {};
  const testMetrics = operational_model.test_metrics || {};
  const prevSplits = operational_model.fraud_prevalence_by_split || {};

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Operational Model & System Governance</h1>
        <p className="text-xs text-slate-500 mt-0.5">
          Validation benchmarks, test evaluations, and mandatory methodological limitations.
        </p>
      </div>

      {/* Mandatory Prevalence Shift Notice */}
      <div className="p-4 bg-slate-900 text-white rounded-md space-y-2 text-xs">
        <div className="font-semibold text-sm">Critical Performance Notice: Prevalence Dependency</div>
        <p className="text-slate-300 leading-relaxed font-sans">
          Fraud prevalence is about <strong>4.14% in training</strong>, <strong>4.91% in validation</strong>, and{' '}
          <strong>10.27% in test</strong>, so test precision looks higher than validation precision. Precision depends
          on prevalence and will differ on real data. In raw non-enriched bank streams (~0.1% base rate), precision will
          be significantly lower.
        </p>
      </div>

      {/* Side-by-Side Comparison */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {/* Validation Split */}
        <div className="bg-white border border-slate-200 rounded-md p-5 space-y-4">
          <div className="border-b border-slate-100 pb-2 flex justify-between items-center">
            <h2 className="text-sm font-semibold text-slate-900">Validation Split (Days 7.7–9.2)</h2>
            <span className="text-2xs font-mono bg-purple-50 text-purple-700 px-2 py-0.5 rounded border border-purple-200">
              Threshold Tuning Set
            </span>
          </div>
          <div className="text-xs text-slate-500">
            Prevalence: <strong className="font-mono text-slate-800">4.91%</strong> ({prevSplits.val?.fraud_count} / {prevSplits.val?.total_records} txns)
          </div>

          <div className="grid grid-cols-2 gap-2 text-xs font-mono">
            <div className="p-2.5 bg-slate-50 rounded">
              <div className="text-slate-500 text-2xs">AUPRC</div>
              <div className="text-base font-bold text-slate-900">{valMetrics.auprc?.toFixed(4)}</div>
            </div>
            <div className="p-2.5 bg-slate-50 rounded">
              <div className="text-slate-500 text-2xs">ROC-AUC</div>
              <div className="text-base font-bold text-slate-900">{valMetrics.roc_auc?.toFixed(4)}</div>
            </div>
            <div className="p-2.5 bg-slate-50 rounded">
              <div className="text-slate-500 text-2xs">Recall (Fraud Catch)</div>
              <div className="text-base font-bold text-slate-900">{(valMetrics.recall * 100)?.toFixed(1)}%</div>
            </div>
            <div className="p-2.5 bg-slate-50 rounded">
              <div className="text-slate-500 text-2xs">Precision</div>
              <div className="text-base font-bold text-slate-900">{(valMetrics.precision * 100)?.toFixed(1)}%</div>
            </div>
            <div className="p-2.5 bg-slate-50 rounded">
              <div className="text-slate-500 text-2xs">F2-Score</div>
              <div className="text-base font-bold text-slate-900">{valMetrics.f2?.toFixed(4)}</div>
            </div>
            <div className="p-2.5 bg-slate-50 rounded">
              <div className="text-slate-500 text-2xs">Calibrated Threshold</div>
              <div className="text-base font-bold text-slate-900">{valMetrics.threshold?.toFixed(4)}</div>
            </div>
          </div>
        </div>

        {/* Held-Out Test Split */}
        <div className="bg-white border border-slate-200 rounded-md p-5 space-y-4">
          <div className="border-b border-slate-100 pb-2 flex justify-between items-center">
            <h2 className="text-sm font-semibold text-slate-900">Held-Out Test Split (Days 9.2–18.7)</h2>
            <span className="text-2xs font-mono bg-blue-50 text-blue-700 px-2 py-0.5 rounded border border-blue-200">
              Quarantined Evaluation
            </span>
          </div>
          <div className="text-xs text-slate-500">
            Prevalence: <strong className="font-mono text-slate-800">10.27%</strong> ({prevSplits.test?.fraud_count} / {prevSplits.test?.total_records} txns)
          </div>

          <div className="grid grid-cols-2 gap-2 text-xs font-mono">
            <div className="p-2.5 bg-slate-50 rounded">
              <div className="text-slate-500 text-2xs">AUPRC</div>
              <div className="text-base font-bold text-slate-900">{testMetrics.auprc?.toFixed(4)}</div>
            </div>
            <div className="p-2.5 bg-slate-50 rounded">
              <div className="text-slate-500 text-2xs">ROC-AUC</div>
              <div className="text-base font-bold text-slate-900">{testMetrics.roc_auc?.toFixed(4)}</div>
            </div>
            <div className="p-2.5 bg-slate-50 rounded">
              <div className="text-slate-500 text-2xs">Recall (Fraud Catch)</div>
              <div className="text-base font-bold text-slate-900">{(testMetrics.recall * 100)?.toFixed(1)}%</div>
            </div>
            <div className="p-2.5 bg-slate-50 rounded">
              <div className="text-slate-500 text-2xs">Precision</div>
              <div className="text-base font-bold text-slate-900">{(testMetrics.precision * 100)?.toFixed(1)}%</div>
            </div>
            <div className="p-2.5 bg-slate-50 rounded">
              <div className="text-slate-500 text-2xs">F2-Score</div>
              <div className="text-base font-bold text-slate-900">{testMetrics.f2?.toFixed(4)}</div>
            </div>
            <div className="p-2.5 bg-slate-50 rounded">
              <div className="text-slate-500 text-2xs">Applied Threshold</div>
              <div className="text-base font-bold text-slate-900">{testMetrics.threshold?.toFixed(4)}</div>
            </div>
          </div>
        </div>
      </div>

      {/* Explicit System Limitations Table */}
      <div className="bg-white border border-slate-200 rounded-md p-5 space-y-4">
        <h2 className="text-sm font-semibold text-slate-900 border-b border-slate-100 pb-2">
          Methodological Constraints & Regulatory Governance
        </h2>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
          <div className="p-3 bg-slate-50 rounded space-y-1">
            <div className="font-semibold text-slate-900">Synthetic Enriched Benchmark</div>
            <div className="text-slate-600">{governance_limits.synthetic_benchmark} Overall base rate is ~5.18%, roughly 50x higher than production payment rails.</div>
          </div>
          <div className="p-3 bg-slate-50 rounded space-y-1">
            <div className="font-semibold text-slate-900">TreeSHAP Interpretability</div>
            <div className="text-slate-600">{governance_limits.shap_caveat}</div>
          </div>
          <div className="p-3 bg-slate-50 rounded space-y-1">
            <div className="font-semibold text-slate-900">Rule Typology Caps</div>
            <div className="text-slate-600">{governance_limits.rule_caps} Rule alerts serve as contextual signals, not independent legal proof.</div>
          </div>
          <div className="p-3 bg-slate-50 rounded space-y-1">
            <div className="font-semibold text-slate-900">Tier 1 Corroboration Caveat</div>
            <div className="text-slate-600">Tier 1 corroboration is entity-level (shared account) and weaker than edge-level topological agreement.</div>
          </div>
          <div className="p-3 bg-slate-50 rounded space-y-1">
            <div className="font-semibold text-slate-900">Experimental GNN Status</div>
            <div className="text-slate-600">{governance_limits.graphsage_status}</div>
          </div>
          <div className="p-3 bg-slate-50 rounded space-y-1">
            <div className="font-semibold text-slate-900">Surveillance Operational Mode</div>
            <div className="text-slate-600">{governance_limits.surveillance_mode} Decision-support tool strictly requiring human compliance analyst review.</div>
          </div>
        </div>
      </div>
    </div>
  );
}
