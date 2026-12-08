import { useEffect, useState } from 'react';
import { api } from '../../services/api';
import { useToast } from '../../context/ToastContext';

const PAY_BADGES = {
  Successful: 'bg-emerald-100 text-emerald-800',
  Pending: 'bg-amber-100 text-amber-800',
  Failed: 'bg-rose-100 text-rose-800',
  Refunded: 'bg-slate-200 text-slate-800',
};

export default function StudentPaymentsPage() {
  const [payments, setPayments] = useState([]);
  const [loading, setLoading] = useState(true);
  const { showToast } = useToast();

  useEffect(() => {
    api
      .get('/api/orders/my/payments')
      .then(setPayments)
      .catch((err) => showToast(err.message, { type: 'error' }))
      .finally(() => setLoading(false));
  }, [showToast]);

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Payment History</h1>
        <p className="text-sm text-slate-500">Verified gateway and academic test mode payment records.</p>
      </div>

      <div className="rounded-2xl border border-slate-200 bg-white shadow-sm">
        {loading ? (
          <div className="p-8 text-center text-sm text-slate-500">Loading payment records...</div>
        ) : payments.length === 0 ? (
          <div className="p-10 text-center text-sm text-slate-500">No payment transactions recorded yet.</div>
        ) : (
          <div tabIndex={0} role="region" aria-labelledby="pay-history-cap" className="table-wrapper">
            <table className="w-full border-collapse text-left text-sm">
              <caption id="pay-history-cap" className="visually-hidden">
                Student payment transactions
              </caption>
              <thead className="bg-slate-50 text-xs font-semibold tracking-wider text-slate-600 uppercase">
                <tr>
                  <th scope="col" className="px-4 py-3">Date</th>
                  <th scope="col" className="px-4 py-3">Order ID</th>
                  <th scope="col" className="px-4 py-3">Gateway Ref</th>
                  <th scope="col" className="px-4 py-3">Mode</th>
                  <th scope="col" className="px-4 py-3">Status</th>
                  <th scope="col" className="px-4 py-3 text-right">Amount</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {payments.map((p) => (
                  <tr key={p.id} className="hover:bg-slate-50/70">
                    <td className="px-4 py-3 text-xs text-slate-600">
                      {new Date(p.created_at).toLocaleString()}
                    </td>
                    <td className="px-4 py-3 font-semibold text-slate-900">#{p.order_id}</td>
                    <td className="px-4 py-3 font-mono text-xs text-slate-600">
                      {p.razorpay_payment_id || p.razorpay_order_id || '—'}
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-600">
                      {p.provider === 'razorpay_test' ? 'Razorpay Test' : 'Academic Simulated'}
                    </td>
                    <td className="px-4 py-3">
                      <span className={`inline-block rounded-full px-2.5 py-0.5 text-xs font-semibold ${PAY_BADGES[p.status] || 'bg-slate-100'}`}>
                        {p.status}
                      </span>
                      {p.failure_reason && (
                        <p className="mt-0.5 text-[11px] text-rose-600">{p.failure_reason}</p>
                      )}
                    </td>
                    <td className="px-4 py-3 text-right font-bold text-slate-900">
                      ₹{Number(p.amount).toFixed(2)}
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
