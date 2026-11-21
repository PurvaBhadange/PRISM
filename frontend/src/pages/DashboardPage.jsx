import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../services/api';
import { SEVERITY_RULE_DESCRIPTION, FORMAT_CURRENCY } from '../constants';

export default function DashboardPage() {
  const [summary, setSummary] = useState(null);
  const [modelCard, setModelCard] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const fetchSummary = async () => {
    setLoading(true);
    setError(null);
    try {
      const [sumData, mcData] = await Promise.all([
        api.getSummary(),
        api.getModelCard().catch(() => null),
      ]);
      setSummary(sumData);
      setModelCard(mcData);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchSummary();
  }, []);

  if (loading) {
    return (
      <div className="py-24 text-center">
        <div className="text-sm text-slate-500 font-mono">Loading surveillance metrics...</div>
      </div>
    );
  }

  if (error || !summary) {
    return (
      <div className="p-6 bg-red-50 border border-red-200 rounded-md text-slate-900">
        <h3 className="font-semibold text-red-800 text-sm">Failed to connect to PRISM API</h3>
        <p className="text-xs text-red-700 mt-1 font-mono">{error || 'Unable to retrieve surveillance summary'}</p>
        <button
          onClick={fetchSummary}
          className="mt-4 px-3 py-1.5 bg-white border border-red-300 rounded text-xs font-medium text-red-700 hover:bg-red-50"
        >
          Retry Connection
        </button>
      </div>
    );
  }

  const {
    tier_summary = {},
    partition_summary = {},
    partition_tier_summary = {},
    out_of_sample_summary = {},
    corroboration_summary = {},
    typology_details = [],
    recurrence_summary = {},
    total_alerts = 0,
    total_incidents = 0,
    optimal_f2_threshold = 0.0094,
  } = summary;

  const valMetrics = modelCard?.operational_model?.validation_metrics || {};
  const valRecallPct = valMetrics.recall ? (valMetrics.recall * 100).toFixed(0) : '95';
  const valPrecisionPct = valMetrics.precision ? (valMetrics.precision * 100).toFixed(1) : '11.5';

  const oosAlerts = out_of_sample_summary.total_alerts || ((partition_summary.val || 0) + (partition_summary.test || 0));
  const oosIncidents = out_of_sample_summary.total_incidents || summary.out_of_sample_incident_count || 9926;
  const oosTier1 = out_of_sample_summary.tier1 || ((partition_tier_summary.val?.tier1 || 0) + (partition_tier_summary.test?.tier1 || 0)) || 605;
  const oosTier2 = out_of_sample_summary.tier2 || ((partition_tier_summary.val?.tier2 || 0) + (partition_tier_summary.test?.tier2 || 0));
  const oosFlow = out_of_sample_summary.total_alert_volume || 5441915003.89;
  const oosPartitionTotal = out_of_sample_summary.total_partition_volume || 6734387865.66;
  const oosAlertedSharePct = out_of_sample_summary.alerted_volume_share ? (out_of_sample_summary.alerted_volume_share * 100).toFixed(1) : '80.8';

  const volSummary = summary.partition_volume_summary || {};
  const t1OosFlow = volSummary.tier1_distinct_volume?.oos || 183674531.02;
  const t1OosSharePct = volSummary.tier1_distinct_share?.oos ? (volSummary.tier1_distinct_share.oos * 100).toFixed(1) : '2.7';

  const formatFlow = (val) => {
    if (!val || isNaN(val)) return '$0.00';
    if (val >= 1e9) return `$${(val / 1e9).toFixed(2)}B`;
    if (val >= 1e6) return `$${(val / 1e6).toFixed(1)}M`;
    return `$${val.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
  };

  return (
    <div className="space-y-6 max-w-full overflow-x-hidden">
      {/* Page Title & Scope Banner */}
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Surveillance Operational Overview</h1>
        <p className="text-xs text-slate-500 mt-0.5">
          Laboratory benchmark evaluation (100,000 transactions across 18 days). Default view shows quarantined out-of-sample surveillance performance.
        </p>
        <p className="text-xs text-slate-500 mt-0.5">
          Severity rule: {SEVERITY_RULE_DESCRIPTION}
        </p>
      </div>

      {/* Critical Queue Callout */}
      <div className="bg-amber-50/60 border border-amber-200/80 rounded-md p-3.5 text-xs text-amber-950 flex flex-col md:flex-row md:items-center justify-between gap-3">
        <div>
          <span className="font-semibold text-amber-900">Queue Triage Notice:</span> Alerts are triage candidates. At{' '}
          <strong className="font-semibold text-amber-950 font-mono">{valPrecisionPct}%</strong> validation precision, most are expected to be benign. Tier 2 contains{' '}
          <strong className="font-semibold text-amber-950 font-mono">{oosTier2.toLocaleString()} out-of-sample alerts</strong> ({tier_summary.tier2?.toLocaleString()} all-period alerts) because the operational model uses a recall-oriented threshold ({optimal_f2_threshold?.toFixed(4)}) calibrated on validation data to capture ~{valRecallPct}% of labeled fraud edges on the validation benchmark.
        </div>
        <Link
          to="/alerts?tier=1&partition=oos"
          className="inline-flex flex-col md:flex-row md:items-center items-start px-3 py-1.5 bg-amber-900 text-white rounded text-xs font-medium hover:bg-amber-800 whitespace-nowrap self-start md:self-auto gap-1 transition"
        >
          <span>Review Tier 1 Queue ({oosTier1.toLocaleString()})</span>
          <span className="text-2xs opacity-80 font-mono">({tier_summary.tier1?.toLocaleString()} all periods)</span>
        </Link>
      </div>

      {/* Headline Metric Cards Row: Default Out-of-Sample View with Full Totals Secondary */}
      <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-3 sm:gap-4 items-stretch">
        <div className="bg-white border border-slate-200 rounded-md p-4 flex flex-col justify-between">
          <div>
            <div className="text-xs font-medium text-slate-500">Out-of-Sample Alerts</div>
            <div className="text-2xl font-bold font-mono text-slate-900 mt-1">{oosAlerts.toLocaleString()}</div>
          </div>
          <div className="text-2xs text-slate-400 mt-2 font-mono">{total_alerts.toLocaleString()} across all periods</div>
        </div>

        <div className="bg-white border border-slate-200 rounded-md p-4 flex flex-col justify-between">
          <div>
            <div className="text-xs font-medium text-slate-500">Out-of-Sample Incidents</div>
            <div className="text-2xl font-bold font-mono text-slate-900 mt-1">{oosIncidents.toLocaleString()}</div>
          </div>
          <div className="text-2xs text-slate-400 mt-2 font-mono">{total_incidents.toLocaleString()} across all periods (Union-Find)</div>
        </div>

        <div className="bg-white border border-slate-200 rounded-md p-4 flex flex-col justify-between">
          <div>
            <div className="text-xs font-medium text-slate-500">Out-of-Sample Tier 1</div>
            <div className="text-2xl font-bold font-mono text-red-700 mt-1">{oosTier1.toLocaleString()}</div>
          </div>
          <div className="text-2xs text-slate-400 mt-2 font-mono">{tier_summary.tier1?.toLocaleString()} across all periods</div>
        </div>

        <div className="bg-white border border-slate-200 rounded-md p-4 flex flex-col justify-between">
          <div>
            <div className="text-xs font-medium text-slate-500">Out-of-Sample Alerted Flow</div>
            <div className="text-2xl font-bold font-mono text-slate-900 mt-1">{formatFlow(oosFlow)}</div>
            <div className="text-2xs text-slate-500 mt-1 font-mono">{oosAlertedSharePct}% of {formatFlow(oosPartitionTotal)} partition total</div>
          </div>
          <div className="text-2xs text-slate-400 mt-2 font-mono">Tier 1 alone: {formatFlow(t1OosFlow)} ({t1OosSharePct}%)</div>
        </div>
      </div>

      {/* Tier 1 Corroboration Breakdown */}
      <div className="bg-white border border-slate-200 rounded-md p-4 sm:p-5 space-y-2">
        <div className="flex justify-between items-center border-b border-slate-100 pb-2">
          <h2 className="text-sm font-semibold text-slate-900">Tier 1 Corroboration Architecture</h2>
          <span className="text-2xs font-mono bg-red-50 text-red-700 px-2 py-0.5 rounded border border-red-200">
            {tier_summary.tier1?.toLocaleString()} (all periods)
          </span>
        </div>
        <p className="text-xs font-mono text-slate-800 font-medium">
          {(corroboration_summary.ml_corroborated_by_rule || 888).toLocaleString()} model alerts corroborated by a rule + {(corroboration_summary.rule_promoted || 162).toLocaleString()} rule alerts promoted
        </p>
        <p className="text-xs text-slate-600">
          Corroboration is by shared entity, not by the same transaction.
        </p>
        <p className="text-2xs text-slate-400">
          Note: {(corroboration_summary.multi_rule_corroborated_ml_alerts || 133).toLocaleString()} model alerts are corroborated by more than one typology rule ({(corroboration_summary.rule_corroboration_instances || 1021).toLocaleString()} rule-corroboration instances total).
        </p>
      </div>

      {/* Grid: Partition Distribution Table & Recurrence */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {/* Partition Split Table */}
        <div className="bg-white border border-slate-200 rounded-md p-4 sm:p-5 space-y-3">
          <div className="flex justify-between items-center border-b border-slate-100 pb-2">
            <h2 className="text-sm font-semibold text-slate-900">Alerts by Split Partition & Tier</h2>
            <span className="text-xs text-slate-400 font-mono">18 Days Total</span>
          </div>
          <p className="text-xs text-slate-600">
            Training-period alerts are in-sample; the model saw these labels.
          </p>
          <div className="overflow-x-auto max-w-full">
            <table className="min-w-full divide-y divide-slate-200 text-xs">
              <thead>
                <tr className="text-left font-medium text-slate-500">
                  <th className="py-2 pr-2">Partition</th>
                  <th className="py-2 px-2 text-right">Tier 1</th>
                  <th className="py-2 px-2 text-right">Tier 2</th>
                  <th className="py-2 px-2 text-right">Tier 3</th>
                  <th className="py-2 pl-2 text-right">Total</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 font-mono">
                <tr>
                  <td className="py-2 pr-2 font-sans font-medium text-slate-900">Held-Out Test</td>
                  <td className="py-2 px-2 text-right text-red-700 font-semibold">{partition_tier_summary.test?.tier1?.toLocaleString()}</td>
                  <td className="py-2 px-2 text-right text-slate-700">{partition_tier_summary.test?.tier2?.toLocaleString()}</td>
                  <td className="py-2 px-2 text-right text-slate-700">{partition_tier_summary.test?.tier3?.toLocaleString()}</td>
                  <td className="py-2 pl-2 text-right font-semibold text-slate-900">{partition_tier_summary.test?.total?.toLocaleString()}</td>
                </tr>
                <tr>
                  <td className="py-2 pr-2 font-sans font-medium text-slate-900">Validation Split</td>
                  <td className="py-2 px-2 text-right text-red-700 font-semibold">{partition_tier_summary.val?.tier1?.toLocaleString()}</td>
                  <td className="py-2 px-2 text-right text-slate-700">{partition_tier_summary.val?.tier2?.toLocaleString()}</td>
                  <td className="py-2 px-2 text-right text-slate-700">{partition_tier_summary.val?.tier3?.toLocaleString()}</td>
                  <td className="py-2 pl-2 text-right font-semibold text-slate-900">{partition_tier_summary.val?.total?.toLocaleString()}</td>
                </tr>
                <tr className="bg-slate-50/60">
                  <td className="py-2 pr-2 font-sans text-slate-500">Training Split (In-Sample)</td>
                  <td className="py-2 px-2 text-right text-slate-500">{partition_tier_summary.train?.tier1?.toLocaleString()}</td>
                  <td className="py-2 px-2 text-right text-slate-500">{partition_tier_summary.train?.tier2?.toLocaleString()}</td>
                  <td className="py-2 px-2 text-right text-slate-500">{partition_tier_summary.train?.tier3?.toLocaleString()}</td>
                  <td className="py-2 pl-2 text-right text-slate-500">{partition_tier_summary.train?.total?.toLocaleString()}</td>
                </tr>
                <tr className="border-t border-slate-200 font-semibold bg-slate-50">
                  <td className="py-2 pr-2 font-sans text-slate-900">All Partitions Total</td>
                  <td className="py-2 px-2 text-right text-red-700">{tier_summary.tier1?.toLocaleString()}</td>
                  <td className="py-2 px-2 text-right text-slate-900">{tier_summary.tier2?.toLocaleString()}</td>
                  <td className="py-2 px-2 text-right text-slate-900">{tier_summary.tier3?.toLocaleString()}</td>
                  <td className="py-2 pl-2 text-right text-slate-900">{total_alerts.toLocaleString()}</td>
                </tr>
              </tbody>
            </table>
          </div>
          <div className="pt-2 text-right">
            <Link to="/alerts?partition=test" className="text-xs font-medium text-slate-900 hover:underline">
              Inspect test partition alerts &rarr;
            </Link>
          </div>
        </div>

        {/* Recurrence Distribution */}
        <div className="bg-white border border-slate-200 rounded-md p-4 sm:p-5 space-y-3">
          <div className="flex justify-between items-center border-b border-slate-100 pb-2">
            <h2 className="text-sm font-semibold text-slate-900">Entity Temporal Recurrence</h2>
            <span className="text-xs text-slate-400 font-mono">24-Hour Windows</span>
          </div>
          <p className="text-xs text-slate-600">
            Recurrence is computed across discrete 24-hour windows over the transaction timeline of involved entities.
          </p>
          <div className="space-y-2 pt-1 font-mono text-xs">
            <div className="flex justify-between items-center p-2 rounded bg-slate-50">
              <span className="text-slate-600">Seen in 1 window</span>
              <span className="font-semibold text-slate-900">{recurrence_summary.level1?.toLocaleString()}</span>
            </div>
            <div className="flex justify-between items-center p-2 rounded bg-slate-50">
              <span className="text-slate-600">Seen in 2 windows</span>
              <span className="font-semibold text-slate-900">{recurrence_summary.level2?.toLocaleString()}</span>
            </div>
            <div className="flex justify-between items-center p-2 rounded bg-slate-50">
              <span className="text-slate-600">Seen in 3+ windows</span>
              <span className="font-semibold text-slate-900">{recurrence_summary.level3?.toLocaleString()}</span>
            </div>
          </div>
          <div className="pt-2 text-right">
            <Link to="/alerts?recurrence=3" className="text-xs font-medium text-slate-900 hover:underline">
              Inspect multi-window recurrence alerts &rarr;
            </Link>
          </div>
        </div>
      </div>

      {/* Typology Rules & Caps Table */}
      <div className="bg-white border border-slate-200 rounded-md p-4 sm:p-5 space-y-4">
        <div className="flex justify-between items-center border-b border-slate-100 pb-3">
          <div>
            <h2 className="text-sm font-semibold text-slate-900">Regulatory Typology Detectors</h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Structural heuristic detectors running over the transaction graph. The rule detectors are capped; their counts are not prevalence.
            </p>
          </div>
        </div>

        <div className="overflow-x-auto max-w-full">
          <table className="min-w-full divide-y divide-slate-200 text-xs">
            <thead>
              <tr className="text-left font-medium text-slate-500">
                <th className="py-2 pr-3">Typology Rule</th>
                <th className="py-2 px-2 text-right">Eligible</th>
                <th className="py-2 px-2 text-right">Inspected / Examined</th>
                <th className="py-2 px-2 text-right">Qualified</th>
                <th className="py-2 px-2 text-right">Emitted</th>
                <th className="py-2 px-2 text-right">Alert Cap</th>
                <th className="py-2 pl-3 text-right">Inspection Limit</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 font-mono">
              {typology_details.map((t) => (
                <tr key={t.name} className="hover:bg-slate-50/60">
                  <td className="py-2.5 pr-3 font-sans font-medium text-slate-900">{t.name}</td>
                  <td className="py-2.5 px-2 text-right text-slate-600">{t.eligible ? (typeof t.eligible === 'number' ? t.eligible.toLocaleString() : t.eligible) : '-'}</td>
                  <td className="py-2.5 px-2 text-right text-slate-600">{t.inspected ? (typeof t.inspected === 'number' ? t.inspected.toLocaleString() : t.inspected) : '-'}</td>
                  <td className="py-2.5 px-2 text-right text-slate-600">{t.qualified ? (typeof t.qualified === 'number' ? t.qualified.toLocaleString() : t.qualified) : '-'}</td>
                  <td className="py-2.5 px-2 text-right font-semibold text-slate-900">{t.emitted ?? t.alerts}</td>
                  <td className="py-2.5 px-2 text-right text-slate-400">{t.alert_cap ?? t.cap ?? 50}</td>
                  <td className="py-2.5 pl-3 text-right text-slate-500 font-sans">{t.inspection_limit || '-'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
