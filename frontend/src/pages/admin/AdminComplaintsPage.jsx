import { useCallback, useEffect, useState } from 'react';
import {
  AlertCircle,
  BarChart3,
  CheckCircle2,
  Clock,
  Eye,
  MessageSquareWarning,
  Search,
  Star,
} from 'lucide-react';
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { api } from '../../services/api';
import { useToast } from '../../context/ToastContext';
import NativeDialog from '../../components/NativeDialog';
import {
  COMPLAINT_CATEGORIES,
  COMPLAINT_STATUSES,
  ComplaintDetailThread,
  ComplaintStatusBadge,
} from '../../components/ComplaintBadge';

export default function AdminComplaintsPage() {
  const { showToast } = useToast();
  const [viewMode, setViewMode] = useState('complaints'); // complaints | feedback
  const [complaints, setComplaints] = useState([]);
  const [analytics, setAnalytics] = useState(null);
  const [staffMembers, setStaffMembers] = useState([]);
  const [feedbacks, setFeedbacks] = useState([]);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState('');

  // Filters
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [categoryFilter, setCategoryFilter] = useState('');
  const [staffFilter, setStaffFilter] = useState('');

  // Selected complaint management modal
  const [activeComplaint, setActiveComplaint] = useState(null);
  const [manageStatus, setManageStatus] = useState('SUBMITTED');
  const [manageStaffId, setManageStaffId] = useState('');
  const [adminResponse, setAdminResponse] = useState('');
  const [resolutionNotes, setResolutionNotes] = useState('');
  const [savingManage, setSavingManage] = useState(false);
  const [sendingMsg, setSendingMsg] = useState(false);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setErrorMsg('');
    try {
      const params = new URLSearchParams();
      if (search.trim()) params.set('search', search.trim());
      if (statusFilter) params.set('status', statusFilter);
      if (categoryFilter) params.set('category', categoryFilter);
      if (staffFilter) params.set('assigned_staff_id', staffFilter);

      const [compList, anaRes, staffList, fbList] = await Promise.all([
        api.get(`/api/complaints/admin/all?${params.toString()}`),
        api.get('/api/complaints/admin/analytics'),
        api.get('/api/admin/users?role=staff'),
        api.get('/api/feedback/admin/all'),
      ]);
      setComplaints(compList);
      setAnalytics(anaRes);
      setStaffMembers(staffList.filter((u) => u.is_active));
      setFeedbacks(fbList);
    } catch (err) {
      setErrorMsg(err.message || 'Failed to load complaint management data.');
    } finally {
      setLoading(false);
    }
  }, [search, statusFilter, categoryFilter, staffFilter]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const openManageDialog = (c) => {
    setActiveComplaint(c);
    setManageStatus(c.status);
    setManageStaffId(c.assigned_staff_id ? String(c.assigned_staff_id) : '');
    setAdminResponse(c.admin_response || '');
    setResolutionNotes(c.resolution_notes || '');
  };

  const handleSaveManage = async (e) => {
    e.preventDefault();
    if (!activeComplaint) return;
    setSavingManage(true);
    try {
      const payload = {
        status: manageStatus,
        admin_response: adminResponse,
        resolution_notes: resolutionNotes,
      };
      if (manageStaffId) {
        payload.assigned_staff_id = Number(manageStaffId);
      } else if (activeComplaint.assigned_staff_id) {
        payload.unassign_staff = true;
      }

      const updated = await api.patch(`/api/complaints/${activeComplaint.id}/admin-manage`, payload);
      setActiveComplaint(updated);
      showToast(`Complaint ${updated.complaint_code} updated.`, { type: 'success' });
      await loadAll();
    } catch (err) {
      showToast(err.message, { type: 'error', title: 'Update Error' });
    } finally {
      setSavingManage(false);
    }
  };

  const handleSendAdminMessage = async (complaintId, msgText) => {
    setSendingMsg(true);
    try {
      const updated = await api.post(`/api/complaints/${complaintId}/messages`, { message: msgText });
      setActiveComplaint(updated);
      setComplaints((prev) => prev.map((c) => (c.id === updated.id ? updated : c)));
      showToast('Reply sent to student.', { type: 'success' });
      return true;
    } catch (err) {
      showToast(err.message, { type: 'error' });
      return false;
    } finally {
      setSendingMsg(false);
    }
  };

  const kpis = [
    {
      label: 'Total Complaints',
      value: analytics?.total_complaints ?? 0,
      icon: MessageSquareWarning,
      color: 'bg-slate-100 text-slate-700',
    },
    {
      label: 'Pending / Active',
      value: analytics?.pending_complaints ?? 0,
      icon: Clock,
      color: 'bg-amber-50 text-amber-700',
    },
    {
      label: 'Resolved',
      value: analytics?.resolved_complaints ?? 0,
      icon: CheckCircle2,
      color: 'bg-emerald-50 text-emerald-700',
    },
    {
      label: 'Top Complaint Category',
      value: analytics?.most_common_category || 'None yet',
      icon: BarChart3,
      color: 'bg-teal-50 text-teal-700',
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Complaint &amp; Feedback Management</h1>
          <p className="text-sm text-slate-500">
            Assign staff members, post official responses, track resolution SLAs, and monitor student satisfaction.
          </p>
        </div>

        <div className="inline-flex rounded-xl border border-slate-200 bg-white p-1 shadow-xs" role="group" aria-label="Admin grievance views">
          <button
            type="button"
            aria-pressed={viewMode === 'complaints'}
            onClick={() => setViewMode('complaints')}
            className={`rounded-lg px-3.5 py-2 text-xs font-bold transition ${
              viewMode === 'complaints' ? 'bg-slate-900 text-white' : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            Complaints ({analytics?.total_complaints ?? complaints.length})
          </button>
          <button
            type="button"
            aria-pressed={viewMode === 'feedback'}
            onClick={() => setViewMode('feedback')}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-bold transition ${
              viewMode === 'feedback' ? 'bg-amber-500 text-slate-950' : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <Star className="h-3.5 w-3.5" aria-hidden="true" />
            General Feedback ({analytics?.total_feedbacks ?? feedbacks.length})
          </button>
        </div>
      </div>

      {/* Analytics KPI Cards */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {kpis.map((k) => {
          const Icon = k.icon;
          return (
            <div key={k.label} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="flex items-center justify-between">
                <p className="text-xs font-semibold text-slate-500 uppercase">{k.label}</p>
                <span className={`rounded-xl p-2 ${k.color}`}>
                  <Icon className="h-4 w-4" aria-hidden="true" />
                </span>
              </div>
              <p className="mt-2.5 text-2xl font-extrabold text-slate-900">{k.value}</p>
            </div>
          );
        })}
      </div>

      {errorMsg && (
        <div role="alert" className="flex items-center justify-between rounded-2xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-900">
          <span className="inline-flex items-center gap-2">
            <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
            {errorMsg}
          </span>
          <button type="button" onClick={loadAll} className="rounded-xl bg-rose-600 px-3 py-1.5 text-xs font-bold text-white">
            Retry
          </button>
        </div>
      )}

      {viewMode === 'complaints' ? (
        <>
          {/* Category Breakdown Chart */}
          {analytics?.category_breakdown?.length > 0 && (
            <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <h2 className="text-sm font-bold text-slate-900">Most Common Complaint Categories</h2>
              <div className="mt-3 h-52 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={analytics.category_breakdown}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="category" tick={{ fontSize: 11 }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey="count" fill="#0d9488" radius={[6, 6, 0, 0]} name="Complaints" />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </section>
          )}

          {/* Search & Filters */}
          <search className="grid gap-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm sm:grid-cols-2 lg:grid-cols-4">
            <div className="relative">
              <label htmlFor="adm-cmp-search" className="visually-hidden">Search complaints</label>
              <Search className="pointer-events-none absolute top-2.5 left-3 h-4 w-4 text-slate-400" aria-hidden="true" />
              <input
                id="adm-cmp-search"
                type="search"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="ID, student, subject, order..."
                className="w-full rounded-xl border border-slate-300 py-2 pr-3 pl-9 text-xs"
              />
            </div>

            <select
              aria-label="Filter by status"
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium"
            >
              <option value="">All Statuses</option>
              {COMPLAINT_STATUSES.map((st) => (
                <option key={st} value={st}>
                  {st}
                </option>
              ))}
            </select>

            <select
              aria-label="Filter by category"
              value={categoryFilter}
              onChange={(e) => setCategoryFilter(e.target.value)}
              className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium"
            >
              <option value="">All Categories</option>
              {COMPLAINT_CATEGORIES.map((cat) => (
                <option key={cat} value={cat}>
                  {cat}
                </option>
              ))}
            </select>

            <select
              aria-label="Filter by assigned staff"
              value={staffFilter}
              onChange={(e) => setStaffFilter(e.target.value)}
              className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium"
            >
              <option value="">All Staff Assignments</option>
              {staffMembers.map((st) => (
                <option key={st.id} value={st.id}>
                  {st.full_name}
                </option>
              ))}
            </select>
          </search>

          {/* Complaints Table */}
          <div className="rounded-2xl border border-slate-200 bg-white shadow-sm">
            {loading ? (
              <div className="p-8 text-center text-sm text-slate-500">Loading complaints...</div>
            ) : complaints.length === 0 ? (
              <div className="p-10 text-center text-sm text-slate-500">
                No complaints match the selected filters.
              </div>
            ) : (
              <div tabIndex={0} role="region" aria-labelledby="adm-cmp-cap" className="table-wrapper max-h-[65vh]">
                <table className="w-full border-collapse text-left text-sm">
                  <caption id="adm-cmp-cap" className="visually-hidden">
                    Student complaints register
                  </caption>
                  <thead className="bg-slate-50 text-xs font-semibold text-slate-600 uppercase">
                    <tr>
                      <th scope="col" className="px-4 py-3">Complaint ID</th>
                      <th scope="col" className="px-4 py-3">Student</th>
                      <th scope="col" className="px-4 py-3">Category &amp; Subject</th>
                      <th scope="col" className="px-4 py-3">Related Order</th>
                      <th scope="col" className="px-4 py-3">Assigned Staff</th>
                      <th scope="col" className="px-4 py-3">Date</th>
                      <th scope="col" className="px-4 py-3">Status</th>
                      <th scope="col" className="px-4 py-3 text-right">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {complaints.map((c) => (
                      <tr key={c.id} className="hover:bg-slate-50/70">
                        <td className="px-4 py-3 font-mono text-xs font-bold text-slate-900">
                          {c.complaint_code}
                        </td>
                        <td className="px-4 py-3 text-xs">
                          <p className="font-bold text-slate-800">{c.student_name}</p>
                          <p className="text-slate-500">{c.student_roll_number || c.student_email}</p>
                        </td>
                        <td className="px-4 py-3 text-xs">
                          <span className="inline-block rounded bg-slate-100 px-2 py-0.5 font-semibold text-slate-700">
                            {c.category}
                          </span>
                          <p className="mt-1 max-w-xs truncate font-semibold text-slate-900">{c.subject}</p>
                        </td>
                        <td className="px-4 py-3 font-mono text-xs text-slate-700">
                          {c.order_number || '—'}
                        </td>
                        <td className="px-4 py-3 text-xs text-slate-700">
                          {c.assigned_staff_name || <span className="text-slate-400">Unassigned</span>}
                        </td>
                        <td className="px-4 py-3 text-xs text-slate-500">
                          {new Date(c.created_at).toLocaleDateString()}
                        </td>
                        <td className="px-4 py-3">
                          <ComplaintStatusBadge status={c.status} />
                        </td>
                        <td className="px-4 py-3 text-right">
                          <button
                            type="button"
                            onClick={() => openManageDialog(c)}
                            className="inline-flex items-center gap-1 rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-bold text-slate-800 hover:bg-teal-50 hover:text-teal-800"
                          >
                            <Eye className="h-3.5 w-3.5" aria-hidden="true" />
                            Manage
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </>
      ) : (
        /* GENERAL FEEDBACK OVERVIEW */
        <div className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-3">
            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <p className="text-xs font-semibold text-slate-500 uppercase">Average Overall Rating</p>
              <p className="mt-2 text-2xl font-extrabold text-amber-600">
                {analytics?.average_overall_rating ?? 0} / 5
              </p>
            </div>
            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <p className="text-xs font-semibold text-slate-500 uppercase">Average Food Quality</p>
              <p className="mt-2 text-2xl font-extrabold text-teal-700">
                {analytics?.average_food_quality_rating ?? 0} / 5
              </p>
            </div>
            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <p className="text-xs font-semibold text-slate-500 uppercase">Average Service Speed</p>
              <p className="mt-2 text-2xl font-extrabold text-indigo-700">
                {analytics?.average_service_speed_rating ?? 0} / 5
              </p>
            </div>
          </div>

          <div className="grid gap-4 md:grid-cols-2">
            {feedbacks.length === 0 ? (
              <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-10 text-center text-sm text-slate-500 md:col-span-2">
                No general student feedback submitted yet.
              </div>
            ) : (
              feedbacks.map((fb) => (
                <article key={fb.id} className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
                  <div className="flex items-center justify-between gap-2">
                    <div>
                      <p className="font-bold text-slate-900">{fb.student_name}</p>
                      <p className="text-xs text-slate-500">
                        {fb.category} {fb.order_number ? `• ${fb.order_number}` : ''}
                      </p>
                    </div>
                    <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-3 py-1 text-xs font-extrabold text-amber-800">
                      <Star className="h-3.5 w-3.5 fill-amber-400 text-amber-500" aria-hidden="true" />
                      {fb.overall_rating}/5
                    </span>
                  </div>
                  <div className="mt-2 flex gap-4 text-xs text-slate-600">
                    <span>Food Quality: {fb.food_quality_rating}/5</span>
                    <span>Service Speed: {fb.service_speed_rating}/5</span>
                  </div>
                  {fb.comment && <p className="mt-2 text-sm text-slate-700">{fb.comment}</p>}
                  <p className="mt-2 text-[11px] text-slate-400">{new Date(fb.created_at).toLocaleString()}</p>
                </article>
              ))
            )}
          </div>
        </div>
      )}

      {/* Admin Manage Complaint Dialog */}
      <NativeDialog
        open={Boolean(activeComplaint)}
        onClose={() => setActiveComplaint(null)}
        wide
        title={activeComplaint ? `Manage Complaint — ${activeComplaint.complaint_code}` : 'Manage Complaint'}
      >
        {activeComplaint && (
          <div className="space-y-6">
            <form onSubmit={handleSaveManage} className="space-y-4 rounded-2xl border border-teal-200 bg-teal-50/40 p-4">
              <h2 className="text-sm font-bold text-slate-900">Admin Resolution &amp; Assignment Controls</h2>
              <div className="grid gap-3 sm:grid-cols-2">
                <div>
                  <label htmlFor="adm-cmp-st" className="mb-1 block text-xs font-semibold text-slate-700">
                    Complaint Status
                  </label>
                  <select
                    id="adm-cmp-st"
                    value={manageStatus}
                    onChange={(e) => setManageStatus(e.target.value)}
                    className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm font-semibold"
                  >
                    {COMPLAINT_STATUSES.map((st) => (
                      <option key={st} value={st}>
                        {st}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label htmlFor="adm-cmp-staff" className="mb-1 block text-xs font-semibold text-slate-700">
                    Assign to Staff Member
                  </label>
                  <select
                    id="adm-cmp-staff"
                    value={manageStaffId}
                    onChange={(e) => setManageStaffId(e.target.value)}
                    className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm"
                  >
                    <option value="">Unassigned</option>
                    {staffMembers.map((st) => (
                      <option key={st.id} value={st.id}>
                        {st.full_name} ({st.staff_profile?.counter_name || st.email})
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div>
                <label htmlFor="adm-cmp-resp" className="mb-1 block text-xs font-semibold text-slate-700">
                  Admin Response (Visible to Student)
                </label>
                <textarea
                  id="adm-cmp-resp"
                  rows={2}
                  value={adminResponse}
                  onChange={(e) => setAdminResponse(e.target.value)}
                  placeholder="Write an official response explaining action taken..."
                  className="w-full rounded-xl border border-slate-300 bg-white p-2.5 text-sm"
                />
              </div>

              <div>
                <label htmlFor="adm-cmp-res" className="mb-1 block text-xs font-semibold text-slate-700">
                  Resolution Details / Notes
                </label>
                <textarea
                  id="adm-cmp-res"
                  rows={2}
                  value={resolutionNotes}
                  onChange={(e) => setResolutionNotes(e.target.value)}
                  placeholder="Document final resolution, replacement, or preventive action..."
                  className="w-full rounded-xl border border-slate-300 bg-white p-2.5 text-sm"
                />
              </div>

              <div className="flex justify-end">
                <button
                  type="submit"
                  disabled={savingManage}
                  className="rounded-xl bg-teal-600 px-5 py-2 text-xs font-bold text-white hover:bg-teal-700 disabled:opacity-60"
                >
                  {savingManage ? 'Saving...' : 'Save Status & Assignment'}
                </button>
              </div>
            </form>

            <ComplaintDetailThread
              complaint={activeComplaint}
              onSendMessage={handleSendAdminMessage}
              sendingMessage={sendingMsg}
              replyPlaceholder="Send a direct follow-up reply to the student..."
            />
          </div>
        )}
      </NativeDialog>
    </div>
  );
}
