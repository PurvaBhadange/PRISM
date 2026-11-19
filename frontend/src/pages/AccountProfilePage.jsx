import React, { useEffect, useState } from 'react';
import { useParams, Link } from 'react-router-dom';
import { api } from '../services/api';

export default function AccountProfilePage() {
  const { id } = useParams();
  const [profile, setProfile] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    setLoading(true);
    api.getAccount(id)
      .then(setProfile)
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, [id]);

  if (loading) return <div className="py-20 text-center text-xs text-slate-400 font-mono">Loading profile for {id}...</div>;
  if (error || !profile) return <div className="p-6 bg-red-50 text-red-700 text-xs font-mono">{error || 'Account not found'}</div>;

  return (
    <div className="space-y-6">
      <div className="flex items-center space-x-2 text-xs text-slate-500">
        <Link to="/alerts" className="hover:underline text-slate-700">Accounts</Link>
        <span>/</span>
        <span className="font-mono text-slate-900 font-medium">{id}</span>
      </div>

      <div className="bg-white border border-slate-200 rounded-md p-5 flex flex-col md:flex-row justify-between gap-4">
        <div>
          <div className="flex items-center space-x-2">
            {profile.is_flagged ? (
              <span className="px-2 py-0.5 rounded text-xs font-semibold bg-red-50 text-red-700 border border-red-200">
                Flagged in Active Alerts
              </span>
            ) : (
              <span className="px-2 py-0.5 rounded text-xs font-semibold bg-slate-100 text-slate-600">
                Standard Activity Profile
              </span>
            )}
          </div>
          <h1 className="text-xl font-bold font-mono text-slate-900 mt-2">{profile.account_id}</h1>
          <p className="text-xs text-slate-500 mt-1">Bank entity transactional and risk summary.</p>
        </div>

        <div className="flex items-center">
          <Link
            to={`/accounts/${id}/graph`}
            className="px-3.5 py-2 bg-slate-900 text-white rounded text-xs font-medium hover:bg-slate-800"
          >
            Launch Interactive Ego Graph &rarr;
          </Link>
        </div>
      </div>

      {/* Stats Cards */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <div className="bg-white border border-slate-200 rounded-md p-4">
          <div className="text-xs text-slate-500">Total Sent</div>
          <div className="text-lg font-bold font-mono text-slate-900 mt-1">
            ${profile.total_sent_usd.toLocaleString(undefined, { minimumFractionDigits: 2 })}
          </div>
          <div className="text-2xs text-slate-400 font-mono mt-0.5">Out-degree: {profile.out_degree}</div>
        </div>
        <div className="bg-white border border-slate-200 rounded-md p-4">
          <div className="text-xs text-slate-500">Total Received</div>
          <div className="text-lg font-bold font-mono text-slate-900 mt-1">
            ${profile.total_received_usd.toLocaleString(undefined, { minimumFractionDigits: 2 })}
          </div>
          <div className="text-2xs text-slate-400 font-mono mt-0.5">In-degree: {profile.in_degree}</div>
        </div>
        <div className="bg-white border border-slate-200 rounded-md p-4">
          <div className="text-xs text-slate-500">Net Flow</div>
          <div className={`text-lg font-bold font-mono mt-1 ${profile.net_flow_usd >= 0 ? 'text-emerald-700' : 'text-amber-800'}`}>
            ${profile.net_flow_usd.toLocaleString(undefined, { minimumFractionDigits: 2 })}
          </div>
          <div className="text-2xs text-slate-400 font-mono mt-0.5">Txns: {profile.transaction_count}</div>
        </div>
        <div className="bg-white border border-slate-200 rounded-md p-4">
          <div className="text-xs text-slate-500">Associated Alerts</div>
          <div className="text-lg font-bold font-mono text-slate-900 mt-1">
            {profile.associated_alert_ids?.length || 0}
          </div>
          <div className="text-2xs text-slate-400 font-mono mt-0.5">Incidents: {profile.associated_incident_ids?.length || 0}</div>
        </div>
      </div>

      {/* Counterparties Table */}
      <div className="bg-white border border-slate-200 rounded-md p-5 space-y-3">
        <h2 className="text-sm font-semibold text-slate-900 border-b border-slate-100 pb-2">
          Direct Counterparties ({profile.counterparties?.length || 0})
        </h2>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-2 font-mono text-xs">
          {profile.counterparties?.map((cp) => (
            <Link
              key={cp}
              to={`/accounts/${cp}`}
              className="p-2 bg-slate-50 hover:bg-slate-100 rounded text-slate-800 truncate border border-slate-100"
            >
              {cp}
            </Link>
          ))}
        </div>
      </div>
    </div>
  );
}
