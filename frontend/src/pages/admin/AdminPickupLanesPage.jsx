import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  ExternalLink,
  Layers,
  RefreshCw,
  Save,
  Sliders,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import { api } from '../../services/api';
import { useToast } from '../../context/ToastContext';
import { StatusBadge } from '../../components/StatusStepper';
import { useOrderWebSocket } from '../../hooks/useOrderWebSocket';

export default function AdminPickupLanesPage() {
  const { showToast } = useToast();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [draftLanes, setDraftLanes] = useState([]);
  const [selectedLaneTab, setSelectedLaneTab] = useState('ALL');

  const fetchOverview = useCallback(async () => {
    try {
      const res = await api.get('/api/admin/pickup/lanes');
      setData(res);
      setDraftLanes(
        (res?.lanes || []).map((l) => ({
          lane_code: l.config.lane_code,
          is_active: l.config.is_active,
          capacity_weight: l.config.capacity_weight,
          rack_count: l.config.rack_count,
        }))
      );
    } catch (err) {
      showToast(err.message, { type: 'error', title: 'Failed to load lanes' });
    } finally {
      setLoading(false);
    }
  }, [showToast]);

  useEffect(() => {
    fetchOverview();
  }, [fetchOverview]);

  const handleWsEvent = useCallback(
    (msg) => {
      if (msg?.event && msg.event !== 'connected') {
        fetchOverview();
      }
    },
    [fetchOverview]
  );

  useOrderWebSocket('staff', handleWsEvent, true);

  const handleQuickLaneCount = async (count) => {
    setSaving(true);
    try {
      await api.put('/api/admin/pickup/lanes', { active_lane_count: count });
      showToast(`Activated ${count} pickup lanes.`, { type: 'success', title: 'Lanes Updated' });
      await fetchOverview();
    } catch (err) {
      showToast(err.message, { type: 'error', title: 'Update Failed' });
    } finally {
      setSaving(false);
    }
  };

  const handleSaveDraft = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      await api.put('/api/admin/pickup/lanes', { lanes: draftLanes });
      showToast('Pickup lane configuration saved.', {
        type: 'success',
        title: 'Configuration Saved',
      });
      await fetchOverview();
    } catch (err) {
      showToast(err.message, { type: 'error', title: 'Save Failed' });
    } finally {
      setSaving(false);
    }
  };

  const updateDraftField = (laneCode, field, value) => {
    setDraftLanes((prev) =>
      prev.map((item) => (item.lane_code === laneCode ? { ...item, [field]: value } : item))
    );
  };

  const browserOrders = useMemo(() => {
    if (!data?.lanes) return [];
    const list =
      selectedLaneTab === 'ALL'
        ? data.lanes.flatMap((l) => l.orders || [])
        : data.lanes.find((l) => l.config.lane_code === selectedLaneTab)?.orders || [];
    return [...list].sort((a, b) => new Date(b.created_at) - new Date(a.created_at));
  }, [data, selectedLaneTab]);

  if (loading) {
    return (
      <div className="space-y-4">
        <div className="h-24 animate-pulse rounded-2xl bg-slate-200" />
        <div className="h-64 animate-pulse rounded-2xl bg-slate-200" />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">
            Pickup Racks (A–D) &amp; Collection Monitoring
          </h1>
          <p className="text-sm text-slate-500">
            Configure active pickup racks (1 to 4), capacity weights, and monitor uncollected vs collected tokens per rack.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link
            to="/display"
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1.5 rounded-xl border border-teal-200 bg-teal-50 px-3.5 py-2 text-xs font-bold text-teal-800 hover:bg-teal-100"
          >
            <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
            Live Display Board
          </Link>
          <button
            type="button"
            onClick={fetchOverview}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            Refresh
          </button>
        </div>
      </div>

      {/* KPI Metrics */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
          <p className="text-xs font-bold uppercase text-slate-500">Active Pickup Racks</p>
          <p className="mt-1 text-2xl font-black text-slate-900">
            {data?.active_lane_count ?? 4} / 4
          </p>
          <div className="mt-2 flex gap-1.5">
            {[1, 2, 3, 4].map((cnt) => (
              <button
                key={cnt}
                type="button"
                disabled={saving}
                onClick={() => handleQuickLaneCount(cnt)}
                className={`rounded-lg px-2.5 py-1 text-xs font-bold transition ${
                  data?.active_lane_count === cnt
                    ? 'bg-teal-600 text-white'
                    : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
                }`}
              >
                {cnt} {cnt === 1 ? 'Rack' : 'Racks'}
              </button>
            ))}
          </div>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
          <p className="flex items-center gap-1.5 text-xs font-bold uppercase text-slate-500">
            <Clock className="h-3.5 w-3.5 text-indigo-600" aria-hidden="true" />
            Avg Prep &amp; Pack Time
          </p>
          <p className="mt-1 text-2xl font-black text-slate-900">
            {data?.avg_prep_time_minutes != null ? `${data.avg_prep_time_minutes} min` : '—'}
          </p>
          <p className="mt-1 text-xs text-slate-500">Confirmed to Packed Ready</p>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
          <p className="flex items-center gap-1.5 text-xs font-bold uppercase text-slate-500">
            <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" aria-hidden="true" />
            Avg Collection Time
          </p>
          <p className="mt-1 text-2xl font-black text-slate-900">
            {data?.avg_collection_time_minutes != null
              ? `${data.avg_collection_time_minutes} min`
              : '—'}
          </p>
          <p className="mt-1 text-xs text-slate-500">Ready on Rack to Student Pickup</p>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
          <p className="flex items-center gap-1.5 text-xs font-bold uppercase text-slate-500">
            <AlertTriangle className="h-3.5 w-3.5 text-amber-600" aria-hidden="true" />
            Uncollected Orders
          </p>
          <p className="mt-1 text-2xl font-black text-amber-700">
            {data?.uncollected_orders?.length || 0}
          </p>
          <p className="mt-1 text-xs text-slate-500">Paid &amp; awaiting QR pickup</p>
        </div>
      </div>

      {/* Lane Configuration & Live Counts */}
      <form
        onSubmit={handleSaveDraft}
        className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"
      >
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <Sliders className="h-5 w-5 text-teal-600" aria-hidden="true" />
            <div>
              <h2 className="text-base font-bold text-slate-900">
                Lane Enablement, Capacity Weights &amp; Rack Settings
              </h2>
              <p className="text-xs text-slate-500">
                Disable a lane temporarily during maintenance or raise its weight for high-throughput periods.
              </p>
            </div>
          </div>
          <button
            type="submit"
            disabled={saving}
            className="inline-flex items-center gap-1.5 rounded-xl bg-slate-900 px-4 py-2 text-xs font-bold text-white hover:bg-slate-800 disabled:opacity-60"
          >
            <Save className="h-3.5 w-3.5" aria-hidden="true" />
            {saving ? 'Saving…' : 'Save Lane Settings'}
          </button>
        </div>

        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
          {(data?.lanes || []).map((laneStat) => {
            const code = laneStat.config.lane_code;
            const draft = draftLanes.find((d) => d.lane_code === code) || laneStat.config;

            return (
              <div
                key={code}
                className={`rounded-2xl border p-4 transition ${
                  draft.is_active
                    ? 'border-slate-200 bg-slate-50/70'
                    : 'border-rose-200 bg-rose-50/50 opacity-85'
                }`}
              >
                <div className="flex items-center justify-between">
                  <span className="text-lg font-black text-slate-900">RACK {code}</span>
                  <label className="inline-flex cursor-pointer items-center gap-1.5 text-xs font-bold">
                    <input
                      type="checkbox"
                      checked={Boolean(draft.is_active)}
                      onChange={(e) => updateDraftField(code, 'is_active', e.target.checked)}
                      className="h-4 w-4 rounded border-slate-300 text-teal-600"
                    />
                    {draft.is_active ? 'Enabled' : 'Disabled'}
                  </label>
                </div>

                <div className="mt-3 grid grid-cols-3 gap-2 text-xs">
                  <div className="rounded-lg border border-slate-200 bg-white p-2">
                    <span className="text-slate-500">Paid / Waiting</span>
                    <p className="font-mono text-base font-bold text-amber-700">
                      {laneStat.pending_count}
                    </p>
                  </div>
                  <div className="rounded-lg border border-slate-200 bg-white p-2">
                    <span className="text-slate-500">Delayed (&gt;15m)</span>
                    <p className="font-mono text-base font-bold text-rose-700">
                      {laneStat.delayed_count}
                    </p>
                  </div>
                  <div className="rounded-lg border border-slate-200 bg-white p-2">
                    <span className="text-slate-500">Collected</span>
                    <p className="font-mono text-base font-bold text-emerald-700">
                      {laneStat.collected_count}
                    </p>
                  </div>
                </div>

                <div className="mt-3 grid grid-cols-2 gap-2">
                  <div>
                    <label
                      htmlFor={`weight-${code}`}
                      className="mb-1 block text-[11px] font-bold text-slate-600"
                    >
                      Weight (1-10)
                    </label>
                    <input
                      id={`weight-${code}`}
                      type="number"
                      min={1}
                      max={10}
                      value={draft.capacity_weight}
                      onChange={(e) =>
                        updateDraftField(code, 'capacity_weight', Number(e.target.value) || 1)
                      }
                      className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-bold"
                    />
                  </div>
                  <div>
                    <label
                      htmlFor={`racks-${code}`}
                      className="mb-1 block text-[11px] font-bold text-slate-600"
                    >
                      Racks (1-20)
                    </label>
                    <input
                      id={`racks-${code}`}
                      type="number"
                      min={1}
                      max={20}
                      value={draft.rack_count}
                      onChange={(e) =>
                        updateDraftField(code, 'rack_count', Number(e.target.value) || 1)
                      }
                      className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-bold"
                    />
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      </form>

      {/* Uncollected Orders Waiting on Racks */}
      {data?.uncollected_orders?.length > 0 && (
        <div className="rounded-2xl border border-amber-200 bg-amber-50/50 p-5 shadow-sm">
          <h2 className="mb-3 flex items-center gap-2 text-sm font-bold text-amber-900">
            <AlertTriangle className="h-4 w-4 text-amber-600" aria-hidden="true" />
            Paid Orders Awaiting QR Collection ({data.uncollected_orders.length})
          </h2>
          <div className="table-wrapper rounded-xl border border-amber-200 bg-white">
            <table className="min-w-full text-left text-xs">
              <thead className="bg-amber-50 text-amber-900">
                <tr>
                  <th scope="col" className="px-3 py-2 font-bold">Token</th>
                  <th scope="col" className="px-3 py-2 font-bold">Rack</th>
                  <th scope="col" className="px-3 py-2 font-bold">Order</th>
                  <th scope="col" className="px-3 py-2 font-bold">Student</th>
                  <th scope="col" className="px-3 py-2 font-bold">Paid At</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {data.uncollected_orders.map((ord) => (
                  <tr key={ord.id}>
                    <td className="px-3 py-2 font-mono font-bold text-slate-900">
                      {ord.pickup_token}
                    </td>
                    <td className="px-3 py-2 font-semibold">
                      Rack {ord.pickup_lane}
                    </td>
                    <td className="px-3 py-2 font-mono text-slate-600">{ord.order_number}</td>
                    <td className="px-3 py-2 text-slate-700">{ord.student_name}</td>
                    <td className="px-3 py-2 text-slate-500">
                      {ord.confirmed_at ? new Date(ord.confirmed_at).toLocaleTimeString() : '—'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Orders Grouped by Lane */}
      <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
            <h2 className="flex items-center gap-2 text-base font-bold text-slate-900">
            <Layers className="h-4 w-4 text-teal-600" aria-hidden="true" />
            Orders by Pickup Rack ({browserOrders.length})
          </h2>
          <div className="flex gap-1.5">
            {['ALL', 'A', 'B', 'C', 'D'].map((tab) => (
              <button
                key={tab}
                type="button"
                onClick={() => setSelectedLaneTab(tab)}
                className={`rounded-lg px-3 py-1.5 text-xs font-bold ${
                  selectedLaneTab === tab
                    ? 'bg-slate-900 text-white'
                    : 'border border-slate-200 text-slate-700 hover:bg-slate-50'
                }`}
              >
                {tab === 'ALL' ? 'All Racks' : `Rack ${tab}`}
              </button>
            ))}
          </div>
        </div>

        <div className="table-wrapper rounded-xl border border-slate-200">
          <table className="min-w-full text-left text-xs">
            <thead className="bg-slate-50 text-slate-700">
              <tr>
                <th scope="col" className="px-3 py-2.5 font-bold">Token</th>
                <th scope="col" className="px-3 py-2.5 font-bold">Lane / Rack</th>
                <th scope="col" className="px-3 py-2.5 font-bold">Order</th>
                <th scope="col" className="px-3 py-2.5 font-bold">Student</th>
                <th scope="col" className="px-3 py-2.5 font-bold">Status</th>
                <th scope="col" className="px-3 py-2.5 font-bold">Packing</th>
                <th scope="col" className="px-3 py-2.5 font-bold">Handover</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {browserOrders.slice(0, 60).map((ord) => (
                <tr key={ord.id} className="hover:bg-slate-50">
                  <td className="px-3 py-2 font-mono font-bold text-slate-900">
                    {ord.pickup_token || '—'}
                  </td>
                  <td className="px-3 py-2 font-semibold">
                    {ord.pickup_lane ? `Lane ${ord.pickup_lane}` : '—'}{' '}
                    {ord.pickup_rack ? `(${ord.pickup_rack})` : ''}
                  </td>
                  <td className="px-3 py-2 font-mono text-slate-600">{ord.order_number}</td>
                  <td className="px-3 py-2 text-slate-700">{ord.student_name}</td>
                  <td className="px-3 py-2">
                    <StatusBadge status={ord.status} />
                  </td>
                  <td className="px-3 py-2 font-medium text-slate-600">
                    {ord.packing_status || 'PENDING'}
                  </td>
                  <td className="px-3 py-2 text-slate-600">
                    {ord.collection_method
                      ? `${ord.collection_method}${ord.collected_by_name ? ` (${ord.collected_by_name})` : ''}`
                      : 'Pending'}
                  </td>
                </tr>
              ))}
              {browserOrders.length === 0 && (
                <tr>
                  <td colSpan={7} className="px-4 py-8 text-center text-slate-400">
                    No lane-assigned orders recorded yet.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
