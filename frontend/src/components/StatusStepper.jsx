import { CheckCircle2, Clock, XCircle } from 'lucide-react';

export const COLLECTABLE_STATUSES = [
  'Paid',
  'Confirmed',
  'Accepted',
  'Preparing',
  'Prepared',
  'Ready',
];

export const COLLECTED_STATUSES = ['Collected', 'Completed'];

export const STATUS_COLORS = {
  'Awaiting Payment': 'bg-amber-100 text-amber-800 border-amber-200',
  Paid: 'bg-teal-100 text-teal-900 border-teal-300',
  Collected: 'bg-emerald-100 text-emerald-900 border-emerald-300',
  // Historical status badge styles
  Confirmed: 'bg-teal-100 text-teal-900 border-teal-300',
  Accepted: 'bg-teal-100 text-teal-900 border-teal-300',
  Preparing: 'bg-teal-100 text-teal-900 border-teal-300',
  Prepared: 'bg-teal-100 text-teal-900 border-teal-300',
  Ready: 'bg-teal-100 text-teal-900 border-teal-300',
  Completed: 'bg-emerald-100 text-emerald-900 border-emerald-300',
  Cancelled: 'bg-rose-100 text-rose-800 border-rose-200',
};

export function normalizeDisplayStatus(status) {
  if (status === 'Completed') return 'Completed';
  if (status === 'Collected') return 'COLLECTED';
  if (status === 'Ready') return 'Ready';
  if (COLLECTABLE_STATUSES.includes(status)) return 'PAID';
  return status;
}

export function StatusBadge({ status, label }) {
  const cls = STATUS_COLORS[status] || 'bg-slate-100 text-slate-800 border-slate-200';
  const display = label || normalizeDisplayStatus(status);
  const isCollected = COLLECTED_STATUSES.includes(status);
  const isCancelled = status === 'Cancelled';
  const isAwaiting = status === 'Awaiting Payment';

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-bold tracking-wide uppercase ${cls}`}
    >
      {isCollected && <CheckCircle2 className="h-3.5 w-3.5 text-emerald-700" aria-hidden="true" />}
      {isCancelled && <XCircle className="h-3.5 w-3.5 text-rose-700" aria-hidden="true" />}
      {isAwaiting && <Clock className="h-3.5 w-3.5 text-amber-700" aria-hidden="true" />}
      {!isCollected && !isCancelled && !isAwaiting && (
        <CheckCircle2 className="h-3.5 w-3.5 text-teal-700" aria-hidden="true" />
      )}
      {display}
    </span>
  );
}

export default function StatusStepper({ status, collectedAt = null }) {
  if (COLLECTED_STATUSES.includes(status)) {
    return (
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-emerald-300 bg-emerald-50 px-3.5 py-2.5 text-xs text-emerald-900">
        <span className="inline-flex items-center gap-1.5 font-extrabold">
          <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-600" aria-hidden="true" />
          {status === 'Completed' ? 'Order Completed' : 'Order Collected'}
        </span>
        {collectedAt && (
          <span className="font-semibold text-emerald-800">
            {new Date(collectedAt).toLocaleString()}
          </span>
        )}
      </div>
    );
  }

  return (
    <div className="rounded-xl border border-slate-200 bg-slate-50 px-4 py-2.5 text-xs text-slate-700">
      Order Status: <StatusBadge status={status} />
    </div>
  );
}
