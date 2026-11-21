import React, { useEffect, useState } from 'react';
import { api } from '../services/api';

export default function ModelCardPage() {
  const [modelCard, setModelCard] = useState(null);
  const [summary, setSummary] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    setLoading(true);
    Promise.all([api.getModelCard(), api.getSummary()])
      .then(([card, summ]) => {
        setModelCard(card);
        setSummary(summ);
      })
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <div className="py-20 text-center text-xs text-slate-400 font-mono">Loading model governance card...</div>;
  if (error || !modelCard) return <div className="p-6 bg-red-50 text-red-700 text-xs font-mono">{error || 'Model card not available'}</div>;

  const { operational_model = {}, governance_limits = {}, experimental_models = null } = modelCard;
  const valMetrics = operational_model.validation_metrics || {};
  const testMetrics = operational_model.test_metrics || {};
  const prevSplits = operational_model.fraud_prevalence_by_split || {};

  const trainRate = prevSplits.train?.rate ? (prevSplits.train.rate * 100).toFixed(2) + '%' : '4.14%';
  const valRate = prevSplits.val?.rate ? (prevSplits.val.rate * 100).toFixed(2) + '%' : '4.91%';
  const testRate = prevSplits.test?.rate ? (prevSplits.test.rate * 100).toFixed(2) + '%' : '10.27%';

  const rapidDetails = summary?.typology_details?.find((t) => t.name === 'Rapid Layering');
  const rapidEligible = rapidDetails?.candidates_before_cap || 24336;
  const rapidInspected = 500;
  const rapidPct = ((rapidInspected / rapidEligible) * 100).toFixed(1);

  const testFprPct = testMetrics.false_positive_rate ? (testMetrics.false_positive_rate * 100).toFixed(2) : ((5416 / (5416 + 7752)) * 100).toFixed(2);
  const illustrativePrecPct = testMetrics.illustrative_precision_at_raw_prevalence ? (testMetrics.illustrative_precision_at_raw_prevalence * 100).toFixed(2) : '0.22';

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
          Fraud prevalence is about <strong>{trainRate} in training</strong>, <strong>{valRate} in validation</strong>, and{' '}
          <strong>{testRate} in test</strong>, so test precision looks higher than validation precision. Precision depends
          on prevalence and will differ on real data. Original benchmark prevalence is 0.103% (5,177 / ~5,000,000 in HI-Small); 50x sampling uplift yields 5.177% (5,177 / 100,000).
        </p>
        <div className="pt-2 text-slate-400 font-mono text-2xs border-t border-slate-800 space-y-1">
          <div>Test False Positive Rate on non-fraud edges (FPR = FP / (FP + TN)): <strong className="text-slate-200">{testFprPct}%</strong> ({testMetrics.false_positives?.toLocaleString() || '5,416'} / {((testMetrics.false_positives || 5416) + (testMetrics.true_negatives || 7752))?.toLocaleString()})</div>
          <div>Illustrative: at the original benchmark prevalence p (0.103%), with the same TPR ({(testMetrics.recall * 100)?.toFixed(2) || '89.68'}%) and FPR ({testFprPct}%), precision would be p*TPR / (p*TPR + (1-p)*FPR) = <strong className="text-slate-200">{illustrativePrecPct}%</strong> (illustrative).</div>
        </div>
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
            Prevalence: <strong className="font-mono text-slate-800">{valRate}</strong> ({prevSplits.val?.fraud_count?.toLocaleString()} / {prevSplits.val?.total_records?.toLocaleString()} txns)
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
              <div className="text-slate-500 text-2xs">Selected threshold (tuned on validation)</div>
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
            Prevalence: <strong className="font-mono text-slate-800">{testRate}</strong> ({prevSplits.test?.fraud_count?.toLocaleString()} / {prevSplits.test?.total_records?.toLocaleString()} txns)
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

      {/* Experimental GNN Research Comparison Table */}
      {experimental_models && (
        <div className="bg-white border border-slate-200 rounded-md p-5 space-y-4">
          <div className="border-b border-slate-100 pb-2 flex flex-col sm:flex-row sm:items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-semibold text-slate-900">Experimental GNN Research Models</h2>
              <p className="text-xs text-slate-500 mt-0.5">
                Evaluation of graph neural architectures across random seeds (0, 1, 2) against the operational XGBoost baseline.
              </p>
            </div>
            <span className="inline-flex items-center px-2.5 py-1 rounded text-2xs font-bold uppercase tracking-wide bg-amber-100 text-amber-800 border border-amber-300">
              EXPERIMENTAL RESEARCH — NOT IN PRODUCTION
            </span>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 text-slate-700 font-semibold border-b border-slate-200">
                <tr>
                  <th className="py-2.5 px-3">Model / Architecture</th>
                  <th className="py-2.5 px-3">Test AUPRC (mean ± std)</th>
                  <th className="py-2.5 px-3">Test ROC-AUC (mean ± std)</th>
                  <th className="py-2.5 px-3">Latency (ms/edge)</th>
                  <th className="py-2.5 px-3">Deployment Decision</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 font-mono text-2xs text-slate-800">
                {/* Operational Baseline Row */}
                <tr className="bg-blue-50/40">
                  <td className="py-2.5 px-3 font-semibold text-slate-900 font-sans">
                    {experimental_models.operational_baseline?.model || 'Operational XGBoost'}
                    <span className="ml-2 text-2xs font-normal text-blue-700 font-mono">[Current Production]</span>
                  </td>
                  <td className="py-2.5 px-3 font-bold text-blue-900">
                    {experimental_models.operational_baseline?.test_auprc?.toFixed(4)}
                  </td>
                  <td className="py-2.5 px-3">
                    {testMetrics.roc_auc ? testMetrics.roc_auc.toFixed(4) : '0.7973'}
                  </td>
                  <td className="py-2.5 px-3">
                    &lt;0.001
                  </td>
                  <td className="py-2.5 px-3 font-sans font-semibold text-emerald-700">
                    OPERATIONAL (Retained)
                  </td>
                </tr>
                {/* Evaluated GNN Models */}
                {Object.entries(experimental_models.models || {}).map(([key, m]) => {
                  const auMean = m.aggregated_metrics?.test?.auprc?.mean ?? m.mean_test_auprc;
                  const auStd = m.aggregated_metrics?.test?.auprc?.std ?? m.std_test_auprc;
                  const rocMean = m.aggregated_metrics?.test?.roc_auc?.mean ?? m.mean_test_roc_auc;
                  const rocStd = m.aggregated_metrics?.test?.roc_auc?.std ?? m.std_test_roc_auc;
                  const lat = m.latency_benchmark_batch_1024?.per_edge_ms ?? m.latency_ms_per_edge;
                  const dec = m.decision || 'REJECTED - operational pipeline remains XGBoost';

                  return (
                    <tr key={key} className="hover:bg-slate-50">
                      <td className="py-2.5 px-3 font-sans font-medium text-slate-900">
                        {m.architecture || key}
                      </td>
                      <td className="py-2.5 px-3">
                        {auMean !== undefined ? `${auMean.toFixed(4)} ± ${auStd?.toFixed(4) || '0.0000'}` : '—'}
                      </td>
                      <td className="py-2.5 px-3">
                        {rocMean !== undefined ? `${rocMean.toFixed(4)} ± ${rocStd?.toFixed(4) || '0.0000'}` : '—'}
                      </td>
                      <td className="py-2.5 px-3">
                        {lat !== undefined ? lat.toFixed(4) : '—'}
                      </td>
                      <td className="py-2.5 px-3 font-sans font-semibold text-rose-700">
                        {dec}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          {experimental_models.final_decision && (
            <div className="p-3 bg-amber-50/70 border border-amber-200 rounded text-xs text-amber-900 space-y-1">
              <div className="font-semibold text-amber-950">Governance Board Determination</div>
              <div>
                {typeof experimental_models.final_decision === 'string'
                  ? `Governance determination: ${experimental_models.final_decision}. Operational pipeline strictly frozen to XGBoost baseline.`
                  : experimental_models.final_decision.rationale}
              </div>
            </div>
          )}
        </div>
      )}

      {/* Explicit System Limitations Table */}
      <div className="bg-white border border-slate-200 rounded-md p-5 space-y-4">
        <h2 className="text-sm font-semibold text-slate-900 border-b border-slate-100 pb-2">
          Methodological Constraints & Regulatory Governance
        </h2>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
          <div className="p-3 bg-slate-50 rounded space-y-1">
            <div className="font-semibold text-slate-900">Synthetic Enriched Benchmark</div>
            <div className="text-slate-600">Synthetic benchmark with artificially enriched fraud prevalence (50x uplift over IBM AML HI-Small source: original benchmark prevalence 0.103% enriched to 5.177%).</div>
          </div>
          <div className="p-3 bg-slate-50 rounded space-y-1">
            <div className="font-semibold text-slate-900">Uncalibrated Risk Scores</div>
            <div className="text-slate-600">Scores are uncalibrated and saturate near 1.00; ordering among top scores is not meaningful.</div>
          </div>
          <div className="p-3 bg-slate-50 rounded space-y-1">
            <div className="font-semibold text-slate-900">TreeSHAP Interpretability</div>
            <div className="text-slate-600">{governance_limits.shap_caveat || 'SHAP values reflect tree attribution, not causal proof.'}</div>
          </div>
          <div className="p-3 bg-slate-50 rounded space-y-1">
            <div className="font-semibold text-slate-900">Rule Typology Caps</div>
            <div className="text-slate-600">The rule detectors are capped; their counts are not prevalence. {governance_limits.rule_caps || 'Rule alerts serve as contextual signals, not independent legal proof.'}</div>
          </div>
          <div className="p-3 bg-slate-50 rounded space-y-1">
            <div className="font-semibold text-slate-900">Rapid Layering Search Limit</div>
            <div className="text-slate-600">This detector inspects only part of the graph; its counts are not prevalence. Rapid Layering inspects {rapidInspected} of {rapidEligible.toLocaleString()} eligible nodes ({rapidPct}%).</div>
          </div>
          <div className="p-3 bg-slate-50 rounded space-y-1">
            <div className="font-semibold text-slate-900">Circular Transaction Search Limit</div>
            <div className="text-slate-600">This detector inspects only part of the graph; its counts are not prevalence. Search is restricted to SCCs between 3 and 150 nodes; 118,629 single-node/trivial components (and any above the size bound) were excluded as documented in docs/DETECTOR_AUDIT.md. Halts at 50 emitted alerts after examining 183 cycles.</div>
          </div>
          <div className="p-3 bg-slate-50 rounded space-y-1">
            <div className="font-semibold text-slate-900">Tier 1 Corroboration Caveat</div>
            <div className="text-slate-600">Tier 1 corroboration is entity-level (shared account) and weaker than edge-level topological agreement. Corroboration is by shared entity, not by the same transaction.</div>
          </div>
          <div className="p-3 bg-slate-50 rounded space-y-1">
            <div className="font-semibold text-slate-900">Experimental GNN Status</div>
            <div className="text-slate-600">GraphSAGE v2 is experimental and NOT part of operational scoring. Recomputed metrics differ slightly between runs (unexplained; experimental model).</div>
          </div>
          <div className="p-3 bg-slate-50 rounded space-y-1">
            <div className="font-semibold text-slate-900">Surveillance Operational Mode</div>
            <div className="text-slate-600">{governance_limits.surveillance_mode || 'Decision-support tool strictly requiring human compliance analyst review.'}</div>
          </div>
        </div>
      </div>
    </div>
  );
}
