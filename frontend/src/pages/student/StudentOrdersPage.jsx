import { useState } from 'react';
import { CheckCircle2, Clock, Eye, QrCode, RefreshCw } from 'lucide-react';
import { Link } from 'react-router-dom';
import { api } from '../../services/api';
import { useToast } from '../../context/ToastContext';
import { COLLECTABLE_STATUSES, COLLECTED_STATUSES, StatusBadge } from '../../components/StatusStepper';
import NativeDialog from '../../components/NativeDialog';
import FoodImage from '../../components/FoodImage';
import PickupTokenCard from '../../components/PickupTokenCard';

export default function StudentOrdersPage({ orders, loading, onRefresh, onOrderUpdated }) {
  const { showToast } = useToast();
  const [qrOrder, setQrOrder] = useState(null);
  const [detailOrder, setDetailOrder] = useState(null);
  const [confirmTargetOrder, setConfirmTargetOrder] = useState(null);
  const [confirmingOrderId, setConfirmingOrderId] = useState(null);

  const active = orders.filter((o) => COLLECTABLE_STATUSES.includes(o.status));
  const past = orders.filter((o) => !COLLECTABLE_STATUSES.includes(o.status));

  const isEligibleForCollection = (order) => {
    const hasSuccessfulPayment =
      !order.payments?.length || order.payments.some((p) => p.status === 'Successful');
    return (
      hasSuccessfulPayment &&
      COLLECTABLE_STATUSES.includes(order.status) &&
      !COLLECTED_STATUSES.includes(order.status) &&
      order.status !== 'Cancelled' &&
      order.status !== 'Awaiting Payment' &&
      !order.collected_at
    );
  };

  const handleConfirmCollected = async () => {
    if (!confirmTargetOrder || confirmingOrderId === confirmTargetOrder.id) return;
    const targetId = confirmTargetOrder.id;
    setConfirmingOrderId(targetId);
    try {
      const updated = await api.post(`/api/orders/${targetId}/confirm-collection`, {});
      onOrderUpdated?.(updated);
      setConfirmTargetOrder(null);
      showToast(`Order ${updated.order_number} marked as Completed.`, {
        type: 'success',
        title: 'FOOD COLLECTED SUCCESSFULLY',
      });
    } catch (err) {
      showToast(err.message || 'Could not confirm order collection.', {
        type: 'error',
        title: 'Update Failed',
      });
    } finally {
      setConfirmingOrderId(null);
    }
  };

  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">QR Pickup Tokens &amp; Order History</h1>
          <p className="text-sm text-slate-500">
            Show your pickup QR code at the assigned Rack when collecting your food. Past orders stay permanently in Order History.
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

      {/* Active Uncollected QR Passes */}
      <section className="space-y-4">
        <h2 className="text-lg font-bold text-slate-800">Active Pickup Passes ({active.length})</h2>
        {loading ? (
          <div className="h-40 animate-pulse rounded-2xl bg-slate-200" />
        ) : active.length === 0 ? (
          <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-dashed border-slate-300 bg-white p-6">
            <div>
              <h3 className="text-base font-extrabold text-slate-900">No Active Pickup Tokens</h3>
              <p className="text-sm text-slate-500">
                All your paid orders have been collected. Browse the food menu to place a new order.
              </p>
            </div>
            <Link
              to="/student/menu"
              className="rounded-xl bg-teal-600 px-4 py-2 text-xs font-bold text-white hover:bg-teal-700"
            >
              Browse Food Menu
            </Link>
          </div>
        ) : (
          active.map((order) => {
            const rackLabel =
              order.pickup_rack || (order.pickup_lane ? `Rack ${order.pickup_lane}` : 'Counter');
            return (
              <article key={order.id} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
                <div className="mb-4 flex flex-wrap items-start justify-between gap-4">
                  <div>
                    <div className="flex flex-wrap items-center gap-2.5">
                      <h3 className="font-mono text-lg font-extrabold text-slate-900">{order.order_number}</h3>
                      <StatusBadge status={order.status} />
                    </div>
                    <p className="mt-1 text-xs text-slate-500">
                      Paid on {new Date(order.confirmed_at || order.created_at).toLocaleString()} • Total ₹{Number(order.total_amount).toFixed(2)}
                    </p>
                  </div>

                  {order.qr_token && (
                    <button
                      type="button"
                      onClick={() => setQrOrder(order)}
                      className="inline-flex items-center gap-2 rounded-xl bg-teal-600 px-4 py-2 text-xs font-bold text-white shadow-sm hover:bg-teal-700"
                    >
                      <QrCode className="h-4 w-4" aria-hidden="true" />
                      Enlarge QR ({order.pickup_token || order.qr_token.token_code})
                    </button>
                  )}
                </div>

                <PickupTokenCard order={order} />

                <div className="mt-4 grid gap-4 border-t border-slate-100 pt-4 sm:grid-cols-3 sm:items-center">
                  <div className="sm:col-span-2">
                    <p className="mb-1.5 text-xs font-semibold text-slate-500 uppercase">Ordered Items</p>
                    <ul className="space-y-2 text-sm">
                      {order.items.map((it) => (
                        <li key={it.id} className="flex items-center justify-between gap-2">
                          <span className="flex items-center gap-2.5">
                            <FoodImage
                              src={it.image_url}
                              alt={it.item_name_snapshot}
                              className="h-10 w-12 shrink-0 rounded-lg border border-slate-100 object-cover"
                            />
                            <span>{it.quantity}× {it.item_name_snapshot}</span>
                          </span>
                          <span className="font-semibold">₹{Number(it.line_total).toFixed(2)}</span>
                        </li>
                      ))}
                    </ul>
                  </div>

                  {order.qr_token && (
                    <button
                      type="button"
                      onClick={() => setQrOrder(order)}
                      className="flex items-center gap-3 rounded-xl border border-slate-200 bg-slate-50 p-3 text-left transition hover:border-teal-400 hover:bg-teal-50/40"
                    >
                      <img
                        src={order.qr_token.qr_image_base64}
                        alt={`QR code for ${order.order_number}`}
                        className="h-20 w-20 shrink-0 rounded-lg border border-slate-200 bg-white p-0.5"
                      />
                      <div className="text-xs">
                        <p className="font-bold text-slate-900">
                          Token: {order.pickup_token || order.qr_token.token_code}
                        </p>
                        <p className="font-semibold text-teal-800">{rackLabel}</p>
                        <p className="mt-0.5 text-[11px] text-slate-600">
                          Show QR to staff to collect.
                        </p>
                      </div>
                    </button>
                  )}
                </div>

                {isEligibleForCollection(order) && (
                  <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-3">
                    <p className="text-xs text-slate-500">
                      Received your order from the counter?
                    </p>
                    <button
                      type="button"
                      disabled={confirmingOrderId === order.id}
                      onClick={() => setConfirmTargetOrder(order)}
                      className="inline-flex items-center gap-2 rounded-xl bg-teal-600 px-5 py-2.5 text-xs font-extrabold tracking-wide text-white uppercase shadow-sm transition hover:bg-emerald-600 disabled:cursor-not-allowed disabled:opacity-60"
                    >
                      <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
                      MARK AS COLLECTED
                    </button>
                  </div>
                )}
              </article>
            );
          })
        )}
      </section>

      {/* Permanent Order History */}
      <section className="space-y-3">
        <h2 className="text-lg font-bold text-slate-800">Order History ({past.length})</h2>
        {past.length === 0 ? (
          <p className="text-sm text-slate-500">No completed or cancelled orders yet.</p>
        ) : (
          <div className="grid gap-3 md:grid-cols-2">
            {past.map((order) => {
              const isCollected = COLLECTED_STATUSES.includes(order.status);
              const rackLabel =
                order.pickup_rack || (order.pickup_lane ? `Rack ${order.pickup_lane}` : null);
              return (
                <article key={order.id} className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
                  <div className="flex items-center justify-between gap-2">
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <p className="font-mono font-bold text-slate-900">{order.order_number}</p>
                        {order.pickup_token && (
                          <span className="rounded-md bg-slate-900 px-2 py-0.5 font-mono text-[11px] font-bold text-white">
                            {order.pickup_token}{rackLabel ? ` • ${rackLabel}` : ''}
                          </span>
                        )}
                      </div>
                      <p className="mt-0.5 inline-flex items-center gap-1 text-xs text-slate-500">
                        <Clock className="h-3 w-3" aria-hidden="true" />
                        {new Date(order.created_at).toLocaleString()}
                      </p>
                    </div>
                    <StatusBadge status={order.status} />
                  </div>

                  {isCollected && (
                    <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-900">
                      <span className="inline-flex items-center gap-1.5 font-bold">
                        <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" aria-hidden="true" />
                        Collected at counter
                      </span>
                      {order.collected_at && (
                        <span className="text-[11px] font-semibold text-emerald-800">
                          {new Date(order.collected_at).toLocaleString()}
                        </span>
                      )}
                    </div>
                  )}

                  <ul className="mt-3 space-y-1.5 border-t border-slate-100 pt-2.5 text-xs text-slate-700">
                    {order.items.map((it) => (
                      <li key={it.id} className="flex items-center justify-between gap-2">
                        <span className="flex items-center gap-2">
                          <FoodImage
                            src={it.image_url}
                            alt={it.item_name_snapshot}
                            className="h-8 w-10 shrink-0 rounded-md border border-slate-100 object-cover"
                          />
                          <span>{it.quantity}× {it.item_name_snapshot}</span>
                        </span>
                        <span className="font-semibold">₹{Number(it.line_total).toFixed(2)}</span>
                      </li>
                    ))}
                  </ul>

                  <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-2.5 text-xs font-bold">
                    <span className="text-slate-900">
                      Total ₹{Number(order.total_amount).toFixed(2)}
                    </span>
                    <div className="flex flex-wrap items-center gap-2">
                      {isCollected && (
                        <button
                          type="button"
                          disabled
                          aria-disabled="true"
                          className="inline-flex cursor-not-allowed items-center gap-1.5 rounded-xl bg-emerald-600 px-3.5 py-2 text-xs font-extrabold tracking-wide text-white shadow-sm"
                        >
                          <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />
                          <span>✓ FOOD COLLECTED SUCCESSFULLY</span>
                        </button>
                      )}
                      {order.qr_token && (
                        <button
                          type="button"
                          onClick={() => setQrOrder(order)}
                          className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                        >
                          <QrCode className="h-3.5 w-3.5" aria-hidden="true" />
                          QR
                        </button>
                      )}
                      <button
                        type="button"
                        onClick={() => setDetailOrder(order)}
                        className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-100"
                      >
                        <Eye className="h-3.5 w-3.5" aria-hidden="true" />
                        View Receipt
                      </button>
                    </div>
                  </div>
                </article>
              );
            })}
          </div>
        )}
      </section>

      {/* Student Collection Confirmation Modal */}
      <NativeDialog
        open={Boolean(confirmTargetOrder)}
        onClose={() => {
          if (!confirmingOrderId) setConfirmTargetOrder(null);
        }}
        title="Confirm Food Collection"
      >
        {confirmTargetOrder && (
          <div className="space-y-4">
            <p className="text-base font-semibold text-slate-900">
              Have you received your food from the canteen?
            </p>
            <p className="text-xs text-slate-500">
              Order <span className="font-mono font-bold text-slate-800">{confirmTargetOrder.order_number}</span>
              {confirmTargetOrder.pickup_token ? ` • Token ${confirmTargetOrder.pickup_token}` : ''} will be marked as Completed and its QR token will expire.
            </p>
            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                disabled={confirmingOrderId === confirmTargetOrder.id}
                onClick={() => setConfirmTargetOrder(null)}
                className="rounded-xl border border-slate-200 bg-white px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={confirmingOrderId === confirmTargetOrder.id}
                onClick={handleConfirmCollected}
                className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 px-4 py-2 text-xs font-bold text-white shadow-sm hover:bg-emerald-700 disabled:cursor-not-allowed disabled:opacity-60"
              >
                <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
                {confirmingOrderId === confirmTargetOrder.id ? 'Updating...' : 'Yes, Food Collected'}
              </button>
            </div>
          </div>
        )}
      </NativeDialog>

      {/* Enlarged Pickup QR Modal */}
      <NativeDialog
        open={Boolean(qrOrder)}
        onClose={() => setQrOrder(null)}
        title={qrOrder ? `Pickup Pass — ${qrOrder.order_number}` : 'Pickup QR'}
      >
        {qrOrder?.qr_token && (
          <div className="flex flex-col items-center text-center">
            <div className="mb-3 flex flex-wrap items-center justify-center gap-2">
              {qrOrder.pickup_token && (
                <span className="rounded-xl bg-slate-900 px-3.5 py-1 font-mono text-xl font-black text-white">
                  TOKEN {qrOrder.pickup_token}
                </span>
              )}
              {(qrOrder.pickup_rack || qrOrder.pickup_lane) && (
                <span className="rounded-xl bg-teal-100 px-3.5 py-1 text-sm font-black text-teal-900 uppercase">
                  {qrOrder.pickup_rack || `Rack ${qrOrder.pickup_lane}`}
                </span>
              )}
            </div>
            <img
              src={qrOrder.qr_token.qr_image_base64}
              alt={`QR code for ${qrOrder.order_number}`}
              className="h-56 w-56 rounded-2xl border border-slate-200 p-2"
            />
            <p className="mt-3 font-mono text-lg font-extrabold tracking-widest text-slate-900">
              {qrOrder.qr_token.token_code}
            </p>
            <p className="mt-2 text-xs text-slate-600">
              Show this QR code to canteen staff when collecting your food.
            </p>
          </div>
        )}
      </NativeDialog>

      {/* Permanent Order Receipt & Details Modal */}
      <NativeDialog
        open={Boolean(detailOrder)}
        onClose={() => setDetailOrder(null)}
        title={detailOrder ? `Order Receipt — ${detailOrder.order_number}` : 'Order Details'}
        wide
      >
        {detailOrder && (
          <div className="space-y-5">
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-slate-50 p-4">
              <div>
                <p className="font-mono text-base font-extrabold text-slate-900">
                  {detailOrder.order_number}
                </p>
                <p className="text-xs text-slate-500">
                  Placed: {new Date(detailOrder.created_at).toLocaleString()}
                </p>
                {detailOrder.collected_at && (
                  <p className="text-xs font-semibold text-emerald-700">
                    Collected: {new Date(detailOrder.collected_at).toLocaleString()}
                    {detailOrder.collected_by_name ? ` (Handed over by ${detailOrder.collected_by_name})` : ''}
                  </p>
                )}
              </div>
              <StatusBadge status={detailOrder.status} />
            </div>

            {detailOrder.pickup_token && <PickupTokenCard order={detailOrder} />}

            <div className="space-y-2">
              <h3 className="text-xs font-bold tracking-wider text-slate-500 uppercase">
                Ordered Items &amp; Quantities
              </h3>
              <ul className="divide-y divide-slate-100 rounded-xl border border-slate-200 text-sm">
                {detailOrder.items.map((it) => (
                  <li key={it.id} className="flex items-center justify-between gap-3 p-3">
                    <span className="flex items-center gap-2.5">
                      <FoodImage
                        src={it.image_url}
                        alt={it.item_name_snapshot}
                        className="h-10 w-12 shrink-0 rounded-lg border border-slate-100 object-cover"
                      />
                      <span className="font-medium text-slate-800">
                        {it.quantity}× {it.item_name_snapshot}
                      </span>
                    </span>
                    <span className="font-semibold text-slate-900">
                      ₹{Number(it.line_total).toFixed(2)}
                    </span>
                  </li>
                ))}
              </ul>
              <div className="flex justify-between px-1 text-xs text-slate-600">
                <span>Subtotal ₹{Number(detailOrder.subtotal).toFixed(2)} + Tax ₹{Number(detailOrder.tax_amount).toFixed(2)}</span>
                <span className="text-sm font-extrabold text-slate-900">
                  Total ₹{Number(detailOrder.total_amount).toFixed(2)}
                </span>
              </div>
            </div>

            {detailOrder.qr_token && (
              <div className="flex items-center gap-4 rounded-xl border border-slate-200 bg-slate-50 p-3">
                <img
                  src={detailOrder.qr_token.qr_image_base64}
                  alt={`QR code for ${detailOrder.order_number}`}
                  className="h-20 w-20 rounded-lg border border-slate-200 bg-white p-1"
                />
                <div className="text-xs">
                  <p className="font-mono font-bold text-slate-900">
                    QR Token: {detailOrder.qr_token.token_code}
                  </p>
                  <p className="text-slate-600">
                    {COLLECTED_STATUSES.includes(detailOrder.status)
                      ? 'Redeemed at canteen pickup counter.'
                      : 'Active — Show this QR code to canteen staff upon pickup.'}
                  </p>
                </div>
              </div>
            )}

            {detailOrder.payments?.length > 0 && (
              <div className="space-y-2">
                <h3 className="text-xs font-bold tracking-wider text-slate-500 uppercase">
                  Payment Details
                </h3>
                <div className="space-y-2">
                  {detailOrder.payments.map((pay) => (
                    <div
                      key={pay.id}
                      className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs"
                    >
                      <div>
                        <p className="font-bold text-slate-800">
                          {pay.provider} • {pay.status}
                        </p>
                        <p className="font-mono text-slate-500">
                          Ref: {pay.razorpay_payment_id || pay.razorpay_order_id}
                        </p>
                      </div>
                      <div className="text-right">
                        <p className="font-bold text-slate-900">
                          ₹{Number(pay.amount).toFixed(2)} {pay.currency}
                        </p>
                        <p className="text-slate-500">
                          {new Date(pay.updated_at || pay.created_at).toLocaleString()}
                        </p>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </NativeDialog>
    </div>
  );
}
