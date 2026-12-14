import { useCallback, useEffect, useState } from 'react';
import { History, PackagePlus, RefreshCw, Search } from 'lucide-react';
import { api } from '../../services/api';
import { useToast } from '../../context/ToastContext';
import { useInventoryWebSocket } from '../../hooks/useOrderWebSocket';
import FoodImage from '../../components/FoodImage';
import FoodTypeBadge from '../../components/FoodTypeBadge';
import NativeDialog from '../../components/NativeDialog';
import InventoryAlertsBanner, { StockStatusBadge } from '../../components/InventoryAlertsBanner';

const RESTOCK_REASONS = [
  'New Batch',
  'Additional Preparation',
  'Morning Prep',
  'Evening Prep',
  'Kitchen Replenishment',
];

export default function StaffInventoryPage({ onAlertsChange }) {
  const { showToast } = useToast();
  const [tab, setTab] = useState('stock');
  const [categories, setCategories] = useState([]);
  const [items, setItems] = useState([]);
  const [alerts, setAlerts] = useState(null);
  const [movements, setMovements] = useState([]);
  const [loading, setLoading] = useState(true);

  const [searchTerm, setSearchTerm] = useState('');
  const [catFilter, setCatFilter] = useState('all');
  const [statusFilter, setStatusFilter] = useState('ALL');
  const [movementItemFilter, setMovementItemFilter] = useState('all');

  const [restockTarget, setRestockTarget] = useState(null);
  const [restockQty, setRestockQty] = useState('20');
  const [restockReason, setRestockReason] = useState('New Batch');
  const [restockNotes, setRestockNotes] = useState('');
  const [updateDailyPrep, setUpdateDailyPrep] = useState(true);
  const [submitting, setSubmitting] = useState(false);

  const loadData = useCallback(async () => {
    try {
      const params = new URLSearchParams();
      if (searchTerm.trim()) params.set('search', searchTerm.trim());
      if (catFilter !== 'all') params.set('category_id', catFilter);
      if (statusFilter !== 'ALL') params.set('stock_status', statusFilter);

      const movParams = new URLSearchParams({ limit: '120' });
      if (movementItemFilter !== 'all') movParams.set('food_item_id', movementItemFilter);

      const [cats, invItems, alertRes, movRes] = await Promise.all([
        api.get('/api/menu/categories?include_inactive=true'),
        api.get(`/api/inventory?${params.toString()}`),
        api.get('/api/inventory/alerts'),
        api.get(`/api/inventory/movements?${movParams.toString()}`),
      ]);
      setCategories(cats);
      setItems(invItems);
      setAlerts(alertRes);
      setMovements(movRes);
      onAlertsChange?.(alertRes);
    } catch (err) {
      showToast(err.message, { type: 'error', title: 'Inventory Load Error' });
    } finally {
      setLoading(false);
    }
  }, [searchTerm, catFilter, statusFilter, movementItemFilter, onAlertsChange, showToast]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleWsInventory = useCallback(
    (msg) => {
      if (msg?.event === 'inventory_updated') {
        if (msg.alerts) {
          setAlerts(msg.alerts);
          onAlertsChange?.(msg.alerts);
        }
        loadData();
      }
    },
    [loadData, onAlertsChange]
  );

  useInventoryWebSocket(handleWsInventory, true);

  const openRestock = (item) => {
    setRestockTarget(item);
    setRestockQty('20');
    setRestockReason('New Batch');
    setRestockNotes('');
    setUpdateDailyPrep(true);
  };

  const handleConfirmRestock = async (e) => {
    e.preventDefault();
    if (!restockTarget || submitting) return;
    const qty = Number(restockQty);
    if (!Number.isInteger(qty) || qty < 1) {
      showToast('Enter a valid whole number quantity of at least 1.', { type: 'error' });
      return;
    }

    setSubmitting(true);
    try {
      const updated = await api.post(`/api/inventory/${restockTarget.food_item_id}/restock`, {
        quantity: qty,
        reason: restockReason,
        update_daily_prepared: updateDailyPrep,
        notes: restockNotes.trim() || null,
      });
      showToast(
        `Added +${qty} ${updated.unit} to ${updated.name} (New stock: ${updated.current_stock}).`,
        { type: 'success', title: 'Stock Updated' }
      );
      setRestockTarget(null);
      await loadData();
    } catch (err) {
      showToast(err.message, { type: 'error', title: 'Restock Failed' });
    } finally {
      setSubmitting(false);
    }
  };

  const handleToggleAvail = async (item) => {
    try {
      const updated = await api.patch(`/api/inventory/${item.food_item_id}/availability`, {
        is_available: !item.is_available,
      });
      showToast(
        `${updated.name} marked ${updated.is_available ? 'Available' : 'Temporarily Unavailable'}.`,
        { type: 'info' }
      );
      await loadData();
    } catch (err) {
      showToast(err.message, { type: 'error' });
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Kitchen Inventory &amp; Batch Restocking</h1>
          <p className="text-sm text-slate-500">
            Add newly prepared food batches (+quantity), monitor low-stock alerts, toggle temporary availability, and inspect stock movements.
          </p>
        </div>

        <button
          type="button"
          onClick={loadData}
          className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
        >
          <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
          Refresh Stock
        </button>
      </div>

      {/* Live Low-Stock & Out-of-Stock Banner */}
      <InventoryAlertsBanner alerts={alerts} onQuickRestock={openRestock} />

      {/* Summary KPI Strip */}
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <button
          type="button"
          onClick={() => { setTab('stock'); setStatusFilter('ALL'); }}
          className="rounded-2xl border border-slate-200 bg-white p-4 text-left shadow-2xs transition hover:border-slate-300"
        >
          <p className="text-xs font-bold text-slate-500 uppercase">Total Menu Items</p>
          <p className="mt-1 font-mono text-2xl font-black text-slate-900">
            {(alerts?.in_stock_count ?? 0) + (alerts?.total_alert_count ?? 0)}
          </p>
        </button>
        <button
          type="button"
          onClick={() => { setTab('stock'); setStatusFilter('IN_STOCK'); }}
          className="rounded-2xl border border-emerald-200 bg-white p-4 text-left shadow-2xs transition hover:border-emerald-300"
        >
          <p className="text-xs font-bold text-emerald-700 uppercase">Healthy Stock</p>
          <p className="mt-1 font-mono text-2xl font-black text-emerald-800">{alerts?.in_stock_count ?? 0}</p>
        </button>
        <button
          type="button"
          onClick={() => { setTab('stock'); setStatusFilter('LOW_STOCK'); }}
          className="rounded-2xl border border-amber-200 bg-white p-4 text-left shadow-2xs transition hover:border-amber-300"
        >
          <p className="text-xs font-bold text-amber-800 uppercase">Low Stock Alerts</p>
          <p className="mt-1 font-mono text-2xl font-black text-amber-900">{alerts?.low_stock_count ?? 0}</p>
        </button>
        <button
          type="button"
          onClick={() => { setTab('stock'); setStatusFilter('OUT_OF_STOCK'); }}
          className="rounded-2xl border border-rose-200 bg-white p-4 text-left shadow-2xs transition hover:border-rose-300"
        >
          <p className="text-xs font-bold text-rose-700 uppercase">Out of Stock</p>
          <p className="mt-1 font-mono text-2xl font-black text-rose-800">{alerts?.out_of_stock_count ?? 0}</p>
        </button>
      </div>

      {/* Tabs */}
      <div className="flex flex-wrap gap-2">
        <button
          type="button"
          onClick={() => setTab('stock')}
          className={`inline-flex items-center gap-1.5 rounded-xl px-4 py-2 text-xs font-bold ${
            tab === 'stock' ? 'bg-slate-900 text-white' : 'border border-slate-200 bg-white text-slate-700 hover:bg-slate-50'
          }`}
        >
          <PackagePlus className="h-3.5 w-3.5" aria-hidden="true" />
          Prepared Food Stock ({items.length})
        </button>
        <button
          type="button"
          onClick={() => setTab('history')}
          className={`inline-flex items-center gap-1.5 rounded-xl px-4 py-2 text-xs font-bold ${
            tab === 'history' ? 'bg-slate-900 text-white' : 'border border-slate-200 bg-white text-slate-700 hover:bg-slate-50'
          }`}
        >
          <History className="h-3.5 w-3.5" aria-hidden="true" />
          Stock Movement History ({movements.length})
        </button>
      </div>

      {tab === 'stock' ? (
        <>
          <search className="grid gap-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm sm:grid-cols-3">
            <div className="relative">
              <label htmlFor="staff-inv-search" className="visually-hidden">Search food items</label>
              <Search className="pointer-events-none absolute top-2.5 left-3 h-4 w-4 text-slate-400" aria-hidden="true" />
              <input
                id="staff-inv-search"
                type="search"
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                placeholder="Search item, category..."
                className="w-full rounded-xl border border-slate-300 py-2 pr-3 pl-9 text-xs"
              />
            </div>

            <select
              aria-label="Filter by category"
              value={catFilter}
              onChange={(e) => setCatFilter(e.target.value)}
              className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium"
            >
              <option value="all">All Categories ({categories.length})</option>
              {categories.map((c) => (
                <option key={c.id} value={String(c.id)}>
                  {c.name}
                </option>
              ))}
            </select>

            <select
              aria-label="Filter by stock status"
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium"
            >
              <option value="ALL">All Stock Statuses</option>
              <option value="ALERTS">Alerts Only (Low + Out)</option>
              <option value="LOW_STOCK">Low Stock Only</option>
              <option value="OUT_OF_STOCK">Out of Stock Only</option>
              <option value="IN_STOCK">In Stock Only</option>
            </select>
          </search>

          <div className="rounded-2xl border border-slate-200 bg-white shadow-sm">
            {loading ? (
              <div className="p-8 text-center text-sm text-slate-500">Loading inventory...</div>
            ) : items.length === 0 ? (
              <div className="p-10 text-center text-sm text-slate-500">No inventory records match the current filters.</div>
            ) : (
              <div tabIndex={0} role="region" aria-labelledby="staff-inv-cap" className="table-wrapper max-h-[65vh]">
                <table className="w-full border-collapse text-left text-sm">
                  <caption id="staff-inv-cap" className="visually-hidden">Prepared food inventory table</caption>
                  <thead className="bg-slate-50 text-xs font-semibold text-slate-600 uppercase">
                    <tr>
                      <th scope="col" className="px-4 py-3">Food Item</th>
                      <th scope="col" className="px-4 py-3">Category</th>
                      <th scope="col" className="px-4 py-3">Current Stock</th>
                      <th scope="col" className="px-4 py-3">Daily Prep / Threshold</th>
                      <th scope="col" className="px-4 py-3">Stock Alert</th>
                      <th scope="col" className="px-4 py-3">Availability</th>
                      <th scope="col" className="px-4 py-3 text-right">Restock</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {items.map((item) => (
                      <tr key={item.food_item_id} className="hover:bg-slate-50/70">
                        <td className="px-4 py-3">
                          <div className="flex items-center gap-3">
                            <FoodImage src={item.image_url} alt="" className="h-10 w-12 rounded-lg object-cover" />
                            <div>
                              <p className="font-bold text-slate-900">{item.name}</p>
                              <FoodTypeBadge foodType={item.food_type} />
                            </div>
                          </div>
                        </td>
                        <td className="px-4 py-3 text-xs">
                          <p className="font-semibold text-slate-800">{item.category_name}</p>
                          <p className="text-slate-500">{item.subcategory || '—'}</p>
                        </td>
                        <td className="px-4 py-3">
                          <span className="font-mono text-base font-black text-slate-900">
                            {item.current_stock}
                          </span>{' '}
                          <span className="text-xs text-slate-500">{item.unit}</span>
                          {item.reserved_stock > 0 && (
                            <p className="text-[11px] font-semibold text-indigo-700">
                              +{item.reserved_stock} awaiting payment
                            </p>
                          )}
                        </td>
                        <td className="px-4 py-3 text-xs text-slate-700">
                          <p>Prep: <strong>{item.daily_prepared_qty}</strong> {item.unit}</p>
                          <p className="text-slate-500">Alert ≤ {item.low_stock_threshold}</p>
                        </td>
                        <td className="px-4 py-3">
                          <StockStatusBadge stockStatus={item.stock_status} currentStock={item.current_stock} />
                        </td>
                        <td className="px-4 py-3">
                          <button
                            type="button"
                            onClick={() => handleToggleAvail(item)}
                            className={`rounded-full px-3 py-1 text-xs font-semibold ${
                              item.is_available
                                ? 'bg-emerald-100 text-emerald-800 hover:bg-emerald-200'
                                : 'bg-rose-100 text-rose-800 hover:bg-rose-200'
                            }`}
                          >
                            {item.is_available ? 'Available' : 'Unavailable'}
                          </button>
                        </td>
                        <td className="px-4 py-3 text-right">
                          <button
                            type="button"
                            onClick={() => openRestock(item)}
                            className="inline-flex items-center gap-1.5 rounded-xl bg-teal-600 px-3 py-1.5 text-xs font-bold text-white hover:bg-teal-700"
                          >
                            <PackagePlus className="h-3.5 w-3.5" aria-hidden="true" />
                            + Restock
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </>
      ) : (
        <div className="space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
            <p className="text-xs font-semibold text-slate-600">
              Showing recent stock additions, order reservations, payment confirmations, and restorations.
            </p>
            <select
              aria-label="Filter movements by food item"
              value={movementItemFilter}
              onChange={(e) => setMovementItemFilter(e.target.value)}
              className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium"
            >
              <option value="all">All Food Items</option>
              {items.map((it) => (
                <option key={it.food_item_id} value={String(it.food_item_id)}>
                  {it.name}
                </option>
              ))}
            </select>
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white shadow-sm">
            {movements.length === 0 ? (
              <div className="p-10 text-center text-sm text-slate-500">No stock movement history recorded yet.</div>
            ) : (
              <div tabIndex={0} role="region" aria-labelledby="staff-mov-cap" className="table-wrapper max-h-[65vh]">
                <table className="w-full border-collapse text-left text-xs">
                  <caption id="staff-mov-cap" className="visually-hidden">Stock movement history</caption>
                  <thead className="bg-slate-50 font-semibold text-slate-600 uppercase">
                    <tr>
                      <th scope="col" className="px-4 py-3">Timestamp</th>
                      <th scope="col" className="px-4 py-3">Food Item</th>
                      <th scope="col" className="px-4 py-3">Type</th>
                      <th scope="col" className="px-4 py-3 text-right">Prev</th>
                      <th scope="col" className="px-4 py-3 text-right">Change</th>
                      <th scope="col" className="px-4 py-3 text-right">New</th>
                      <th scope="col" className="px-4 py-3">Reason</th>
                      <th scope="col" className="px-4 py-3">User</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {movements.map((m) => (
                      <tr key={m.id} className="hover:bg-slate-50/70">
                        <td className="px-4 py-2.5 whitespace-nowrap text-slate-500">
                          {new Date(m.created_at).toLocaleString()}
                        </td>
                        <td className="px-4 py-2.5 font-bold text-slate-900">{m.food_item_name}</td>
                        <td className="px-4 py-2.5">
                          <span className="rounded-full bg-slate-100 px-2 py-0.5 font-mono text-[10px] font-bold text-slate-700">
                            {m.movement_type}
                          </span>
                        </td>
                        <td className="px-4 py-2.5 text-right font-mono">{m.previous_qty}</td>
                        <td
                          className={`px-4 py-2.5 text-right font-mono font-bold ${
                            m.change_qty > 0 ? 'text-emerald-700' : m.change_qty < 0 ? 'text-rose-700' : 'text-slate-500'
                          }`}
                        >
                          {m.change_qty > 0 ? `+${m.change_qty}` : m.change_qty}
                        </td>
                        <td className="px-4 py-2.5 text-right font-mono font-bold text-slate-900">{m.new_qty}</td>
                        <td className="px-4 py-2.5 text-slate-700">
                          {m.reason}
                          {m.notes ? <span className="block text-[11px] text-slate-500">{m.notes}</span> : null}
                        </td>
                        <td className="px-4 py-2.5 text-slate-600">{m.performed_by_name}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Additive Batch Restock Dialog */}
      <NativeDialog
        open={Boolean(restockTarget)}
        onClose={() => { if (!submitting) setRestockTarget(null); }}
        title={restockTarget ? `Restock — ${restockTarget.name}` : 'Restock Food Item'}
      >
        {restockTarget && (
          <form onSubmit={handleConfirmRestock} className="space-y-4">
            <div className="grid grid-cols-2 gap-3 rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs">
              <div>
                <p className="text-slate-500">Current Available Stock</p>
                <p className="font-mono text-lg font-black text-slate-900">
                  {restockTarget.current_stock} {restockTarget.unit}
                </p>
              </div>
              <div>
                <p className="text-slate-500">Low-Stock Threshold</p>
                <p className="font-mono text-lg font-bold text-slate-700">
                  {restockTarget.low_stock_threshold} {restockTarget.unit}
                </p>
              </div>
            </div>

            <div>
              <label htmlFor="staff-restock-qty" className="mb-1 block text-xs font-semibold text-slate-700">
                Additional Prepared Quantity (+{restockTarget.unit})
              </label>
              <input
                id="staff-restock-qty"
                type="number"
                min="1"
                max="5000"
                required
                value={restockQty}
                onChange={(e) => setRestockQty(e.target.value)}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm font-bold"
              />
              <p className="mt-1 text-[11px] text-teal-700">
                New stock after adding: <strong>{Number(restockTarget.current_stock) + Math.max(0, Number(restockQty) || 0)} {restockTarget.unit}</strong>
              </p>
            </div>

            <div>
              <label htmlFor="staff-restock-reason" className="mb-1 block text-xs font-semibold text-slate-700">
                Restock Reason
              </label>
              <select
                id="staff-restock-reason"
                value={restockReason}
                onChange={(e) => setRestockReason(e.target.value)}
                className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm"
              >
                {RESTOCK_REASONS.map((r) => (
                  <option key={r} value={r}>{r}</option>
                ))}
              </select>
            </div>

            <div>
              <label htmlFor="staff-restock-notes" className="mb-1 block text-xs font-semibold text-slate-700">
                Batch Notes (Optional)
              </label>
              <input
                id="staff-restock-notes"
                type="text"
                value={restockNotes}
                onChange={(e) => setRestockNotes(e.target.value)}
                placeholder="e.g., Fresh tray prepared for 10:20 AM break"
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>

            <label className="inline-flex items-center gap-2 text-xs font-medium text-slate-700">
              <input
                type="checkbox"
                checked={updateDailyPrep}
                onChange={(e) => setUpdateDailyPrep(e.target.checked)}
                className="h-4 w-4 accent-teal-600"
              />
              Also add this batch to Today&apos;s Daily Prepared Quantity
            </label>

            <div className="flex justify-end gap-2 border-t border-slate-100 pt-3">
              <button
                type="button"
                disabled={submitting}
                onClick={() => setRestockTarget(null)}
                className="rounded-xl border border-slate-200 px-4 py-2 text-xs font-semibold text-slate-700"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={submitting}
                className="rounded-xl bg-teal-600 px-5 py-2 text-xs font-bold text-white hover:bg-teal-700 disabled:opacity-60"
              >
                {submitting ? 'Adding Batch...' : 'Confirm Restock'}
              </button>
            </div>
          </form>
        )}
      </NativeDialog>
    </div>
  );
}
