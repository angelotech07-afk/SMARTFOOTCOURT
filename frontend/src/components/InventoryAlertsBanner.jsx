import { AlertTriangle, CheckCircle2, PackagePlus, XCircle } from 'lucide-react';
import { Link } from 'react-router-dom';

export function StockStatusBadge({ stockStatus, currentStock }) {
  if (stockStatus === 'OUT_OF_STOCK' || Number(currentStock) <= 0) {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-rose-100 px-2.5 py-0.5 text-[11px] font-bold text-rose-800">
        <XCircle className="h-3 w-3" aria-hidden="true" />
        OUT OF STOCK
      </span>
    );
  }
  if (stockStatus === 'LOW_STOCK') {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-amber-100 px-2.5 py-0.5 text-[11px] font-bold text-amber-900">
        <AlertTriangle className="h-3 w-3" aria-hidden="true" />
        LOW STOCK
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 rounded-full bg-emerald-100 px-2.5 py-0.5 text-[11px] font-bold text-emerald-800">
      <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
      IN STOCK
    </span>
  );
}

export default function InventoryAlertsBanner({ alerts, onQuickRestock, manageLinkTo, manageLabel = 'Manage Inventory' }) {
  if (!alerts) return null;
  const outItems = alerts.out_of_stock_items || [];
  const lowItems = alerts.low_stock_items || [];
  if (outItems.length === 0 && lowItems.length === 0) return null;

  return (
    <section
      aria-label="Low stock and out of stock alerts"
      className="rounded-2xl border border-amber-300 bg-amber-50/90 p-4 shadow-sm"
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-amber-200 text-amber-900">
            <AlertTriangle className="h-5 w-5" aria-hidden="true" />
          </span>
          <div>
            <h2 className="text-sm font-extrabold text-amber-950">
              Inventory Stock Alerts ({outItems.length} Out of Stock • {lowItems.length} Low Stock)
            </h2>
            <p className="text-xs text-amber-800">
              Items at or below their configured threshold are highlighted below and automatically clear once restocked.
            </p>
          </div>
        </div>
        {manageLinkTo && (
          <Link
            to={manageLinkTo}
            className="rounded-xl bg-amber-900 px-3.5 py-2 text-xs font-bold text-white hover:bg-amber-950"
          >
            {manageLabel} →
          </Link>
        )}
      </div>

      <div className="mt-3 flex flex-wrap gap-2">
        {outItems.map((it) => (
          <div
            key={`out-${it.food_item_id}`}
            className="inline-flex items-center gap-2 rounded-xl border border-rose-300 bg-white px-3 py-1.5 text-xs shadow-2xs"
          >
            <span className="font-bold text-rose-800">OUT OF STOCK:</span>
            <span className="font-semibold text-slate-900">{it.name}</span>
            <span className="font-mono font-bold text-rose-700">0 {it.unit}</span>
            {onQuickRestock && (
              <button
                type="button"
                onClick={() => onQuickRestock(it)}
                className="inline-flex items-center gap-1 rounded-lg bg-teal-600 px-2 py-0.5 text-[11px] font-bold text-white hover:bg-teal-700"
              >
                <PackagePlus className="h-3 w-3" aria-hidden="true" />
                Restock
              </button>
            )}
          </div>
        ))}
        {lowItems.map((it) => (
          <div
            key={`low-${it.food_item_id}`}
            className="inline-flex items-center gap-2 rounded-xl border border-amber-300 bg-white px-3 py-1.5 text-xs shadow-2xs"
          >
            <span className="font-bold text-amber-800">LOW STOCK:</span>
            <span className="font-semibold text-slate-900">{it.name}</span>
            <span className="font-mono font-bold text-amber-900">
              {it.current_stock} / {it.low_stock_threshold} {it.unit}
            </span>
            {onQuickRestock && (
              <button
                type="button"
                onClick={() => onQuickRestock(it)}
                className="inline-flex items-center gap-1 rounded-lg bg-teal-600 px-2 py-0.5 text-[11px] font-bold text-white hover:bg-teal-700"
              >
                <PackagePlus className="h-3 w-3" aria-hidden="true" />
                Restock
              </button>
            )}
          </div>
        ))}
      </div>
    </section>
  );
}
