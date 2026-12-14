import { useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { AlertTriangle, CheckCircle2, CreditCard, Minus, Plus, ShieldCheck, ShoppingBag, Trash2, XCircle } from 'lucide-react';
import { api } from '../../services/api';
import { useCart } from '../../context/CartContext';
import { useToast } from '../../context/ToastContext';
import NativeDialog from '../../components/NativeDialog';
import FoodImage from '../../components/FoodImage';
import PickupTokenCard from '../../components/PickupTokenCard';
import { StatusBadge } from '../../components/StatusStepper';

export default function StudentCartCheckoutPage({ onOrderUpdated }) {
  const { items, subtotal, tax, total, updateQuantity, clearCart } = useCart();
  const { showToast } = useToast();
  const navigate = useNavigate();

  const [notes, setNotes] = useState('');
  const [creating, setCreating] = useState(false);
  const [paymentSession, setPaymentSession] = useState(null);
  const [processingPay, setProcessingPay] = useState(false);
  const [confirmedOrder, setConfirmedOrder] = useState(null);
  const checkoutKeyRef = useRef(null);

  const handleProceedToPayment = async (e) => {
    e.preventDefault();
    if (items.length === 0 || creating) return;
    setCreating(true);
    try {
      if (!checkoutKeyRef.current) {
        checkoutKeyRef.current = `ord_${Date.now()}_${Math.random().toString(36).slice(2, 10)}`;
      }
      const order = await api.post('/api/orders', {
        items: items.map((i) => ({ food_item_id: i.id, quantity: i.quantity })),
        notes: notes.trim() || null,
        idempotency_key: checkoutKeyRef.current,
      });

      const idempotencyKey = `idem_${order.id}_${Date.now()}`;
      const init = await api.post('/api/payments/initiate', {
        order_id: order.id,
        idempotency_key: idempotencyKey,
      });

      setPaymentSession({ order, init });
    } catch (err) {
      checkoutKeyRef.current = null;
      showToast(err.message, { type: 'error', title: 'Checkout Failed' });
    } finally {
      setCreating(false);
    }
  };

  const handleSimulatedPay = async (outcome) => {
    if (!paymentSession) return;
    const { order, init } = paymentSession;
    setProcessingPay(true);

    try {
      if (outcome === 'cancelled') {
        await api.post('/api/payments/fail', {
          order_id: order.id,
          razorpay_order_id: init.razorpay_order_id,
          reason: 'Student cancelled payment before completion.',
        });
        showToast('Payment cancelled. Order was not confirmed.', { type: 'error', title: 'Payment Cancelled' });
        checkoutKeyRef.current = null;
        setPaymentSession(null);
        await onOrderUpdated?.();
        return;
      }

      if (outcome === 'failed') {
        try {
          await api.post('/api/payments/verify', {
            order_id: order.id,
            razorpay_order_id: init.razorpay_order_id,
            razorpay_payment_id: `sim_fail_${Date.now()}`,
            razorpay_signature: 'invalid',
            simulate_outcome: 'failed',
          });
        } catch (err) {
          showToast(err.message || 'Simulated gateway declined payment. Order not confirmed.', {
            type: 'error',
            title: 'Payment Failed',
          });
        }
        checkoutKeyRef.current = null;
        setPaymentSession(null);
        await onOrderUpdated?.();
        return;
      }

      // Success verification path
      const [simPaymentId, simSignature] = (init.simulation_signature_preview || '').split('|');
      const confirmed = await api.post('/api/payments/verify', {
        order_id: order.id,
        razorpay_order_id: init.razorpay_order_id,
        razorpay_payment_id: simPaymentId,
        razorpay_signature: simSignature,
        simulate_outcome: 'success',
      });

      checkoutKeyRef.current = null;
      clearCart();
      setPaymentSession(null);
      setConfirmedOrder(confirmed);
      await onOrderUpdated?.();
      showToast(
        `Payment successful! Pickup Token ${confirmed.pickup_token} — Collect at Rack ${confirmed.pickup_lane}.`,
        {
          type: 'success',
          title: 'Payment Successful',
        }
      );
    } catch (err) {
      if (err.status === 409 || err.status === 400 || /expired|timeout|cancelled/i.test(err.message || '')) {
        checkoutKeyRef.current = null;
        setPaymentSession(null);
        await onOrderUpdated?.();
      }
      showToast(err.message, { type: 'error', title: 'Verification Error' });
    } finally {
      setProcessingPay(false);
    }
  };

  if (confirmedOrder) {
    const rackLabel =
      confirmedOrder.pickup_rack ||
      (confirmedOrder.pickup_lane ? `RACK ${confirmedOrder.pickup_lane}` : 'COUNTER');
    const paidPayment = confirmedOrder.payments?.find((p) => p.status === 'Successful');

    return (
      <div className="mx-auto max-w-3xl space-y-5">
        <div className="rounded-3xl border-2 border-emerald-300 bg-white p-6 shadow-md sm:p-8">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-4">
            <div>
              <p className="inline-flex items-center gap-1.5 rounded-full bg-emerald-100 px-3.5 py-1 text-xs font-black tracking-wider text-emerald-800 uppercase">
                <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
                PAYMENT SUCCESSFUL
              </p>
              <h1 className="mt-2 font-mono text-2xl font-extrabold text-slate-900">
                Order {confirmedOrder.order_number}
              </h1>
              <p className="text-xs text-slate-500">
                Total Paid: ₹{Number(confirmedOrder.total_amount).toFixed(2)}
                {paidPayment?.razorpay_payment_id
                  ? ` • Ref: ${paidPayment.razorpay_payment_id}`
                  : ''}
              </p>
            </div>
            <StatusBadge status={confirmedOrder.status} />
          </div>

          {/* Movie-Ticket Style Digital Pickup Pass */}
          <div className="mt-5 grid gap-5 rounded-2xl border-2 border-dashed border-teal-300 bg-gradient-to-br from-slate-900 via-teal-900 to-emerald-900 p-5 text-white sm:grid-cols-3 sm:items-center">
            <div className="space-y-3 sm:col-span-2">
              <div>
                <p className="text-[11px] font-bold tracking-widest text-teal-200 uppercase">
                  YOUR PICKUP TOKEN
                </p>
                <p className="font-mono text-5xl font-black tracking-wider text-white">
                  {confirmedOrder.pickup_token || 'N/A'}
                </p>
              </div>
              <div className="inline-block rounded-xl bg-white/15 px-3.5 py-2">
                <p className="text-[11px] font-bold tracking-wider text-teal-200 uppercase">
                  COLLECTION LOCATION
                </p>
                <p className="text-xl font-black tracking-wide text-white uppercase">
                  {rackLabel}
                </p>
              </div>
              <p className="text-xs font-medium text-teal-100">
                Show this QR code to canteen staff when collecting your food. Your pickup pass remains saved permanently in QR Tokens &amp; History.
              </p>
            </div>

            {confirmedOrder.qr_token && (
              <div className="flex flex-col items-center justify-center rounded-2xl bg-white p-4 text-center text-slate-900 shadow-sm">
                <img
                  src={confirmedOrder.qr_token.qr_image_base64}
                  alt={`QR code for ${confirmedOrder.order_number}`}
                  className="h-36 w-36 rounded-xl border border-slate-200 bg-white p-1"
                />
                <p className="mt-2 font-mono text-xs font-bold text-slate-800">
                  {confirmedOrder.qr_token.token_code}
                </p>
                <p className="text-[11px] font-semibold text-teal-700">Scan at Canteen Counter</p>
              </div>
            )}
          </div>

          <div className="mt-5 space-y-2">
            <h2 className="text-xs font-bold tracking-wider text-slate-500 uppercase">Ordered Items</h2>
            <ul className="space-y-2 rounded-2xl border border-slate-200 bg-slate-50 p-4 text-sm">
              {confirmedOrder.items.map((oi) => (
                <li key={oi.id} className="flex items-center justify-between gap-2">
                  <span className="flex items-center gap-2.5 font-medium text-slate-800">
                    <FoodImage
                      src={oi.image_url}
                      alt={oi.item_name_snapshot}
                      className="h-9 w-12 shrink-0 rounded-lg border border-slate-200 object-cover"
                    />
                    <span>
                      <strong className="text-teal-700">{oi.quantity}×</strong> {oi.item_name_snapshot}
                    </span>
                  </span>
                  <span className="font-bold text-slate-900">₹{Number(oi.line_total).toFixed(2)}</span>
                </li>
              ))}
            </ul>
            <p className="text-xs text-slate-600">
              <strong>Collection Instructions:</strong> Proceed directly to <strong>{rackLabel}</strong> with Token{' '}
              <strong className="font-mono">{confirmedOrder.pickup_token}</strong> and let staff scan your QR code.
            </p>
          </div>

          <div className="mt-6 flex flex-wrap justify-end gap-3 border-t border-slate-100 pt-4">
            <Link
              to="/student/menu"
              className="rounded-xl border border-slate-200 px-4 py-2.5 text-xs font-bold text-slate-700 hover:bg-slate-50"
            >
              Order More Food
            </Link>
            <button
              type="button"
              onClick={() => navigate('/student/orders')}
              className="rounded-xl bg-teal-600 px-5 py-2.5 text-xs font-bold text-white hover:bg-teal-700"
            >
              Open QR Tokens &amp; History
            </button>
          </div>
        </div>
      </div>
    );
  }

  if (items.length === 0 && !paymentSession) {
    return (
      <div className="mx-auto max-w-2xl rounded-3xl border border-slate-200 bg-white p-12 text-center shadow-sm">
        <ShoppingBag className="mx-auto h-12 w-12 text-slate-300" aria-hidden="true" />
        <h1 className="mt-4 text-xl font-bold text-slate-900">Your cart is empty</h1>
        <p className="mt-1.5 text-sm text-slate-500">Browse the canteen menu to add snacks, meals, or beverages.</p>
        <Link
          to="/student/menu"
          className="mt-6 inline-flex items-center justify-center rounded-xl bg-teal-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-teal-700"
        >
          Browse Food Menu
        </Link>
      </div>
    );
  }

  return (
    <div className="grid gap-6 lg:grid-cols-3">
      <div className="space-y-4 lg:col-span-2">
        <div className="flex items-center justify-between">
          <h1 className="text-2xl font-bold text-slate-900">Your Order Cart</h1>
          <button
            type="button"
            onClick={clearCart}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 px-3 py-1.5 text-xs font-semibold text-rose-600 hover:bg-rose-50"
          >
            <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
            Clear Cart
          </button>
        </div>

        <ul className="space-y-3">
          {items.map((item) => (
            <li
              key={item.id}
              className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm"
            >
              <div className="flex items-center gap-3.5">
                <FoodImage
                  src={item.image_url}
                  alt={item.name}
                  className="h-16 w-20 shrink-0 rounded-xl border border-slate-100 object-cover"
                />
                <div>
                  <h2 className="font-bold text-slate-900">{item.name}</h2>
                  <p className="text-xs text-slate-500">₹{item.price.toFixed(2)} each • ~{item.prep_time_minutes} min</p>
                </div>
              </div>

              <div className="flex items-center gap-4">
                <div className="inline-flex items-center gap-1 rounded-xl border border-slate-200 bg-slate-50 p-1">
                  <button
                    type="button"
                    onClick={() => updateQuantity(item.id, item.quantity - 1)}
                    aria-label={`Decrease quantity of ${item.name}`}
                    className="rounded-lg p-1.5 text-slate-700 hover:bg-slate-200"
                  >
                    <Minus className="h-3.5 w-3.5" aria-hidden="true" />
                  </button>
                  <span className="min-w-7 text-center text-sm font-bold">{item.quantity}</span>
                  <button
                    type="button"
                    onClick={() => updateQuantity(item.id, item.quantity + 1)}
                    aria-label={`Increase quantity of ${item.name}`}
                    className="rounded-lg p-1.5 text-slate-700 hover:bg-slate-200"
                  >
                    <Plus className="h-3.5 w-3.5" aria-hidden="true" />
                  </button>
                </div>

                <p className="w-20 text-right font-bold text-slate-900">
                  ₹{(item.price * item.quantity).toFixed(2)}
                </p>
              </div>
            </li>
          ))}
        </ul>
      </div>

      <aside className="h-fit rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <h2 className="text-lg font-bold text-slate-900">Order Summary</h2>
        <form onSubmit={handleProceedToPayment} className="mt-4 space-y-4">
          <div>
            <label htmlFor="order-notes" className="mb-1 block text-xs font-semibold text-slate-700">
              Kitchen Instructions (Optional)
            </label>
            <textarea
              id="order-notes"
              rows={2}
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="e.g., Less spicy, pack separately..."
              className="w-full rounded-xl border border-slate-300 p-2.5 text-sm"
            />
          </div>

          <dl className="space-y-2 border-t border-slate-100 pt-4 text-sm">
            <div className="flex justify-between text-slate-600">
              <dt>Subtotal</dt>
              <dd className="font-medium">₹{subtotal.toFixed(2)}</dd>
            </div>
            <div className="flex justify-between text-slate-600">
              <dt>Campus GST (5%)</dt>
              <dd className="font-medium">₹{tax.toFixed(2)}</dd>
            </div>
            <div className="flex justify-between border-t border-slate-100 pt-2 text-base font-extrabold text-slate-900">
              <dt>Total Payable</dt>
              <dd className="text-teal-700">₹{total.toFixed(2)}</dd>
            </div>
          </dl>

          <button
            type="submit"
            disabled={creating}
            className="flex w-full items-center justify-center gap-2 rounded-xl bg-teal-600 px-4 py-3 text-sm font-bold text-white shadow-sm transition hover:bg-teal-700 disabled:opacity-60"
          >
            <CreditCard className="h-4 w-4" aria-hidden="true" />
            {creating ? 'Initiating Payment...' : `Pay ₹${total.toFixed(2)} & Confirm`}
          </button>

          <p className="flex items-start gap-2 text-[11px] text-slate-500">
            <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-teal-600" aria-hidden="true" />
            Order is confirmed and QR token issued only after backend signature verification.
          </p>
        </form>
      </aside>

      {/* Payment Gateway / Academic Test Simulator Modal */}
      <NativeDialog
        open={Boolean(paymentSession)}
        onClose={() => {
          if (!processingPay && paymentSession) {
            handleSimulatedPay('cancelled');
          }
        }}
        lightDismiss={false}
        title="Complete Online Payment"
      >
        {paymentSession && (
          <div className="space-y-4">
            <div className="rounded-xl border border-amber-200 bg-amber-50 p-3.5 text-xs text-amber-900">
              <p className="flex items-center gap-1.5 font-bold">
                <AlertTriangle className="h-4 w-4 shrink-0 text-amber-600" aria-hidden="true" />
                {paymentSession.init.is_simulated ? 'Academic Simulated Payment Mode' : 'Razorpay TEST MODE'}
              </p>
              <p className="mt-1 leading-relaxed">{paymentSession.init.disclaimer}</p>
            </div>

            <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 text-sm">
              <div className="flex justify-between">
                <span className="text-slate-600">Order Reference</span>
                <span className="font-mono font-bold text-slate-900">{paymentSession.order.order_number}</span>
              </div>
              <div className="mt-2 flex justify-between">
                <span className="text-slate-600">Gateway Order ID</span>
                <span className="font-mono text-xs text-slate-700">{paymentSession.init.razorpay_order_id}</span>
              </div>
              {paymentSession.order.items?.length > 0 && (
                <ul className="mt-3 space-y-2 border-t border-slate-200 pt-2.5 text-xs">
                  {paymentSession.order.items.map((oi) => (
                    <li key={oi.id} className="flex items-center justify-between gap-2">
                      <span className="flex items-center gap-2 text-slate-700">
                        <FoodImage
                          src={oi.image_url}
                          alt={oi.item_name_snapshot}
                          className="h-8 w-10 shrink-0 rounded-lg border border-slate-200 object-cover"
                        />
                        <span>{oi.quantity}× {oi.item_name_snapshot}</span>
                      </span>
                      <span className="font-semibold text-slate-900">₹{Number(oi.line_total).toFixed(2)}</span>
                    </li>
                  ))}
                </ul>
              )}
              <div className="mt-2 flex justify-between border-t border-slate-200 pt-2 text-base font-extrabold">
                <span>Amount</span>
                <span className="text-teal-700">₹{Number(paymentSession.init.amount).toFixed(2)}</span>
              </div>
            </div>

            <div className="space-y-2.5 pt-1">
              <button
                type="button"
                disabled={processingPay}
                onClick={() => handleSimulatedPay('success')}
                className="flex w-full items-center justify-center gap-2 rounded-xl bg-emerald-600 px-4 py-3 text-sm font-bold text-white transition hover:bg-emerald-700 disabled:opacity-60"
              >
                <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
                {processingPay ? 'Verifying Signature...' : `Simulate Successful Payment (₹${Number(paymentSession.init.amount).toFixed(2)})`}
              </button>

              <div className="grid grid-cols-2 gap-2.5">
                <button
                  type="button"
                  disabled={processingPay}
                  onClick={() => handleSimulatedPay('failed')}
                  className="flex items-center justify-center gap-1.5 rounded-xl border border-rose-200 bg-rose-50 px-3 py-2.5 text-xs font-semibold text-rose-700 hover:bg-rose-100"
                >
                  <XCircle className="h-4 w-4" aria-hidden="true" />
                  Simulate Failure
                </button>
                <button
                  type="button"
                  disabled={processingPay}
                  onClick={() => handleSimulatedPay('cancelled')}
                  className="rounded-xl border border-slate-200 px-3 py-2.5 text-xs font-semibold text-slate-700 hover:bg-slate-100"
                >
                  Cancel Payment
                </button>
              </div>
            </div>
          </div>
        )}
      </NativeDialog>
    </div>
  );
}
