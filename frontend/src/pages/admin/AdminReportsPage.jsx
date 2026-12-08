import { useCallback, useEffect, useState } from 'react';
import { Download, PlusCircle } from 'lucide-react';
import { api } from '../../services/api';
import { useToast } from '../../context/ToastContext';

export default function AdminReportsPage() {
  const { showToast } = useToast();
  const [items, setItems] = useState([]);
  const [wastage, setWastage] = useState(null);
  const [form, setForm] = useState({
    food_item_id: '',
    record_date: new Date().toISOString().slice(0, 10),
    prepared_qty: 40,
    ordered_qty: 32,
    recorded_wastage_qty: 6,
    notes: '',
  });
  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    try {
      const [foods, insights] = await Promise.all([
        api.get('/api/menu/items'),
        api.get('/api/analytics/ml/insights'),
      ]);
      setItems(foods);
      setWastage(insights.wastage);
      if (foods.length > 0) {
        setForm((prev) => ({ ...prev, food_item_id: prev.food_item_id || String(foods[0].id) }));
      }
    } catch (err) {
      showToast(err.message, { type: 'error' });
    }
  }, [showToast]);

  useEffect(() => {
    load();
  }, [load]);

  const handleLogWastage = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      await api.post('/api/admin/wastage', {
        food_item_id: Number(form.food_item_id),
        record_date: form.record_date,
        prepared_qty: Number(form.prepared_qty),
        ordered_qty: Number(form.ordered_qty),
        recorded_wastage_qty: form.recorded_wastage_qty === '' ? null : Number(form.recorded_wastage_qty),
        notes: form.notes || null,
      });
      showToast('Physical wastage measurement recorded.', { type: 'success' });
      setForm((p) => ({ ...p, notes: '' }));
      await load();
    } catch (err) {
      showToast(err.message, { type: 'error' });
    } finally {
      setSaving(false);
    }
  };

  const downloadCsv = async (includeSample) => {
    try {
      const text = await api.get(`/api/admin/reports/orders.csv?include_sample=${includeSample}`);
      const blob = new Blob([text], { type: 'text/csv;charset=utf-8;' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `smartfoodcourt_report_${includeSample ? 'full' : 'live'}.csv`;
      a.click();
      URL.revokeObjectURL(url);
      showToast('Report downloaded.', { type: 'success' });
    } catch (err) {
      showToast(err.message, { type: 'error' });
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Reports &amp; Wastage Logs</h1>
          <p className="text-sm text-slate-500">Export CSV reports and log physically measured end-of-day food wastage.</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => downloadCsv(false)}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-4 py-2 text-xs font-semibold text-slate-800 hover:bg-slate-50"
          >
            <Download className="h-4 w-4" aria-hidden="true" />
            Live Orders CSV
          </button>
          <button
            type="button"
            onClick={() => downloadCsv(true)}
            className="inline-flex items-center gap-1.5 rounded-xl bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800"
          >
            <Download className="h-4 w-4" aria-hidden="true" />
            Full Report CSV (With Sample)
          </button>
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        {/* Log Physical Wastage Form */}
        <form onSubmit={handleLogWastage} className="space-y-3.5 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="flex items-center gap-2 text-base font-bold text-slate-900">
            <PlusCircle className="h-4 w-4 text-teal-600" aria-hidden="true" />
            Log Physical Wastage Entry
          </h2>
          <div>
            <label htmlFor="w-item" className="mb-1 block text-xs font-semibold text-slate-700">Food Item</label>
            <select
              id="w-item"
              value={form.food_item_id}
              onChange={(e) => setForm((p) => ({ ...p, food_item_id: e.target.value }))}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            >
              {items.map((it) => (
                <option key={it.id} value={it.id}>{it.name}</option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="w-date" className="mb-1 block text-xs font-semibold text-slate-700">Date</label>
            <input id="w-date" type="date" required value={form.record_date} onChange={(e) => setForm((p) => ({ ...p, record_date: e.target.value }))} className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm" />
          </div>
          <div className="grid grid-cols-3 gap-2">
            <div>
              <label htmlFor="w-prep" className="mb-1 block text-[11px] font-semibold text-slate-700">Prepared</label>
              <input id="w-prep" type="number" min="0" required value={form.prepared_qty} onChange={(e) => setForm((p) => ({ ...p, prepared_qty: e.target.value }))} className="w-full rounded-xl border border-slate-300 px-2.5 py-2 text-sm" />
            </div>
            <div>
              <label htmlFor="w-ord" className="mb-1 block text-[11px] font-semibold text-slate-700">Ordered</label>
              <input id="w-ord" type="number" min="0" required value={form.ordered_qty} onChange={(e) => setForm((p) => ({ ...p, ordered_qty: e.target.value }))} className="w-full rounded-xl border border-slate-300 px-2.5 py-2 text-sm" />
            </div>
            <div>
              <label htmlFor="w-waste" className="mb-1 block text-[11px] font-semibold text-slate-700">Measured Waste</label>
              <input id="w-waste" type="number" min="0" value={form.recorded_wastage_qty} onChange={(e) => setForm((p) => ({ ...p, recorded_wastage_qty: e.target.value }))} className="w-full rounded-xl border border-slate-300 px-2.5 py-2 text-sm" />
            </div>
          </div>
          <div>
            <label htmlFor="w-notes" className="mb-1 block text-xs font-semibold text-slate-700">Notes</label>
            <input id="w-notes" type="text" value={form.notes} onChange={(e) => setForm((p) => ({ ...p, notes: e.target.value }))} placeholder="Reason or shift note..." className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm" />
          </div>
          <button
            type="submit"
            disabled={saving}
            className="w-full rounded-xl bg-teal-600 px-4 py-2.5 text-xs font-bold text-white hover:bg-teal-700 disabled:opacity-60"
          >
            {saving ? 'Saving...' : 'Record Measurement'}
          </button>
        </form>

        {/* Wastage Log Table */}
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm lg:col-span-2">
          <h2 className="mb-2 text-base font-bold text-slate-900">Recorded Wastage &amp; Surplus Log</h2>
          <p className="mb-4 text-xs text-slate-500">{wastage?.measurement_disclaimer}</p>
          <div tabIndex={0} role="region" aria-labelledby="waste-log-cap" className="table-wrapper max-h-96">
            <table className="w-full border-collapse text-left text-xs">
              <caption id="waste-log-cap" className="visually-hidden">Food wastage and surplus records</caption>
              <thead className="bg-slate-50 font-semibold text-slate-600 uppercase">
                <tr>
                  <th scope="col" className="px-3 py-2">Date</th>
                  <th scope="col" className="px-3 py-2">Item</th>
                  <th scope="col" className="px-3 py-2 text-right">Prepared</th>
                  <th scope="col" className="px-3 py-2 text-right">Ordered</th>
                  <th scope="col" className="px-3 py-2 text-right">Est. Surplus</th>
                  <th scope="col" className="px-3 py-2 text-right">Measured Waste</th>
                  <th scope="col" className="px-3 py-2">Type</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {(wastage?.recent_wastage_logs || []).map((w) => (
                  <tr key={w.id}>
                    <td className="px-3 py-2">{w.record_date}</td>
                    <td className="px-3 py-2 font-semibold text-slate-900">{w.food_item_name}</td>
                    <td className="px-3 py-2 text-right">{w.prepared_qty}</td>
                    <td className="px-3 py-2 text-right">{w.ordered_qty}</td>
                    <td className="px-3 py-2 text-right font-semibold text-amber-700">{w.estimated_surplus_qty}</td>
                    <td className="px-3 py-2 text-right font-bold text-rose-700">
                      {w.recorded_wastage_qty !== null ? w.recorded_wastage_qty : '—'}
                    </td>
                    <td className="px-3 py-2">
                      <span className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                        w.is_measured ? 'bg-emerald-100 text-emerald-800' : 'bg-slate-100 text-slate-700'
                      }`}>
                        {w.is_measured ? 'Measured' : 'Estimated'}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
}
