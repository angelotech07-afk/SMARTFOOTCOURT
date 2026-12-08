import { useCallback, useEffect, useState } from 'react';
import { AlertCircle, Eye, RefreshCw } from 'lucide-react';
import { api } from '../../services/api';
import { useToast } from '../../context/ToastContext';
import NativeDialog from '../../components/NativeDialog';
import { ComplaintDetailThread, ComplaintStatusBadge } from '../../components/ComplaintBadge';

export default function StaffComplaintsPage() {
  const { showToast } = useToast();
  const [complaints, setComplaints] = useState([]);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState('');
  const [selected, setSelected] = useState(null);
  const [newStatus, setNewStatus] = useState('IN_PROGRESS');
  const [resNotes, setResNotes] = useState('');
  const [saving, setSaving] = useState(false);
  const [sendingMsg, setSendingMsg] = useState(false);

  const loadAssigned = useCallback(async () => {
    setLoading(true);
    setErrorMsg('');
    try {
      const list = await api.get('/api/complaints/assigned');
      setComplaints(list);
    } catch (err) {
      setErrorMsg(err.message || 'Failed to load assigned complaints.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAssigned();
  }, [loadAssigned]);

  const openDetail = (c) => {
    setSelected(c);
    setNewStatus(c.status === 'RESOLVED' ? 'RESOLVED' : 'IN_PROGRESS');
    setResNotes(c.resolution_notes || '');
  };

  const handleStaffUpdate = async (e) => {
    e.preventDefault();
    if (!selected) return;
    setSaving(true);
    try {
      const updated = await api.patch(`/api/complaints/${selected.id}/staff-update`, {
        status: newStatus,
        resolution_notes: resNotes,
      });
      setSelected(updated);
      showToast(`Complaint ${updated.complaint_code} updated to ${updated.status}.`, { type: 'success' });
      await loadAssigned();
    } catch (err) {
      showToast(err.message, { type: 'error' });
    } finally {
      setSaving(false);
    }
  };

  const handleStaffReply = async (complaintId, msgText) => {
    setSendingMsg(true);
    try {
      const updated = await api.post(`/api/complaints/${complaintId}/messages`, { message: msgText });
      setSelected(updated);
      setComplaints((prev) => prev.map((c) => (c.id === updated.id ? updated : c)));
      showToast('Reply sent.', { type: 'success' });
      return true;
    } catch (err) {
      showToast(err.message, { type: 'error' });
      return false;
    } finally {
      setSendingMsg(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Assigned Complaints</h1>
          <p className="text-sm text-slate-500">
            Complaints specifically assigned to you by canteen administration.
          </p>
        </div>
        <button
          type="button"
          onClick={loadAssigned}
          className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
        >
          <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
          Refresh
        </button>
      </div>

      {errorMsg && (
        <div role="alert" className="flex items-center gap-2 rounded-2xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-900">
          <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
          {errorMsg}
        </div>
      )}

      {loading ? (
        <div className="h-44 animate-pulse rounded-2xl bg-slate-200" />
      ) : complaints.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-12 text-center text-sm text-slate-500">
          No complaints are currently assigned to you.
        </div>
      ) : (
        <div className="space-y-3">
          {complaints.map((c) => (
            <article key={c.id} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="rounded-lg bg-slate-900 px-2.5 py-0.5 font-mono text-xs font-bold text-white">
                      {c.complaint_code}
                    </span>
                    <span className="rounded-lg bg-slate-100 px-2 py-0.5 text-xs font-semibold text-slate-700">
                      {c.category}
                    </span>
                    {c.order_number && (
                      <span className="rounded-lg bg-amber-50 px-2 py-0.5 font-mono text-xs font-semibold text-amber-800">
                        Order: {c.order_number}
                      </span>
                    )}
                  </div>
                  <h2 className="mt-2 text-base font-bold text-slate-900">{c.subject}</h2>
                  <p className="mt-1 text-xs text-slate-600">
                    Student: <strong>{c.student_name}</strong> • Submitted {new Date(c.created_at).toLocaleString()}
                  </p>
                </div>

                <div className="flex items-center gap-3">
                  <ComplaintStatusBadge status={c.status} />
                  <button
                    type="button"
                    onClick={() => openDetail(c)}
                    className="inline-flex items-center gap-1.5 rounded-xl bg-slate-900 px-3.5 py-2 text-xs font-bold text-white hover:bg-slate-800"
                  >
                    <Eye className="h-3.5 w-3.5" aria-hidden="true" />
                    Inspect &amp; Resolve
                  </button>
                </div>
              </div>
            </article>
          ))}
        </div>
      )}

      <NativeDialog
        open={Boolean(selected)}
        onClose={() => setSelected(null)}
        wide
        title={selected ? `Assigned Complaint — ${selected.complaint_code}` : 'Assigned Complaint'}
      >
        {selected && (
          <div className="space-y-6">
            <form onSubmit={handleStaffUpdate} className="space-y-3 rounded-2xl border border-amber-200 bg-amber-50/50 p-4">
              <h2 className="text-sm font-bold text-slate-900">Update Resolution Status</h2>
              <div className="grid gap-3 sm:grid-cols-2">
                <div>
                  <label htmlFor="stf-cmp-st" className="mb-1 block text-xs font-semibold text-slate-700">
                    Work Status
                  </label>
                  <select
                    id="stf-cmp-st"
                    value={newStatus}
                    onChange={(e) => setNewStatus(e.target.value)}
                    className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm font-semibold"
                  >
                    <option value="IN_PROGRESS">IN_PROGRESS</option>
                    <option value="RESOLVED">RESOLVED</option>
                  </select>
                </div>
                <div className="flex items-end justify-end">
                  <button
                    type="submit"
                    disabled={saving}
                    className="rounded-xl bg-amber-500 px-5 py-2 text-xs font-bold text-slate-950 hover:bg-amber-400 disabled:opacity-60"
                  >
                    {saving ? 'Updating...' : 'Save Work Update'}
                  </button>
                </div>
              </div>
              <div>
                <label htmlFor="stf-cmp-notes" className="mb-1 block text-xs font-semibold text-slate-700">
                  Resolution Notes
                </label>
                <textarea
                  id="stf-cmp-notes"
                  rows={2}
                  value={resNotes}
                  onChange={(e) => setResNotes(e.target.value)}
                  placeholder="Describe action taken at the counter/kitchen..."
                  className="w-full rounded-xl border border-slate-300 bg-white p-2.5 text-sm"
                />
              </div>
            </form>

            <ComplaintDetailThread
              complaint={selected}
              onSendMessage={handleStaffReply}
              sendingMessage={sendingMsg}
              replyPlaceholder="Write a follow-up update to the student..."
            />
          </div>
        )}
      </NativeDialog>
    </div>
  );
}
