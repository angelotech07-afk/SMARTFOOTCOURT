import { useCallback, useEffect, useState } from 'react';
import { api } from '../../services/api';
import { useToast } from '../../context/ToastContext';
import { COLLECTABLE_STATUSES, COLLECTED_STATUSES, StatusBadge } from '../../components/StatusStepper';
import { useOrderWebSocket } from '../../hooks/useOrderWebSocket';
import NativeDialog from '../../components/NativeDialog';

export default function AdminTransactionsPage() {
  const { showToast } = useToast();
  const [tab, setTab] = useState('orders');
  const [includeSample, setIncludeSample] = useState(false);
  const [orders, setOrders] = useState([]);
  const [transactions, setTransactions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [cancelTarget, setCancelTarget] = useState(null);
  const [cancelReason, setCancelReason] = useState('Item unavailable / student requested cancellation');
  const [cancelling, setCancelling] = useState(false);

  const fetchAdminData = useCallback(async () => {
    try {
      const [ords, txns] = await Promise.all([
        api.get(`/api/admin/orders?include_sample=${includeSample}&limit=150`),
        api.get('/api/admin/transactions?limit=150'),
      ]);
      setOrders(ords);
      setTransactions(txns);
    } catch (err) {
      showToast(err.message, { type: 'error' });
    } finally {
      setLoading(false);
    }
  }, [includeSample, showToast]);

  useEffect(() => {
    setLoading(true);
    fetchAdminData();
  }, [fetchAdminData]);

  const handleWsEvent = useCallback(
    (msg) => {
      if (!msg?.order) return;
      setOrders((prev) => {
        const exists = prev.some((o) => o.id === msg.order.id);
        return exists
          ? prev.map((o) => (o.id === msg.order.id ? msg.order : o))
          : [msg.order, ...prev];
      });
    },
    []
  );

  useOrderWebSocket('staff', handleWsEvent, true);

  const handleConfirmCancelOrder = async (e) => {
    e.preventDefault();
    if (!cancelTarget || cancelling) return;
    setCancelling(true);
    try {
      await api.post(`/api/admin/orders/${cancelTarget.id}/cancel`, {
        reason: cancelReason.trim() || 'Cancelled by administrator',
      });
      showToast(`Order ${cancelTarget.order_number} cancelled and stock restored.`, {
        type: 'success',
        title: 'Order Cancelled',
      });
      setCancelTarget(null);
      await fetchAdminData();
    } catch (err) {
      showToast(err.message, { type: 'error', title: 'Cancellation Failed' });
    } finally {
      setCancelling(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Orders &amp; Payment Transactions</h1>
          <p className="text-sm text-slate-500">Audit all verified payments, gateway references, and order statuses.</p>
        </div>

        <label className="inline-flex cursor-pointer items-center gap-2 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700">
          <input
            type="checkbox"
            checked={includeSample}
            onChange={(e) => setIncludeSample(e.target.checked)}
            className="h-4 w-4 accent-teal-600"
          />
          Include Sample Historical Orders
        </label>
      </div>

      <div className="flex gap-2">
        <button
          type="button"
          onClick={() => setTab('orders')}
          className={`rounded-xl px-4 py-2 text-xs font-semibold ${tab === 'orders' ? 'bg-slate-900 text-white' : 'border border-slate-200 bg-white text-slate-700'}`}
        >
          Order History ({orders.length})
        </button>
        <button
          type="button"
          onClick={() => setTab('payments')}
          className={`rounded-xl px-4 py-2 text-xs font-semibold ${tab === 'payments' ? 'bg-slate-900 text-white' : 'border border-slate-200 bg-white text-slate-700'}`}
        >
          Payment Transactions ({transactions.length})
        </button>
      </div>

      <div className="rounded-2xl border border-slate-200 bg-white shadow-sm">
        {loading ? (
          <div className="p-8 text-center text-sm text-slate-500">Loading records...</div>
        ) : tab === 'orders' ? (
          <div tabIndex={0} role="region" aria-labelledby="adm-orders-cap" className="table-wrapper max-h-[65vh]">
            <table className="w-full border-collapse text-left text-sm">
              <caption id="adm-orders-cap" className="visually-hidden">Admin order history</caption>
              <thead className="bg-slate-50 text-xs font-semibold text-slate-600 uppercase">
                <tr>
                  <th scope="col" className="px-4 py-3">Order #</th>
                  <th scope="col" className="px-4 py-3">Student</th>
                  <th scope="col" className="px-4 py-3">Items</th>
                  <th scope="col" className="px-4 py-3">Status</th>
                  <th scope="col" className="px-4 py-3">Token</th>
                  <th scope="col" className="px-4 py-3 text-right">Total</th>
                  <th scope="col" className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {orders.map((o) => {
                  const canAdminCancel = !o.is_sample_data && COLLECTABLE_STATUSES.includes(o.status) && !o.collected_at;
                  return (
                    <tr key={o.id} className="hover:bg-slate-50/70">
                      <td className="px-4 py-3 font-mono text-xs font-bold text-slate-900">
                        {o.order_number}
                        {o.is_sample_data && (
                          <span className="ml-1.5 rounded bg-slate-200 px-1.5 py-0.5 text-[10px] font-semibold text-slate-700">
                            SAMPLE
                          </span>
                        )}
                      </td>
                      <td className="px-4 py-3 text-xs text-slate-700">{o.student_name}</td>
                      <td className="px-4 py-3 text-xs text-slate-600">
                        {o.items.map((i) => `${i.quantity}× ${i.item_name_snapshot}`).join(', ')}
                      </td>
                      <td className="px-4 py-3">
                        <StatusBadge status={o.status} />
                        {COLLECTED_STATUSES.includes(o.status) && o.collected_at && (
                          <p className="mt-1 text-[11px] text-slate-500">
                            {o.collected_by_name || o.collection_confirmation_source || 'STAFF'} •{' '}
                            {new Date(o.collected_at).toLocaleTimeString([], {
                              hour: '2-digit',
                              minute: '2-digit',
                            })}
                          </p>
                        )}
                      </td>
                      <td className="px-4 py-3 font-mono text-xs text-slate-600">
                        {o.pickup_token ? `${o.pickup_token}${o.pickup_lane ? ` (Rack ${o.pickup_lane})` : ''}` : o.qr_token?.token_code || '—'}
                      </td>
                      <td className="px-4 py-3 text-right font-bold text-slate-900">₹{Number(o.total_amount).toFixed(2)}</td>
                      <td className="px-4 py-3 text-right">
                        {canAdminCancel ? (
                          <button
                            type="button"
                            onClick={() => {
                              setCancelTarget(o);
                              setCancelReason('Admin approved cancellation');
                            }}
                            className="rounded-lg border border-rose-200 bg-rose-50 px-2.5 py-1 text-xs font-semibold text-rose-700 hover:bg-rose-100"
                          >
                            Cancel &amp; Restore Stock
                          </button>
                        ) : (
                          <span className="text-xs text-slate-400">—</span>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        ) : (
          <div tabIndex={0} role="region" aria-labelledby="adm-pay-cap" className="table-wrapper max-h-[65vh]">
            <table className="w-full border-collapse text-left text-sm">
              <caption id="adm-pay-cap" className="visually-hidden">All payment transactions</caption>
              <thead className="bg-slate-50 text-xs font-semibold text-slate-600 uppercase">
                <tr>
                  <th scope="col" className="px-4 py-3">Time</th>
                  <th scope="col" className="px-4 py-3">Order ID</th>
                  <th scope="col" className="px-4 py-3">Provider</th>
                  <th scope="col" className="px-4 py-3">Gateway Order / Payment ID</th>
                  <th scope="col" className="px-4 py-3">Status</th>
                  <th scope="col" className="px-4 py-3 text-right">Amount</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {transactions.map((p) => (
                  <tr key={p.id} className="hover:bg-slate-50/70">
                    <td className="px-4 py-3 text-xs text-slate-600">{new Date(p.created_at).toLocaleString()}</td>
                    <td className="px-4 py-3 font-semibold">#{p.order_id}</td>
                    <td className="px-4 py-3 text-xs">{p.provider}</td>
                    <td className="px-4 py-3 font-mono text-xs text-slate-600">
                      {p.razorpay_payment_id || p.razorpay_order_id}
                    </td>
                    <td className="px-4 py-3">
                      <span className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                        p.status === 'Successful' ? 'bg-emerald-100 text-emerald-800' :
                        p.status === 'Failed' ? 'bg-rose-100 text-rose-800' : 'bg-amber-100 text-amber-800'
                      }`}>
                        {p.status}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-right font-bold">₹{Number(p.amount).toFixed(2)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <NativeDialog
        open={Boolean(cancelTarget)}
        onClose={() => { if (!cancelling) setCancelTarget(null); }}
        title={cancelTarget ? `Cancel Paid Order — ${cancelTarget.order_number}` : 'Cancel Paid Order'}
      >
        {cancelTarget && (
          <form onSubmit={handleConfirmCancelOrder} className="space-y-4">
            <p className="text-xs leading-relaxed text-slate-600">
              Cancelling this uncollected paid order will expire its QR pickup token, restore ordered stock back to inventory once, and process reversal only according to its payment provider rules (simulated orders are marked reversed with no real money transferred).
            </p>
            <div>
              <label htmlFor="adm-cancel-reason" className="mb-1 block text-xs font-semibold text-slate-700">
                Cancellation Reason
              </label>
              <input
                id="adm-cancel-reason"
                type="text"
                required
                minLength={3}
                value={cancelReason}
                onChange={(e) => setCancelReason(e.target.value)}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div className="flex justify-end gap-2">
              <button
                type="button"
                disabled={cancelling}
                onClick={() => setCancelTarget(null)}
                className="rounded-xl border border-slate-200 px-4 py-2 text-xs font-semibold text-slate-700"
              >
                Keep Order
              </button>
              <button
                type="submit"
                disabled={cancelling}
                className="rounded-xl bg-rose-600 px-4 py-2 text-xs font-bold text-white hover:bg-rose-700 disabled:opacity-60"
              >
                {cancelling ? 'Cancelling...' : 'Confirm Cancel & Restore Stock'}
              </button>
            </div>
          </form>
        )}
      </NativeDialog>
    </div>
  );
}
