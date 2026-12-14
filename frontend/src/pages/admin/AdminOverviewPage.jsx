import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  CheckCircle2,
  Clock,
  Download,
  IndianRupee,
  Layers,
  ShieldCheck,
  ShoppingCart,
  TrendingUp,
  Users,
} from 'lucide-react';
import { api } from '../../services/api';
import { useToast } from '../../context/ToastContext';
import { useInventoryWebSocket } from '../../hooks/useOrderWebSocket';
import InventoryAlertsBanner from '../../components/InventoryAlertsBanner';

export default function AdminOverviewPage() {
  const { showToast } = useToast();
  const [overview, setOverview] = useState(null);
  const [alerts, setAlerts] = useState(null);
  const [includeSample, setIncludeSample] = useState(true);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    Promise.all([
      api.get(`/api/admin/overview?include_sample=${includeSample}`),
      api.get('/api/inventory/alerts').catch(() => null),
    ])
      .then(([ov, al]) => {
        setOverview(ov);
        if (al) setAlerts(al);
      })
      .catch((err) => showToast(err.message, { type: 'error' }))
      .finally(() => setLoading(false));
  }, [includeSample, showToast]);

  useInventoryWebSocket((msg) => {
    if (msg?.event === 'inventory_updated' && msg.alerts) {
      setAlerts(msg.alerts);
    }
  }, true);

  const handleExportCsv = async () => {
    try {
      const csvText = await api.get(`/api/admin/reports/orders.csv?include_sample=${includeSample}`);
      const blob = new Blob([csvText], { type: 'text/csv;charset=utf-8;' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `smartfoodcourt_orders_${includeSample ? 'all' : 'live'}.csv`;
      a.click();
      URL.revokeObjectURL(url);
      showToast('CSV report downloaded.', { type: 'success' });
    } catch (err) {
      showToast(err.message, { type: 'error' });
    }
  };

  const kpis = [
    { label: 'Total Paid Orders', value: overview?.paid_orders_count ?? 0, icon: ShoppingCart, color: 'bg-indigo-50 text-indigo-700' },
    { label: 'Uncollected Orders', value: overview?.uncollected_orders ?? overview?.pending_orders ?? 0, icon: Clock, color: 'bg-amber-50 text-amber-700' },
    { label: 'Collected Orders', value: overview?.collected_orders ?? overview?.completed_orders ?? 0, icon: CheckCircle2, color: 'bg-emerald-50 text-emerald-800' },
    { label: 'Successful Payments', value: overview?.successful_payments_count ?? 0, icon: ShieldCheck, color: 'bg-sky-50 text-sky-700' },
    { label: 'Total Sales', value: `₹${Number(overview?.total_revenue ?? 0).toLocaleString('en-IN', { minimumFractionDigits: 2 })}`, icon: IndianRupee, color: 'bg-teal-50 text-teal-700' },
    { label: "Today's Sales", value: `₹${Number(overview?.todays_revenue ?? 0).toLocaleString('en-IN', { minimumFractionDigits: 2 })}`, icon: TrendingUp, color: 'bg-emerald-50 text-emerald-700' },
    { label: 'Registered Students', value: overview?.total_students ?? 0, icon: Users, color: 'bg-slate-100 text-slate-700' },
    { label: 'Menu Catalogue Items', value: overview?.total_menu_items ?? 0, icon: Layers, color: 'bg-purple-50 text-purple-700' },
  ];

  const racks = Object.values(overview?.rack_breakdown || {});

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Executive Overview</h1>
          <p className="text-sm text-slate-500">
            Real-time campus food court KPIs ({overview?.live_orders_count ?? 0} live orders, {overview?.sample_orders_count ?? 0} sample ML history records).
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <label className="inline-flex cursor-pointer items-center gap-2 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 shadow-sm">
            <input
              type="checkbox"
              checked={includeSample}
              onChange={(e) => setIncludeSample(e.target.checked)}
              className="h-4 w-4 accent-teal-600"
            />
            Include Sample Historical Data
          </label>
          <button
            type="button"
            onClick={handleExportCsv}
            className="inline-flex items-center gap-2 rounded-xl bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800"
          >
            <Download className="h-4 w-4" aria-hidden="true" />
            Export Orders CSV
          </button>
        </div>
      </div>

      {loading ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {[1, 2, 3, 4, 5, 6, 7, 8].map((n) => (
            <div key={n} className="h-28 animate-pulse rounded-2xl bg-slate-200" />
          ))}
        </div>
      ) : (
        <>
          <InventoryAlertsBanner
            alerts={alerts}
            manageLinkTo="/admin/menu"
            manageLabel="Open Menu & Inventory"
          />
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {kpis.map((k) => {
              const Icon = k.icon;
              return (
                <div key={k.label} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
                  <div className="flex items-center justify-between">
                    <p className="text-xs font-semibold text-slate-500 uppercase">{k.label}</p>
                    <span className={`rounded-xl p-2 ${k.color}`}>
                      <Icon className="h-4 w-4" aria-hidden="true" />
                    </span>
                  </div>
                  <p className="mt-3 text-2xl font-extrabold text-slate-900">{k.value}</p>
                </div>
              );
            })}
          </div>

          {/* Orders Grouped by Pickup Rack + Popular Items & Peak Hours */}
          <div className="grid gap-5 lg:grid-cols-3">
            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="mb-3 flex items-center justify-between">
                <h2 className="text-sm font-bold text-slate-900">Orders by Rack (A–D)</h2>
                <Link to="/admin/lanes" className="text-xs font-semibold text-teal-700 hover:underline">
                  Configure Racks
                </Link>
              </div>
              <div className="grid grid-cols-2 gap-2.5 text-xs">
                {racks.map((r) => (
                  <div key={r.rack} className="rounded-xl border border-slate-200 bg-slate-50 p-3">
                    <p className="font-extrabold text-slate-900">{r.rack}</p>
                    <p className="mt-1 text-amber-700 font-semibold">Uncollected: {r.uncollected}</p>
                    <p className="text-emerald-700 font-semibold">Collected: {r.collected}</p>
                  </div>
                ))}
              </div>
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="mb-3 flex items-center justify-between">
                <h2 className="text-sm font-bold text-slate-900">Top Popular Food Items</h2>
                <Link to="/admin/analytics" className="text-xs font-semibold text-teal-700 hover:underline">
                  Full Analytics
                </Link>
              </div>
              <ul className="space-y-2 text-xs">
                {(overview?.popular_items || []).map((item) => (
                  <li key={item.name} className="flex items-center justify-between rounded-lg bg-slate-50 px-3 py-2">
                    <span className="truncate font-semibold text-slate-800">{item.name}</span>
                    <span className="font-mono font-bold text-teal-700">{item.quantity} sold</span>
                  </li>
                ))}
                {(!overview?.popular_items || overview.popular_items.length === 0) && (
                  <li className="text-slate-400">No item sales yet.</li>
                )}
              </ul>
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="mb-3 flex items-center justify-between">
                <h2 className="text-sm font-bold text-slate-900">Peak Ordering Hours</h2>
                <Link to="/admin/analytics" className="text-xs font-semibold text-teal-700 hover:underline">
                  ML Forecast
                </Link>
              </div>
              <ul className="space-y-2 text-xs">
                {(overview?.peak_hours || []).map((hr) => (
                  <li key={hr.hour} className="flex items-center justify-between rounded-lg bg-slate-50 px-3 py-2">
                    <span className="font-mono font-bold text-slate-800">{hr.hour}</span>
                    <span className="font-semibold text-indigo-700">{hr.orders} orders</span>
                  </li>
                ))}
                {(!overview?.peak_hours || overview.peak_hours.length === 0) && (
                  <li className="text-slate-400">No peak hour data yet.</li>
                )}
              </ul>
            </div>
          </div>
        </>
      )}

      <div className="grid gap-4 md:grid-cols-3">
        <Link to="/admin/menu" className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm transition hover:border-teal-400">
          <h2 className="font-bold text-slate-900">Manage Food Menu &amp; Stock</h2>
          <p className="mt-1 text-xs text-slate-500">Add items, upload food images, adjust prices, and toggle availability.</p>
        </Link>
        <Link to="/admin/analytics" className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm transition hover:border-teal-400">
          <h2 className="font-bold text-slate-900">Analytics &amp; ML Forecasts</h2>
          <p className="mt-1 text-xs text-slate-500">Inspect Recharts daily/weekly sales trends, demand predictions, and peak hours.</p>
        </Link>
        <Link to="/admin/reports" className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm transition hover:border-teal-400">
          <h2 className="font-bold text-slate-900">Wastage &amp; Operations Reports</h2>
          <p className="mt-1 text-xs text-slate-500">Log measured food wastage and export academic evaluation reports.</p>
        </Link>
      </div>
    </div>
  );
}
