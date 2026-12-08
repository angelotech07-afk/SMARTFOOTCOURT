import { useMemo, useState } from 'react';
import { CheckCircle2, Clock, RefreshCw, Search } from 'lucide-react';
import { COLLECTED_STATUSES, StatusBadge } from '../../components/StatusStepper';

export default function StaffCollectionHistoryPage({ orders = [], loading, onRefresh }) {
  const [rackFilter, setRackFilter] = useState('ALL');
  const [search, setSearch] = useState('');

  const collectedOrders = useMemo(() => {
    const base = orders
      .filter((o) => COLLECTED_STATUSES.includes(o.status))
      .sort((a, b) => new Date(b.collected_at || b.updated_at) - new Date(a.collected_at || a.updated_at));

    return base.filter((o) => {
      const rackOk = rackFilter === 'ALL' || o.pickup_lane === rackFilter;
      const q = search.trim().toUpperCase();
      if (!q) return rackOk;
      const hay = [
        o.pickup_token,
        o.order_number,
        o.student_name,
        o.student_roll_number,
        o.collected_by_name,
      ]
        .filter(Boolean)
        .join(' ')
        .toUpperCase();
      return rackOk && hay.includes(q);
    });
  }, [orders, rackFilter, search]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Collection History</h1>
          <p className="text-sm text-slate-500">
            Completed pickups verified by counter staff with handover timestamp and staff audit details.
          </p>
        </div>
        <button
          type="button"
          onClick={onRefresh}
          className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
        >
          <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
          Refresh
        </button>
      </div>

      {/* Filters */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="relative min-w-[240px] flex-1">
          <Search
            className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-slate-400"
            aria-hidden="true"
          />
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Filter by token (A1), order #, student, or staff..."
            aria-label="Filter collection history"
            className="w-full rounded-xl border border-slate-300 py-2 pr-3 pl-9 text-sm"
          />
        </div>

        <div className="flex items-center gap-1.5">
          {(['ALL', 'A', 'B', 'C', 'D']).map((code) => (
            <button
              key={code}
              type="button"
              onClick={() => setRackFilter(code)}
              className={`rounded-xl px-3 py-1.5 text-xs font-bold transition ${
                rackFilter === code
                  ? 'bg-slate-900 text-white'
                  : 'border border-slate-200 text-slate-700 hover:bg-slate-50'
              }`}
            >
              {code === 'ALL' ? `All (${collectedOrders.length})` : `Rack ${code}`}
            </button>
          ))}
        </div>
      </div>

      {/* History Table */}
      <div className="rounded-2xl border border-slate-200 bg-white shadow-sm">
        {loading ? (
          <div className="p-8 text-center text-sm text-slate-500">Loading collection history...</div>
        ) : collectedOrders.length === 0 ? (
          <div className="p-12 text-center text-sm text-slate-500">
            No collected orders match your filter yet.
          </div>
        ) : (
          <div tabIndex={0} role="region" aria-labelledby="staff-history-cap" className="table-wrapper max-h-[70vh]">
            <table className="w-full border-collapse text-left text-xs">
              <caption id="staff-history-cap" className="visually-hidden">
                Completed order collection history
              </caption>
              <thead className="bg-slate-50 font-bold text-slate-600 uppercase">
                <tr>
                  <th scope="col" className="px-4 py-3">Token &amp; Rack</th>
                  <th scope="col" className="px-4 py-3">Order #</th>
                  <th scope="col" className="px-4 py-3">Student</th>
                  <th scope="col" className="px-4 py-3">Items</th>
                  <th scope="col" className="px-4 py-3">Collected At</th>
                  <th scope="col" className="px-4 py-3">Handed Over By</th>
                  <th scope="col" className="px-4 py-3">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {collectedOrders.map((ord) => (
                  <tr key={ord.id} className="hover:bg-slate-50">
                    <td className="px-4 py-3">
                      <span className="rounded-md bg-slate-900 px-2 py-0.5 font-mono text-xs font-bold text-white">
                        {ord.pickup_token || '—'}
                      </span>
                      {ord.pickup_lane && (
                        <span className="ml-1.5 font-semibold text-teal-800">
                          Rack {ord.pickup_lane}
                        </span>
                      )}
                    </td>
                    <td className="px-4 py-3 font-mono font-semibold text-slate-900">
                      {ord.order_number}
                    </td>
                    <td className="px-4 py-3 text-slate-700">
                      {ord.student_name}
                      {ord.student_roll_number ? ` (${ord.student_roll_number})` : ''}
                    </td>
                    <td className="px-4 py-3 text-slate-600">
                      {ord.items?.map((i) => `${i.quantity}× ${i.item_name_snapshot}`).join(', ')}
                    </td>
                    <td className="px-4 py-3 text-slate-600">
                      <span className="inline-flex items-center gap-1">
                        <Clock className="h-3 w-3 text-slate-400" aria-hidden="true" />
                        {ord.collected_at ? new Date(ord.collected_at).toLocaleString() : '—'}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-slate-700">
                      <span className="inline-flex items-center gap-1 font-semibold">
                        <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" aria-hidden="true" />
                        {ord.collected_by_name || ord.collection_confirmed_by_name || 'Counter Staff'}
                      </span>
                      {ord.collection_method && (
                        <span className="ml-1 rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[10px] text-slate-600">
                          {ord.collection_method}
                        </span>
                      )}
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge status={ord.status} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
