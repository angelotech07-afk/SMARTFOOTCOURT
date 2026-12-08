import { useCallback, useEffect, useState } from 'react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { AlertCircle, BrainCircuit, Clock, Flame, RefreshCw, Sparkles, TrendingUp } from 'lucide-react';
import { api, resolveMediaUrl } from '../../services/api';
import { useToast } from '../../context/ToastContext';

const PIE_COLORS = ['#0d9488', '#f59e0b', '#6366f1', '#ec4899', '#10b981', '#0ea5e9'];

export default function AdminAnalyticsMLPage() {
  const { showToast } = useToast();
  const [dash, setDash] = useState(null);
  const [ml, setMl] = useState(null);
  const [loading, setLoading] = useState(true);
  const [retraining, setRetraining] = useState(false);

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [d, m] = await Promise.all([
        api.get('/api/analytics/dashboard?include_sample=true'),
        api.get('/api/analytics/ml/insights'),
      ]);
      setDash(d);
      setMl(m);
    } catch (err) {
      showToast(err.message, { type: 'error', title: 'Analytics Error' });
    } finally {
      setLoading(false);
    }
  }, [showToast]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleRetrain = async () => {
    setRetraining(true);
    try {
      await api.post('/api/analytics/ml/train', {});
      showToast('Scikit-learn Demand & Peak Hour models retrained.', { type: 'success', title: 'Models Updated' });
      await loadData();
    } catch (err) {
      showToast(err.message, { type: 'error' });
    } finally {
      setRetraining(false);
    }
  };

  if (loading) {
    return (
      <div className="space-y-4">
        <div className="h-24 animate-pulse rounded-2xl bg-slate-200" />
        <div className="grid gap-4 lg:grid-cols-2">
          <div className="h-72 animate-pulse rounded-2xl bg-slate-200" />
          <div className="h-72 animate-pulse rounded-2xl bg-slate-200" />
        </div>
      </div>
    );
  }

  const forecast = ml?.forecast || {};
  const peakModel = forecast.peak_hour_model || {};
  const demandModel = forecast.demand_model || {};
  const trends = ml?.trends || {};
  const wastage = ml?.wastage || {};

  return (
    <div className="space-y-8">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Analytics &amp; Machine Learning Intelligence</h1>
          <p className="text-sm text-slate-500">
            Database-driven Recharts analytics paired with Scikit-learn Demand, Peak Hour, Trend &amp; Wastage models.
          </p>
        </div>

        <button
          type="button"
          disabled={retraining}
          onClick={handleRetrain}
          className="inline-flex items-center gap-2 rounded-xl bg-teal-600 px-4 py-2.5 text-xs font-bold text-white shadow-sm hover:bg-teal-700 disabled:opacity-60"
        >
          <RefreshCw className={`h-4 w-4 ${retraining ? 'animate-spin' : ''}`} aria-hidden="true" />
          {retraining ? 'Training Models...' : 'Retrain ML Models'}
        </button>
      </div>

      {/* Provenance Banner */}
      {forecast.data_provenance_note && (
        <div className="flex items-start gap-3 rounded-2xl border border-amber-200 bg-amber-50 p-4 text-xs text-amber-900">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" aria-hidden="true" />
          <div>
            <p className="font-bold">Academic Data Provenance &amp; Evaluation Summary</p>
            <p className="mt-0.5">{forecast.data_provenance_note}</p>
          </div>
        </div>
      )}

      {/* Recharts Business Analytics Grid */}
      <section className="space-y-4">
        <h2 className="text-lg font-bold text-slate-900">Revenue &amp; Order Analytics</h2>

        <div className="grid gap-6 lg:grid-cols-2">
          {/* Daily Revenue & Order Count */}
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <h3 className="mb-3 text-sm font-bold text-slate-800">Daily Revenue (Last 14 Days)</h3>
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={dash?.daily_revenue || []}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="date" tick={{ fontSize: 11 }} tickFormatter={(v) => v.slice(5)} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Area type="monotone" dataKey="revenue" stroke="#0d9488" fill="#99f6e4" name="Revenue (₹)" />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* Weekly & Monthly Revenue */}
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <h3 className="mb-3 text-sm font-bold text-slate-800">Weekly Revenue &amp; Order Volume</h3>
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={dash?.weekly_revenue || []}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="week" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Legend />
                  <Bar dataKey="revenue" fill="#0f766e" radius={[6, 6, 0, 0]} name="Revenue (₹)" />
                  <Bar dataKey="orders" fill="#f59e0b" radius={[6, 6, 0, 0]} name="Orders" />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* Monthly Revenue */}
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <h3 className="mb-3 text-sm font-bold text-slate-800">Monthly Revenue Summary</h3>
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={dash?.monthly_revenue || []}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="revenue" fill="#6366f1" radius={[6, 6, 0, 0]} name="Monthly Revenue (₹)" />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* Peak Ordering Hours */}
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <h3 className="mb-3 text-sm font-bold text-slate-800">Peak Ordering Hours (Historical Orders)</h3>
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={dash?.peak_hours || []}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="hour" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="orders" fill="#ea580c" radius={[6, 6, 0, 0]} name="Orders" />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* Popular Food Items */}
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <h3 className="mb-3 text-sm font-bold text-slate-800">Top Popular Food Items (Qty Sold)</h3>
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={dash?.popular_items || []} layout="vertical" margin={{ left: 25 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis type="number" tick={{ fontSize: 11 }} />
                  <YAxis dataKey="name" type="category" width={120} tick={{ fontSize: 10 }} />
                  <Tooltip />
                  <Bar dataKey="quantity" fill="#10b981" radius={[0, 6, 6, 0]} name="Units Sold" />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* Category Distribution & Completed vs Cancelled */}
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <h3 className="mb-2 text-sm font-bold text-slate-800">Category Revenue Share</h3>
              <div className="h-56 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={dash?.category_distribution || []}
                      dataKey="revenue"
                      nameKey="category"
                      innerRadius={40}
                      outerRadius={70}
                    >
                      {(dash?.category_distribution || []).map((_, idx) => (
                        <Cell key={idx} fill={PIE_COLORS[idx % PIE_COLORS.length]} />
                      ))}
                    </Pie>
                    <Tooltip />
                    <Legend wrapperStyle={{ fontSize: '11px' }} />
                  </PieChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <h3 className="mb-2 text-sm font-bold text-slate-800">Completed vs Cancelled</h3>
              <div className="h-56 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={dash?.order_outcomes || []}
                      dataKey="value"
                      nameKey="name"
                      innerRadius={40}
                      outerRadius={70}
                    >
                      <Cell fill="#10b981" />
                      <Cell fill="#ef4444" />
                      <Cell fill="#f59e0b" />
                    </Pie>
                    <Tooltip />
                    <Legend wrapperStyle={{ fontSize: '11px' }} />
                  </PieChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* ML Models 1 & 2 */}
      <section className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="flex items-center gap-2 text-lg font-bold text-slate-900">
            <BrainCircuit className="h-5 w-5 text-teal-600" aria-hidden="true" />
            ML Model 1 &amp; 2: Demand &amp; Peak Hour Forecasting ({forecast.target_date})
          </h2>
          <div className="flex flex-wrap gap-2 text-xs">
            <span className="rounded-lg bg-slate-900 px-3 py-1 font-mono font-semibold text-white">
              Demand MAE: {demandModel.mae ?? '—'} | RMSE: {demandModel.rmse ?? '—'}
            </span>
            <span className="rounded-lg bg-amber-100 px-3 py-1 font-mono font-semibold text-amber-900">
              Peak MAE: {peakModel.mae ?? '—'} | RMSE: {peakModel.rmse ?? '—'}
            </span>
          </div>
        </div>

        {/* Peak Hour Slots */}
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
          <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
            <p className="text-xs font-semibold text-slate-500">Morning Demand (8–11)</p>
            <p className="mt-1 text-2xl font-extrabold text-slate-900">{peakModel.morning_demand ?? 0} orders</p>
          </div>
          <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
            <p className="text-xs font-semibold text-slate-500">Afternoon Demand (12–15)</p>
            <p className="mt-1 text-2xl font-extrabold text-orange-600">{peakModel.afternoon_demand ?? 0} orders</p>
          </div>
          <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
            <p className="text-xs font-semibold text-slate-500">Evening Demand (16–20)</p>
            <p className="mt-1 text-2xl font-extrabold text-indigo-600">{peakModel.evening_demand ?? 0} orders</p>
          </div>
          <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
            <p className="flex items-center gap-1 text-xs font-semibold text-slate-500">
              <Clock className="h-3.5 w-3.5" aria-hidden="true" />
              Expected Peak Hours
            </p>
            <p className="mt-1 text-base font-extrabold text-teal-700">
              {(peakModel.expected_peak_hours || []).join(', ') || '—'}
            </p>
          </div>
          <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
            <p className="flex items-center gap-1 text-xs font-semibold text-slate-500">
              <Flame className="h-3.5 w-3.5 text-rose-500" aria-hidden="true" />
              Busiest Day
            </p>
            <p className="mt-1 text-xl font-extrabold text-slate-900">{peakModel.busiest_day_of_week || '—'}</p>
          </div>
        </div>

        {/* Predicted vs Actual Demand Chart + Table */}
        <div className="grid gap-6 lg:grid-cols-2">
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <h3 className="mb-3 text-sm font-bold text-slate-800">Predicted vs Historical Average Demand</h3>
            <div className="h-72 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={(forecast.demand_predictions || []).slice(0, 8)}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="food_item_name" tick={{ fontSize: 10 }} interval={0} angle={-18} textAnchor="end" height={55} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Legend />
                  <Bar dataKey="actual_historical_avg" fill="#94a3b8" name="Historical Daily Avg" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="predicted_demand" fill="#0d9488" name="ML Predicted Demand" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <h3 className="mb-3 text-sm font-bold text-slate-800">Item Demand Forecast &amp; Prep Targets</h3>
            <div tabIndex={0} role="region" aria-labelledby="ml-pred-cap" className="table-wrapper max-h-72">
              <table className="w-full border-collapse text-left text-xs">
                <caption id="ml-pred-cap" className="visually-hidden">ML food demand predictions</caption>
                <thead className="bg-slate-50 font-semibold text-slate-600 uppercase">
                  <tr>
                    <th scope="col" className="px-3 py-2">Food Item</th>
                    <th scope="col" className="px-3 py-2 text-right">Hist Avg</th>
                    <th scope="col" className="px-3 py-2 text-right">Predicted</th>
                    <th scope="col" className="px-3 py-2 text-right">Rec. Prep</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {(forecast.demand_predictions || []).map((p) => (
                    <tr key={p.food_item_id}>
                      <td className="px-3 py-2 font-semibold text-slate-900">{p.food_item_name}</td>
                      <td className="px-3 py-2 text-right text-slate-600">{p.actual_historical_avg}</td>
                      <td className="px-3 py-2 text-right font-bold text-teal-700">{p.predicted_demand}</td>
                      <td className="px-3 py-2 text-right font-extrabold text-slate-900">{p.recommended_prep_qty}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>

        {/* Matplotlib Artifacts */}
        {forecast.charts && (
          <div className="grid gap-6 lg:grid-cols-2">
            <figure className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
              <img
                src={`${resolveMediaUrl(forecast.charts.demand_chart_url)}?t=${encodeURIComponent(forecast.trained_at || '')}`}
                alt="Matplotlib scatter plot comparing actual versus predicted daily demand"
                className="w-full rounded-xl"
              />
              <figcaption className="mt-2 text-xs text-slate-500">
                Generated via Matplotlib + Scikit-learn ({demandModel.algorithm})
              </figcaption>
            </figure>
            <figure className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
              <img
                src={`${resolveMediaUrl(forecast.charts.peak_hours_chart_url)}?t=${encodeURIComponent(forecast.trained_at || '')}`}
                alt="Matplotlib bar chart showing predicted hourly canteen orders"
                className="w-full rounded-xl"
              />
              <figcaption className="mt-2 text-xs text-slate-500">
                Generated via Matplotlib + Scikit-learn ({peakModel.algorithm})
              </figcaption>
            </figure>
          </div>
        )}
      </section>

      {/* ML Models 3 & 4 */}
      <section className="grid gap-6 lg:grid-cols-2">
        {/* Model 3: Food Trend & Combos */}
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="flex items-center gap-2 text-base font-bold text-slate-900">
            <TrendingUp className="h-4 w-4 text-emerald-600" aria-hidden="true" />
            ML Model 3: Food Trend &amp; Co-Occurrence Analysis
          </h2>

          <div className="mt-4 grid gap-4 sm:grid-cols-2">
            <div>
              <h3 className="text-xs font-bold text-emerald-700 uppercase">Most Popular</h3>
              <ul className="mt-2 space-y-1.5 text-xs">
                {(trends.most_popular_items || []).map((i) => (
                  <li key={i.food_item_id} className="flex justify-between rounded-lg bg-emerald-50/70 px-2.5 py-1.5">
                    <span className="font-semibold text-slate-800">{i.item_name}</span>
                    <span className="font-bold text-emerald-800">{i.total_qty} sold</span>
                  </li>
                ))}
              </ul>
            </div>

            <div>
              <h3 className="text-xs font-bold text-rose-700 uppercase">Least Popular</h3>
              <ul className="mt-2 space-y-1.5 text-xs">
                {(trends.least_popular_items || []).map((i) => (
                  <li key={i.food_item_id} className="flex justify-between rounded-lg bg-rose-50/70 px-2.5 py-1.5">
                    <span className="font-semibold text-slate-800">{i.item_name}</span>
                    <span className="font-bold text-rose-800">{i.total_qty} sold</span>
                  </li>
                ))}
              </ul>
            </div>
          </div>

          <div className="mt-5">
            <h3 className="text-xs font-bold text-slate-600 uppercase">Frequently Ordered Combinations</h3>
            <ul className="mt-2 space-y-1.5 text-xs">
              {(trends.frequent_combinations || []).map((c, idx) => (
                <li key={idx} className="flex items-center justify-between rounded-xl border border-slate-100 bg-slate-50 px-3 py-2">
                  <span className="font-semibold text-slate-800">
                    {c.item_a} + {c.item_b}
                  </span>
                  <span className="rounded-full bg-teal-100 px-2.5 py-0.5 font-bold text-teal-800">
                    {c.co_occurrence_count} orders ({c.pair_share_pct}%)
                  </span>
                </li>
              ))}
            </ul>
          </div>
        </div>

        {/* Model 4: Food Wastage Reduction */}
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="flex items-center gap-2 text-base font-bold text-slate-900">
            <Sparkles className="h-4 w-4 text-amber-600" aria-hidden="true" />
            ML Model 4: Food Wastage Reduction Insights
          </h2>
          <p className="mt-1.5 rounded-xl bg-slate-50 p-3 text-xs text-slate-600">
            {wastage.measurement_disclaimer}
          </p>

          <ul className="mt-4 max-h-80 space-y-2.5 overflow-y-auto pr-1">
            {(wastage.recommendations || []).map((r) => (
              <li key={r.food_item_id} className="rounded-xl border border-slate-200 p-3 text-xs">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-bold text-slate-900">{r.food_item_name}</span>
                  <span
                    className={`rounded-full px-2 py-0.5 font-semibold ${
                      r.risk_level.includes('High')
                        ? 'bg-rose-100 text-rose-800'
                        : r.risk_level.includes('Moderate')
                          ? 'bg-amber-100 text-amber-800'
                          : r.risk_level.includes('Under')
                            ? 'bg-sky-100 text-sky-800'
                            : 'bg-emerald-100 text-emerald-800'
                    }`}
                  >
                    {r.risk_level}
                  </span>
                </div>
                <p className="mt-1 text-slate-600">{r.recommendation}</p>
              </li>
            ))}
          </ul>
        </div>
      </section>
    </div>
  );
}
