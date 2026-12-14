import { useMemo, useState } from 'react';
import {
  CheckCircle2,
  Flame,
  Package,
  Printer,
  QrCode,
  RefreshCw,
  ShieldCheck,
  Snowflake,
  Tag,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import { COLLECTABLE_STATUSES, COLLECTED_STATUSES, StatusBadge } from '../../components/StatusStepper';
import NativeDialog from '../../components/NativeDialog';
import InventoryAlertsBanner from '../../components/InventoryAlertsBanner';

const RACKS = ['ALL', 'A', 'B', 'C', 'D'];

const TEMP_BADGE = {
  HOT: { label: 'HOT', cls: 'bg-orange-100 text-orange-800 border-orange-200', icon: Flame },
  COLD: { label: 'COLD', cls: 'bg-cyan-100 text-cyan-800 border-cyan-200', icon: Snowflake },
  FROZEN: { label: 'FROZEN', cls: 'bg-sky-100 text-sky-900 border-sky-200', icon: Snowflake },
  AMBIENT: { label: 'AMBIENT', cls: 'bg-slate-100 text-slate-700 border-slate-200', icon: Package },
};

const RACK_BADGE = {
  A: 'bg-emerald-600 text-white',
  B: 'bg-indigo-600 text-white',
  C: 'bg-amber-600 text-white',
  D: 'bg-rose-600 text-white',
};

export default function StaffQueuePage({ orders, loading, onRefresh, alerts }) {
  const [rackFilter, setRackFilter] = useState('ALL');
  const [labelOrder, setLabelOrder] = useState(null);

  // Automatic Kitchen Queue shows all uncollected paid orders (newest paid on top or selectable)
  const waitingOrders = useMemo(
    () => orders.filter((o) => COLLECTABLE_STATUSES.includes(o.status)),
    [orders]
  );

  const rackCounts = useMemo(() => {
    const counts = { A: 0, B: 0, C: 0, D: 0 };
    for (const o of waitingOrders) {
      if (o.pickup_lane && counts[o.pickup_lane] !== undefined) {
        counts[o.pickup_lane] += 1;
      }
    }
    return counts;
  }, [waitingOrders]);

  const filtered = useMemo(() => {
    if (rackFilter === 'ALL') return waitingOrders;
    return waitingOrders.filter((o) => o.pickup_lane === rackFilter);
  }, [waitingOrders, rackFilter]);

  const recentCompleted = useMemo(
    () =>
      orders
        .filter((o) => COLLECTED_STATUSES.includes(o.status))
        .filter((o) => rackFilter === 'ALL' || o.pickup_lane === rackFilter)
        .sort((a, b) => new Date(b.collected_at || b.updated_at) - new Date(a.collected_at || a.updated_at))
        .slice(0, 12),
    [orders, rackFilter]
  );

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Kitchen Orders (Auto-Received on Payment)</h1>
          <p className="text-sm text-slate-500">
            Paid orders arrive automatically here. Prepare &amp; pack each order with its Token &amp; Rack label, then place in Rack A, B, C, or D. Hand over via QR Pickup Scanner.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Link
            to="/staff/verify"
            className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 px-3.5 py-2 text-xs font-bold text-white shadow-sm hover:bg-emerald-700"
          >
            <QrCode className="h-3.5 w-3.5" aria-hidden="true" />
            Open QR Scanner
          </Link>
          <button
            type="button"
            onClick={onRefresh}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            Refresh
          </button>
        </div>
      </div>

      {/* Low-Stock & Out-of-Stock Alert Strip */}
      <InventoryAlertsBanner
        alerts={alerts}
        manageLinkTo="/staff/inventory"
        manageLabel="Restock in Inventory"
      />

      {/* Rack A-D Summary Strip & Filter */}
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
        <button
          type="button"
          onClick={() => setRackFilter('ALL')}
          className={`rounded-2xl border p-4 text-left transition ${
            rackFilter === 'ALL'
              ? 'border-slate-900 bg-slate-900 text-white shadow-sm'
              : 'border-slate-200 bg-white text-slate-900 hover:border-slate-300'
          }`}
        >
          <p className="text-xs font-bold tracking-wider uppercase opacity-75">All Racks</p>
          <p className="mt-1 font-mono text-2xl font-black">{waitingOrders.length}</p>
          <p className="text-[11px] opacity-80">Uncollected Paid Orders</p>
        </button>

        {(['A', 'B', 'C', 'D']).map((code) => {
          const isSelected = rackFilter === code;
          return (
            <button
              key={code}
              type="button"
              onClick={() => setRackFilter(code)}
              className={`rounded-2xl border p-4 text-left transition ${
                isSelected
                  ? 'border-teal-600 bg-teal-600 text-white shadow-sm'
                  : 'border-slate-200 bg-white text-slate-900 hover:border-teal-300'
              }`}
            >
              <div className="flex items-center justify-between">
                <p className="text-xs font-bold tracking-wider uppercase opacity-80">RACK {code}</p>
                <span
                  className={`rounded-md px-2 py-0.5 text-[10px] font-black ${
                    isSelected ? 'bg-white/20 text-white' : RACK_BADGE[code]
                  }`}
                >
                  {code}
                </span>
              </div>
              <p className="mt-1 font-mono text-2xl font-black">{rackCounts[code]}</p>
              <p className="text-[11px] opacity-80">Waiting Pickup</p>
            </button>
          );
        })}
      </div>

      {/* Kitchen Order Tickets Grid (ZERO manual status buttons) */}
      {loading ? (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {[1, 2, 3].map((n) => (
            <div key={n} className="h-52 animate-pulse rounded-2xl bg-slate-200" />
          ))}
        </div>
      ) : filtered.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-12 text-center text-sm text-slate-500">
          No uncollected paid orders{rackFilter !== 'ALL' ? ` in Rack ${rackFilter}` : ''}.
        </div>
      ) : (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {filtered.map((order) => {
            const paidRec = order.payments?.find((p) => p.status === 'Successful');
            const rackCls = RACK_BADGE[order.pickup_lane] || 'bg-slate-800 text-white';
            const temps = new Set((order.items || []).map((i) => i.storage_temp || 'AMBIENT'));
            const hasMixedTemp = temps.has('HOT') && (temps.has('COLD') || temps.has('FROZEN'));
            const hasColdOrFrozen = temps.has('COLD') || temps.has('FROZEN');

            return (
              <article
                key={order.id}
                className="flex flex-col justify-between rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"
              >
                <div>
                  {/* Big Token & Rack Header */}
                  <div className="mb-3 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2.5">
                    <div className="flex items-center gap-2">
                      <span className="rounded-lg bg-slate-900 px-3 py-1 font-mono text-xl font-black tracking-wider text-white">
                        {order.pickup_token || '—'}
                      </span>
                      {order.pickup_lane && (
                        <span className={`rounded-lg px-2.5 py-1 text-xs font-black tracking-wide uppercase ${rackCls}`}>
                          RACK {order.pickup_lane}
                        </span>
                      )}
                    </div>
                    <StatusBadge status={order.status} label="PAID" />
                  </div>

                  {/* Order Metadata */}
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <p className="font-mono text-sm font-bold text-slate-900">
                        {order.order_number}
                      </p>
                      <p className="text-xs font-medium text-slate-700">
                        {order.student_name}{' '}
                        {order.student_roll_number ? `(${order.student_roll_number})` : ''}
                      </p>
                    </div>
                    <p className="font-mono text-xs font-semibold text-slate-500">
                      {new Date(order.confirmed_at || order.created_at).toLocaleTimeString([], {
                        hour: '2-digit',
                        minute: '2-digit',
                      })}
                    </p>
                  </div>

                  {/* Temperature-sensitive Reminder */}
                  {hasMixedTemp ? (
                    <p className="mt-2 rounded-lg border border-amber-200 bg-amber-50 px-2.5 py-1.5 text-[11px] font-semibold text-amber-900">
                      Mixed HOT + COLD/FROZEN items: pack cold items separately until counter pickup.
                    </p>
                  ) : hasColdOrFrozen ? (
                    <p className="mt-2 rounded-lg border border-sky-200 bg-sky-50 px-2.5 py-1.5 text-[11px] font-semibold text-sky-900">
                      Temperature sensitive (COLD/FROZEN): hold chilled until QR scan.
                    </p>
                  ) : null}

                  {/* Food Items & Exact Quantities */}
                  <ul className="mt-3 space-y-1.5 rounded-xl bg-slate-50 p-3 text-sm">
                    {order.items?.map((item) => {
                      const tempMeta = TEMP_BADGE[item.storage_temp || 'AMBIENT'] || TEMP_BADGE.AMBIENT;
                      return (
                        <li key={item.id} className="flex items-center justify-between gap-2 text-slate-800">
                          <span className="truncate font-semibold">{item.item_name_snapshot}</span>
                          <span className="flex shrink-0 items-center gap-1.5">
                            <span className={`rounded border px-1.5 py-0.5 text-[10px] font-bold ${tempMeta.cls}`}>
                              {tempMeta.label}
                            </span>
                            <span className="rounded bg-slate-900 px-2 py-0.5 font-mono text-xs font-black text-white">
                              ×{item.quantity}
                            </span>
                          </span>
                        </li>
                      );
                    })}
                  </ul>

                  {order.notes && (
                    <p className="mt-2 rounded-lg bg-amber-50 px-3 py-1.5 text-xs font-medium text-amber-900">
                      Special Note: {order.notes}
                    </p>
                  )}

                  <div className="mt-3 flex flex-wrap items-center gap-2 text-xs">
                    <span className="inline-flex items-center gap-1 rounded-lg bg-emerald-50 px-2.5 py-1 font-bold text-emerald-800">
                      <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
                      PAYMENT: SUCCESSFUL (₹{Number(paidRec?.amount || order.total_amount).toFixed(2)})
                    </span>
                    {order.qr_token && (
                      <span className="rounded-lg bg-slate-100 px-2 py-1 font-mono font-semibold text-slate-700">
                        {order.qr_token.token_code}
                      </span>
                    )}
                  </div>
                </div>

                {/* Kitchen Action Footer: Label Print + Direct Guidance Only (Zero status clicks!) */}
                <div className="mt-4 flex items-center justify-between gap-2 border-t border-slate-100 pt-3">
                  <span className="inline-flex items-center gap-1 text-xs font-semibold text-slate-600">
                    <CheckCircle2 className="h-3.5 w-3.5 text-teal-600" aria-hidden="true" />
                    Place in Rack {order.pickup_lane || '-'}
                  </span>
                  <button
                    type="button"
                    onClick={() => setLabelOrder(order)}
                    className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-bold text-slate-800 hover:bg-slate-100"
                  >
                    <Tag className="h-3.5 w-3.5" aria-hidden="true" />
                    Print Ticket / Label
                  </button>
                </div>
              </article>
            );
          })}
        </div>
      )}

      {/* Recently Collected / Completed Live Feed */}
      {recentCompleted.length > 0 && (
        <section className="rounded-2xl border border-emerald-200 bg-white p-5 shadow-sm">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-base font-bold text-slate-900">
                Completed &amp; Collected Orders ({recentCompleted.length})
              </h2>
              <p className="text-xs text-slate-500">
                Live updates when food is collected via QR scan or student confirmation.
              </p>
            </div>
            <Link
              to="/staff/history"
              className="text-xs font-bold text-teal-700 hover:underline"
            >
              View Full History →
            </Link>
          </div>
          <div className="grid gap-2.5 md:grid-cols-2 xl:grid-cols-3">
            {recentCompleted.map((ord) => (
              <div
                key={ord.id}
                className="flex items-center justify-between gap-3 rounded-xl border border-emerald-200 bg-emerald-50/60 px-3.5 py-2.5 text-xs"
              >
                <div className="min-w-0">
                  <div className="flex items-center gap-2">
                    <span className="rounded bg-slate-900 px-2 py-0.5 font-mono text-[11px] font-bold text-white">
                      {ord.pickup_token || '—'}
                    </span>
                    <span className="truncate font-mono font-bold text-slate-900">
                      {ord.order_number}
                    </span>
                  </div>
                  <p className="mt-0.5 truncate text-slate-600">
                    {ord.student_name} • {ord.items?.map((i) => `${i.quantity}× ${i.item_name_snapshot}`).join(', ')}
                  </p>
                </div>
                <StatusBadge status={ord.status} />
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Printable Kitchen Ticket / Package Label Dialog */}
      <NativeDialog
        open={Boolean(labelOrder)}
        onClose={() => setLabelOrder(null)}
        title="Kitchen Order Ticket &amp; Package Label"
      >
        {labelOrder && (
          <div className="space-y-4">
            <div className="printable-order-label rounded-xl border-2 border-slate-900 bg-white p-5 text-slate-900">
              <div className="flex items-start justify-between border-b-2 border-slate-900 pb-3">
                <div>
                  <p className="text-[11px] font-bold tracking-widest text-slate-500 uppercase">
                    SmartFoodCourt Pickup Label
                  </p>
                  <p className="font-mono text-4xl font-black tracking-wider">
                    TOKEN {labelOrder.pickup_token || 'N/A'}
                  </p>
                </div>
                <div className="text-right">
                  <span className="inline-block rounded-lg bg-slate-900 px-3 py-1 text-sm font-black text-white uppercase">
                    RACK {labelOrder.pickup_lane || '-'}
                  </span>
                  <p className="mt-1 font-mono text-[11px] font-bold text-slate-600">
                    PAYMENT: SUCCESSFUL
                  </p>
                </div>
              </div>
              <div className="mt-3 space-y-1.5 text-xs">
                <p className="font-mono font-bold">Order ID: {labelOrder.order_number}</p>
                <p className="text-slate-600">
                  Student: <strong>{labelOrder.student_name}</strong>
                </p>
                <p className="pt-1 font-bold text-slate-800">
                  Items ({labelOrder.items?.reduce((s, i) => s + i.quantity, 0) || 0}):
                </p>
                <ul className="list-inside list-disc space-y-0.5 text-slate-800">
                  {labelOrder.items?.map((item) => (
                    <li key={item.id}>
                      <strong>{item.quantity}×</strong> {item.item_name_snapshot} ({item.storage_temp || 'AMBIENT'})
                    </li>
                  ))}
                </ul>
                {labelOrder.notes && (
                  <p className="mt-2 rounded bg-amber-50 p-2 font-semibold text-amber-900">
                    Note: {labelOrder.notes}
                  </p>
                )}
              </div>
            </div>

            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setLabelOrder(null)}
                className="rounded-xl border border-slate-200 px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50"
              >
                Close
              </button>
              <button
                type="button"
                onClick={() => window.print()}
                className="inline-flex items-center gap-1.5 rounded-xl bg-slate-900 px-4 py-2 text-sm font-bold text-white hover:bg-slate-800"
              >
                <Printer className="h-4 w-4" aria-hidden="true" />
                Print Ticket
              </button>
            </div>
          </div>
        )}
      </NativeDialog>
    </div>
  );
}
