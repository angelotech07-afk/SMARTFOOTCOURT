import { CheckCircle2, MapPin, ShieldCheck } from 'lucide-react';
import { COLLECTED_STATUSES } from './StatusStepper';

export default function PickupTokenCard({ order }) {
  if (!order?.pickup_token) return null;

  const isCollected = COLLECTED_STATUSES.includes(order.status) || Boolean(order.collected_at);
  const rackLabel = order.pickup_rack || (order.pickup_lane ? `Rack ${order.pickup_lane}` : 'Counter');

  return (
    <div
      className={`rounded-2xl border p-4 transition ${
        isCollected
          ? 'border-emerald-200 bg-emerald-50/70 text-slate-900'
          : 'border-teal-700 bg-gradient-to-r from-slate-900 via-teal-900 to-emerald-900 text-white shadow-sm'
      }`}
    >
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex flex-wrap items-center gap-4">
          <div
            className={`flex min-w-28 flex-col items-center justify-center rounded-2xl px-4 py-3 text-center ${
              isCollected ? 'bg-emerald-600 text-white shadow-sm' : 'bg-white text-slate-950 shadow-sm'
            }`}
          >
            <span className="text-[10px] font-bold tracking-wider uppercase opacity-80">
              Your Pickup Token
            </span>
            <span className="font-mono text-3xl font-black tracking-wide">
              {order.pickup_token}
            </span>
          </div>

          <div className="space-y-1">
            <p
              className={`text-xs font-bold tracking-wider uppercase ${
                isCollected ? 'text-emerald-800' : 'text-teal-200'
              }`}
            >
              COLLECTION LOCATION:{' '}
              <span className="text-base font-black uppercase">{rackLabel}</span>
            </p>

            {isCollected ? (
              <p className="inline-flex items-center gap-1.5 text-sm font-bold text-emerald-900">
                <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-600" aria-hidden="true" />
                COLLECTED at {rackLabel}
                {order.collected_at ? ` • ${new Date(order.collected_at).toLocaleString()}` : ''}
              </p>
            ) : (
              <>
                <p className="inline-flex items-center gap-1.5 text-sm font-bold text-white">
                  <ShieldCheck className="h-4 w-4 shrink-0 text-emerald-400" aria-hidden="true" />
                  PAYMENT SUCCESSFUL
                </p>
                <p className="flex items-center gap-1.5 text-xs text-teal-100">
                  <MapPin className="h-3.5 w-3.5 shrink-0 text-teal-300" aria-hidden="true" />
                  Show this QR code to canteen staff when collecting your food at {rackLabel}.
                </p>
              </>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
