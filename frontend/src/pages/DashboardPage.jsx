import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../services/api';
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer } from 'recharts';

export default function DashboardPage() {
  const [summary, setSummary] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const fetchSummary = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.getSummary();
      setSummary(data);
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

  if (error) {
    return (
      <div className="p-6 bg-red-50 border border-red-200 rounded-md text-slate-900">
        <h3 className="font-semibold text-red-800 text-sm">Failed to connect to PRISM API</h3>
        <p className="text-xs text-red-700 mt-1 font-mono">{error}</p>
        <button
          onClick={fetchSummary}
          className="mt-4 px-3 py-1.5 bg-white border border-red-300 rounded text-xs font-medium text-red-700 hover:bg-red-50"
        >
          Retry Connection
        </button>
      </div>
    );
  }

  const { tier_summary = {}, partition_summary = {}, typology_details = [], recurrence_summary = {}, total_alerts = 0, total_incidents = 0, total_alert_volume = 0 } = summary || {};

  const typologyChartData = typology_details.map((t) => ({
    name: t.name.replace('Transaction', 'Txn').replace(' / Structuring', ''),
    alerts: t.alerts,
    candidates: t.candidates_before_cap,
    cap: t.cap,
  }));

  return (
    <div className="space-y-6">
      {/* Page Title & Scope Banner */}
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Surveillance Operational Overview</h1>
        <p className="text-xs text-slate-500 mt-0.5">
          Laboratory benchmark evaluation (100,000 transactions across 18 days). Batch surveillance run results.
        </p>
      </div>

      {/* Critical Queue Callout */}
      <div className="bg-amber-50/60 border border-amber-200/80 rounded-md p-3.5 text-xs text-amber-950 flex flex-col md:flex-row md:items-center justify-between gap-3">
        <div>
          <span className="font-semibold text-amber-900">Queue Triage Notice:</span> Tier 2 contains{' '}
          <strong className="font-semibold text-amber-950 font-mono">{tier_summary.tier2?.toLocaleString()} alerts</strong> because the operational model uses a recall-oriented threshold (0.0094) calibrated on validation data to capture ~90% of fraud, accepting ~11.5% validation precision.
        </div>
        <Link
          to="/alerts?tier=1"
          className="inline-flex items-center px-3 py-1.5 bg-amber-900 text-white rounded text-xs font-medium hover:bg-amber-800 whitespace-nowrap self-start md:self-auto"
        >
          Review Tier 1 Queue ({tier_summary.tier1?.toLocaleString()})
        </Link>
      </div>

      {/* Metric Cards Row */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <div className="bg-white border border-slate-200 rounded-md p-4">
          <div className="text-xs font-medium text-slate-500">Total Filtered Alerts</div>
          <div className="text-2xl font-bold font-mono text-slate-900 mt-1">{total_alerts.toLocaleString()}</div>
          <div className="text-xs text-slate-500 mt-1">Across 3 confidence tiers</div>
        </div>
        <div className="bg-white border border-slate-200 rounded-md p-4">
          <div className="text-xs font-medium text-slate-500">Clustered Incidents</div>
          <div className="text-2xl font-bold font-mono text-slate-900 mt-1">{total_incidents.toLocaleString()}</div>
          <div className="text-xs text-slate-500 mt-1">Union-Find connected networks</div>
        </div>
        <div className="bg-white border border-slate-200 rounded-md p-4">
          <div className="text-xs font-medium text-slate-500">Tier 1 Corroborated</div>
          <div className="text-2xl font-bold font-mono text-red-700 mt-1">{tier_summary.tier1?.toLocaleString()}</div>
          <div className="text-xs text-slate-500 mt-1">ML + Typology rule agreement</div>
        </div>
        <div className="bg-white border border-slate-200 rounded-md p-4">
          <div className="text-xs font-medium text-slate-500">Flagged Flow Volume</div>
          <div className="text-2xl font-bold font-mono text-slate-900 mt-1">${(total_alert_volume / 1e6).toFixed(1)}M</div>
          <div className="text-xs text-slate-500 mt-1">Total USD transacted on alerted edges</div>
        </div>
      </div>

      {/* Grid: Partitions & Recurrence */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {/* Partition Split */}
        <div className="bg-white border border-slate-200 rounded-md p-5 space-y-3">
          <div className="flex justify-between items-center border-b border-slate-100 pb-2">
            <h2 className="text-sm font-semibold text-slate-900">Temporal Partition Distribution</h2>
            <span className="text-xs text-slate-400 font-mono">18 Days Total</span>
          </div>
          <p className="text-xs text-slate-600">
            Training alerts are in-sample evaluations. Validation and test splits represent out-of-sample surveillance performance.
          </p>
          <div className="space-y-2 pt-1 font-mono text-xs">
            <div className="flex justify-between items-center p-2 rounded bg-slate-50">
              <span className="text-slate-600">Training Split (Days 1–7)</span>
              <span className="font-semibold text-slate-900">{partition_summary.train?.toLocaleString()} alerts</span>
            </div>
            <div className="flex justify-between items-center p-2 rounded bg-slate-50">
              <span className="text-slate-600">Validation Split (Days 7.7–9.2)</span>
              <span className="font-semibold text-slate-900">{partition_summary.val?.toLocaleString()} alerts</span>
            </div>
            <div className="flex justify-between items-center p-2 rounded bg-slate-50">
              <span className="text-slate-600">Held-Out Test Split (Days 9.2–18.7)</span>
              <span className="font-semibold text-slate-900">{partition_summary.test?.toLocaleString()} alerts</span>
            </div>
          </div>
          <div className="pt-2 text-right">
            <Link to="/alerts?partition=test" className="text-xs font-medium text-slate-900 hover:underline">
              Inspect test partition alerts &rarr;
            </Link>
          </div>
        </div>

        {/* Recurrence Distribution */}
        <div className="bg-white border border-slate-200 rounded-md p-5 space-y-3">
          <div className="flex justify-between items-center border-b border-slate-100 pb-2">
            <h2 className="text-sm font-semibold text-slate-900">Entity Temporal Recurrence</h2>
            <span className="text-xs text-slate-400 font-mono">24-Hour Windows</span>
          </div>
          <p className="text-xs text-slate-600">
            Recurrence is computed across discrete 24-hour windows over the transaction timeline of involved entities.
          </p>
          <div className="space-y-2 pt-1 font-mono text-xs">
            <div className="flex justify-between items-center p-2 rounded bg-slate-50">
              <span className="text-slate-600">Seen in 1 window (Suspected)</span>
              <span className="font-semibold text-slate-900">{recurrence_summary.level1?.toLocaleString()}</span>
            </div>
            <div className="flex justify-between items-center p-2 rounded bg-slate-50">
              <span className="text-slate-600">Seen in 2 windows (Multi-Window)</span>
              <span className="font-semibold text-slate-900">{recurrence_summary.level2?.toLocaleString()}</span>
            </div>
            <div className="flex justify-between items-center p-2 rounded bg-slate-50">
              <span className="text-slate-600">Seen in 3+ windows (Recurring Pattern)</span>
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
      <div className="bg-white border border-slate-200 rounded-md p-5 space-y-4">
        <div className="flex justify-between items-center border-b border-slate-100 pb-3">
          <div>
            <h2 className="text-sm font-semibold text-slate-900">Regulatory Typology Detectors</h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Structural heuristic detectors running over the transaction graph. Capped at 50 alerts per detector.
            </p>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-slate-200 text-xs">
            <thead>
              <tr className="text-left font-medium text-slate-500">
                <th className="py-2 pr-4">Typology Rule</th>
                <th className="py-2 px-4">Direct Alerts Emitted</th>
                <th className="py-2 px-4">Candidates Before Cap</th>
                <th className="py-2 px-4">Configured Cap</th>
                <th className="py-2 pl-4">Status & Cap Note</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 font-mono">
              {typology_details.map((t) => (
                <tr key={t.name} className="hover:bg-slate-50/60">
                  <td className="py-2.5 pr-4 font-sans font-medium text-slate-900">{t.name}</td>
                  <td className="py-2.5 px-4 font-semibold text-slate-900">{t.alerts}</td>
                  <td className="py-2.5 px-4 text-slate-600">{t.candidates_before_cap.toLocaleString()}</td>
                  <td className="py-2.5 px-4 text-slate-400">{t.cap}</td>
                  <td className="py-2.5 pl-4 font-sans text-slate-500">
                    {t.candidates_before_cap > t.cap ? (
                      <span className="text-amber-700 bg-amber-50 px-2 py-0.5 rounded border border-amber-200/60">
                        Capped at {t.cap} ({t.candidates_before_cap.toLocaleString()} candidates found)
                      </span>
                    ) : (
                      <span className="text-slate-600">All {t.alerts} candidates emitted</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
