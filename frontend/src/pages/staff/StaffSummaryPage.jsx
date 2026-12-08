import { useEffect, useState } from 'react';
import { api } from '../../services/api';
import { useToast } from '../../context/ToastContext';

export default function StaffSummaryPage() {
  const [summary, setSummary] = useState(null);
  const [loading, setLoading] = useState(true);
  const { showToast } = useToast();

  useEffect(() => {
    api
      .get('/api/staff/summary')
      .then(setSummary)
      .catch((err) => showToast(err.message, { type: 'error' }))
      .finally(() => setLoading(false));
  }, [showToast]);

  if (loading) {
    return <div className="h-40 animate-pulse rounded-2xl bg-slate-200" />;
  }

  const cards = [
    { label: "Today's Paid Orders", value: summary?.total_paid_orders_today ?? 0, tone: 'text-slate-900' },
    { label: "Today's Sales", value: `₹${Number(summary?.today_revenue ?? 0).toFixed(2)}`, tone: 'text-teal-700' },
    { label: 'Waiting in Racks (Uncollected)', value: summary?.uncollected_count ?? 0, tone: 'text-amber-700' },
    { label: 'Collected Today', value: summary?.collected_count ?? 0, tone: 'text-emerald-700' },
  ];

  const racks = Object.entries(summary?.rack_breakdown || {});

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Daily Order Summary</h1>
        <p className="text-sm text-slate-500">Live operational snapshot for {summary?.date}</p>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {cards.map((c) => (
          <div key={c.label} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <p className="text-xs font-semibold text-slate-500 uppercase">{c.label}</p>
            <p className={`mt-2 text-3xl font-extrabold ${c.tone}`}>{c.value}</p>
          </div>
        ))}
      </div>

      {racks.length > 0 && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {racks.map(([code, data]) => (
            <div key={code} className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
              <p className="text-xs font-bold tracking-wider text-slate-500 uppercase">{data.rack}</p>
              <div className="mt-2 flex items-baseline justify-between">
                <span className="text-sm font-semibold text-amber-700">Waiting: {data.uncollected}</span>
                <span className="text-sm font-semibold text-emerald-700">Collected: {data.collected}</span>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
