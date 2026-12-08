import { useCallback, useEffect, useId, useRef, useState } from 'react';
import {
  AlertCircle,
  Bell,
  CheckCheck,
  CheckCircle2,
  Eye,
  FilePlus2,
  MessageSquareText,
  Search,
  Star,
  Trash2,
  Upload,
} from 'lucide-react';
import { api, resolveMediaUrl } from '../../services/api';
import { useToast } from '../../context/ToastContext';
import NativeDialog from '../../components/NativeDialog';
import {
  COMPLAINT_CATEGORIES,
  COMPLAINT_STATUSES,
  ComplaintDetailThread,
  ComplaintStatusBadge,
} from '../../components/ComplaintBadge';

const FEEDBACK_CATEGORIES = [
  'General Experience',
  'Food Taste & Quality',
  'Service Speed',
  'Cleanliness & Hygiene',
  'Staff Friendliness',
  'Menu Variety',
];

function RatingRadioGroup({ legend, name, value, onChange }) {
  const baseId = useId();
  return (
    <fieldset className="rounded-xl border border-slate-200 bg-slate-50/70 p-3.5">
      <legend className="px-1 text-xs font-bold text-slate-800">{legend}</legend>
      <div className="mt-2 flex flex-wrap gap-3">
        {[1, 2, 3, 4, 5].map((num) => {
          const rid = `${baseId}-${num}`;
          return (
            <div key={num} className="inline-flex items-center gap-1.5">
              <input
                id={rid}
                type="radio"
                name={name}
                value={num}
                checked={value === num}
                onChange={() => onChange(num)}
                className="h-4 w-4 accent-teal-600"
              />
              <label htmlFor={rid} className="inline-flex cursor-pointer items-center gap-1 text-xs font-semibold text-slate-700">
                <span>{num}</span>
                <Star
                  className={`h-3.5 w-3.5 ${num <= value ? 'fill-amber-400 text-amber-500' : 'text-slate-300'}`}
                  aria-hidden="true"
                />
              </label>
            </div>
          );
        })}
      </div>
    </fieldset>
  );
}

export default function StudentComplaintsPage({ orders = [], onNotificationCountChange }) {
  const { showToast } = useToast();
  const [activeTab, setActiveTab] = useState('complaints'); // complaints | submit | feedback

  // Complaints & Notifications state
  const [complaints, setComplaints] = useState([]);
  const [loadingComplaints, setLoadingComplaints] = useState(true);
  const [errorMsg, setErrorMsg] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [categoryFilter, setCategoryFilter] = useState('');
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedComplaint, setSelectedComplaint] = useState(null);
  const [sendingMsg, setSendingMsg] = useState(false);

  const [notifications, setNotifications] = useState([]);
  const [unreadCount, setUnreadCount] = useState(0);

  // Complaint Submission form
  const formRef = useRef(null);
  const [category, setCategory] = useState(COMPLAINT_CATEGORIES[0]);
  const [orderId, setOrderId] = useState('');
  const [subject, setSubject] = useState('');
  const [description, setDescription] = useState('');
  const [attachmentUrl, setAttachmentUrl] = useState('');
  const [uploadingImg, setUploadingImg] = useState(false);
  const [submittingComplaint, setSubmittingComplaint] = useState(false);
  const [lastCreatedComplaint, setLastCreatedComplaint] = useState(null);

  // General Feedback form + list
  const [feedbacks, setFeedbacks] = useState([]);
  const [loadingFeedbacks, setLoadingFeedbacks] = useState(true);
  const [fbCategory, setFbCategory] = useState(FEEDBACK_CATEGORIES[0]);
  const [fbOrderId, setFbOrderId] = useState('');
  const [overallRating, setOverallRating] = useState(5);
  const [foodRating, setFoodRating] = useState(5);
  const [speedRating, setSpeedRating] = useState(5);
  const [fbComment, setFbComment] = useState('');
  const [submittingFeedback, setSubmittingFeedback] = useState(false);

  const loadData = useCallback(async () => {
    setLoadingComplaints(true);
    setLoadingFeedbacks(true);
    setErrorMsg('');
    try {
      const params = new URLSearchParams();
      if (statusFilter) params.set('status', statusFilter);
      if (categoryFilter) params.set('category', categoryFilter);

      const [compList, notifRes, fbList] = await Promise.all([
        api.get(`/api/complaints/my?${params.toString()}`),
        api.get('/api/notifications/my'),
        api.get('/api/feedback/my'),
      ]);
      setComplaints(compList);
      setNotifications(notifRes.items || []);
      setUnreadCount(notifRes.unread_count || 0);
      onNotificationCountChange?.(notifRes.unread_count || 0);
      setFeedbacks(fbList);
    } catch (err) {
      setErrorMsg(err.message || 'Failed to load complaints and feedback.');
    } finally {
      setLoadingComplaints(false);
      setLoadingFeedbacks(false);
    }
  }, [statusFilter, categoryFilter, onNotificationCountChange]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleMarkAllRead = async () => {
    try {
      await api.post('/api/notifications/read-all', {});
      setNotifications((prev) => prev.map((n) => ({ ...n, is_read: true })));
      setUnreadCount(0);
      onNotificationCountChange?.(0);
    } catch (err) {
      showToast(err.message, { type: 'error' });
    }
  };

  const handleAttachmentUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const allowed = ['image/jpeg', 'image/png', 'image/webp'];
    if (!allowed.includes(file.type)) {
      showToast('Only JPG, PNG, and WEBP image attachments are allowed.', { type: 'error', title: 'Invalid File Type' });
      e.target.value = '';
      return;
    }
    if (file.size > 5 * 1024 * 1024) {
      showToast('Image attachment must be 5 MB or smaller.', { type: 'error', title: 'File Too Large' });
      e.target.value = '';
      return;
    }

    setUploadingImg(true);
    try {
      const fd = new FormData();
      fd.append('file', file);
      const res = await api.upload('/api/complaints/upload-attachment', fd);
      setAttachmentUrl(res.attachment_url);
      showToast('Image attached successfully.', { type: 'success' });
    } catch (err) {
      showToast(err.message, { type: 'error', title: 'Upload Failed' });
    } finally {
      setUploadingImg(false);
    }
  };

  const handleComplaintSubmit = async (e) => {
    e.preventDefault();
    const formEl = formRef.current;
    if (formEl && !formEl.checkValidity()) {
      const firstBad = formEl.querySelector(':invalid');
      firstBad?.focus();
      formEl.reportValidity();
      return;
    }

    setSubmittingComplaint(true);
    try {
      const created = await api.post('/api/complaints', {
        category,
        order_id: orderId ? Number(orderId) : null,
        subject: subject.trim(),
        description: description.trim(),
        attachment_url: attachmentUrl || null,
      });
      setLastCreatedComplaint(created);
      setSubject('');
      setDescription('');
      setOrderId('');
      setAttachmentUrl('');
      showToast(`Complaint ${created.complaint_code} submitted successfully.`, {
        type: 'success',
        title: 'Complaint Logged',
      });
      await loadData();
    } catch (err) {
      showToast(err.message, { type: 'error', title: 'Submission Failed' });
    } finally {
      setSubmittingComplaint(false);
    }
  };

  const handleSendFollowUp = async (complaintId, text) => {
    setSendingMsg(true);
    try {
      const updated = await api.post(`/api/complaints/${complaintId}/messages`, { message: text });
      setSelectedComplaint(updated);
      setComplaints((prev) => prev.map((c) => (c.id === updated.id ? updated : c)));
      showToast('Follow-up message sent.', { type: 'success' });
      return true;
    } catch (err) {
      showToast(err.message, { type: 'error' });
      return false;
    } finally {
      setSendingMsg(false);
    }
  };

  const handleFeedbackSubmit = async (e) => {
    e.preventDefault();
    setSubmittingFeedback(true);
    try {
      await api.post('/api/feedback', {
        order_id: fbOrderId ? Number(fbOrderId) : null,
        category: fbCategory,
        overall_rating: overallRating,
        food_quality_rating: foodRating,
        service_speed_rating: speedRating,
        comment: fbComment.trim() || null,
      });
      setFbComment('');
      setFbOrderId('');
      showToast('Thank you! Your SmartFoodCourt feedback has been recorded.', {
        type: 'success',
        title: 'Feedback Submitted',
      });
      await loadData();
    } catch (err) {
      showToast(err.message, { type: 'error', title: 'Feedback Error' });
    } finally {
      setSubmittingFeedback(false);
    }
  };

  const filteredComplaints = complaints.filter((c) => {
    if (!searchQuery.trim()) return true;
    const q = searchQuery.toLowerCase();
    return (
      c.complaint_code.toLowerCase().includes(q) ||
      c.subject.toLowerCase().includes(q) ||
      c.category.toLowerCase().includes(q) ||
      (c.order_number || '').toLowerCase().includes(q)
    );
  });

  const unreadNotifications = notifications.filter((n) => !n.is_read);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Complaints &amp; Feedback</h1>
          <p className="text-sm text-slate-500">
            Raise order or hygiene issues with tracking IDs, chat with support, or rate your food court experience.
          </p>
        </div>

        <div className="inline-flex rounded-xl border border-slate-200 bg-white p-1 shadow-xs" role="group" aria-label="Complaints and feedback sections">
          <button
            type="button"
            aria-pressed={activeTab === 'complaints'}
            onClick={() => setActiveTab('complaints')}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-bold transition ${
              activeTab === 'complaints' ? 'bg-slate-900 text-white' : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <MessageSquareText className="h-3.5 w-3.5" aria-hidden="true" />
            My Complaints ({complaints.length})
          </button>
          <button
            type="button"
            aria-pressed={activeTab === 'submit'}
            onClick={() => setActiveTab('submit')}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-bold transition ${
              activeTab === 'submit' ? 'bg-teal-600 text-white' : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <FilePlus2 className="h-3.5 w-3.5" aria-hidden="true" />
            New Complaint
          </button>
          <button
            type="button"
            aria-pressed={activeTab === 'feedback'}
            onClick={() => setActiveTab('feedback')}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-bold transition ${
              activeTab === 'feedback' ? 'bg-amber-500 text-slate-950' : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <Star className="h-3.5 w-3.5" aria-hidden="true" />
            General Feedback
          </button>
        </div>
      </div>

      {/* Unread Complaint Notifications Banner */}
      {unreadCount > 0 && (
        <section className="rounded-2xl border border-teal-200 bg-teal-50/80 p-4 shadow-xs">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="inline-flex items-center gap-2 text-sm font-bold text-teal-900">
              <Bell className="h-4 w-4 text-teal-700" aria-hidden="true" />
              {unreadCount} New Complaint Update{unreadCount === 1 ? '' : 's'}
            </p>
            <button
              type="button"
              onClick={handleMarkAllRead}
              className="inline-flex items-center gap-1 rounded-lg bg-white px-3 py-1 text-xs font-semibold text-teal-800 shadow-xs hover:bg-teal-100"
            >
              <CheckCheck className="h-3.5 w-3.5" aria-hidden="true" />
              Mark all read
            </button>
          </div>
          <ul className="mt-2 space-y-1 text-xs text-teal-900">
            {unreadNotifications.slice(0, 3).map((n) => (
              <li key={n.id} className="flex flex-wrap justify-between gap-2">
                <span>
                  <strong>{n.title}:</strong> {n.message}
                </span>
                <span className="text-teal-700">{new Date(n.created_at).toLocaleString()}</span>
              </li>
            ))}
          </ul>
        </section>
      )}

      {errorMsg && (
        <div role="alert" className="flex items-center justify-between rounded-2xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-900">
          <span className="inline-flex items-center gap-2">
            <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
            {errorMsg}
          </span>
          <button
            type="button"
            onClick={loadData}
            className="rounded-xl bg-rose-600 px-3 py-1.5 text-xs font-bold text-white"
          >
            Retry
          </button>
        </div>
      )}

      {/* TAB 1: MY COMPLAINTS */}
      {activeTab === 'complaints' && (
        <div className="space-y-4">
          <search className="grid gap-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm sm:grid-cols-3">
            <div className="relative">
              <label htmlFor="stu-cmp-search" className="visually-hidden">Search complaints</label>
              <Search className="pointer-events-none absolute top-3 left-3 h-4 w-4 text-slate-400" aria-hidden="true" />
              <input
                id="stu-cmp-search"
                type="search"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search ID, subject, order..."
                className="w-full rounded-xl border border-slate-300 py-2 pr-3 pl-9 text-sm"
              />
            </div>

            <div>
              <label htmlFor="stu-cmp-status" className="visually-hidden">Filter by status</label>
              <select
                id="stu-cmp-status"
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
                className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm"
              >
                <option value="">All Statuses</option>
                {COMPLAINT_STATUSES.map((st) => (
                  <option key={st} value={st}>
                    {st.replaceAll('_', ' ')}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label htmlFor="stu-cmp-cat" className="visually-hidden">Filter by category</label>
              <select
                id="stu-cmp-cat"
                value={categoryFilter}
                onChange={(e) => setCategoryFilter(e.target.value)}
                className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm"
              >
                <option value="">All Categories</option>
                {COMPLAINT_CATEGORIES.map((cat) => (
                  <option key={cat} value={cat}>
                    {cat}
                  </option>
                ))}
              </select>
            </div>
          </search>

          {loadingComplaints ? (
            <div className="space-y-3">
              {[1, 2, 3].map((n) => (
                <div key={n} className="h-32 animate-pulse rounded-2xl bg-slate-200" />
              ))}
            </div>
          ) : filteredComplaints.length === 0 ? (
            <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-12 text-center">
              <p className="text-base font-bold text-slate-800">No complaints found</p>
              <p className="mt-1 text-sm text-slate-500">
                Everything running smoothly? If you ever face an issue, you can file a complaint anytime.
              </p>
              <button
                type="button"
                onClick={() => setActiveTab('submit')}
                className="mt-4 inline-flex items-center gap-1.5 rounded-xl bg-teal-600 px-4 py-2 text-xs font-bold text-white hover:bg-teal-700"
              >
                <FilePlus2 className="h-4 w-4" aria-hidden="true" />
                Submit a Complaint
              </button>
            </div>
          ) : (
            <div className="space-y-3">
              {filteredComplaints.map((c) => (
                <article key={c.id} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="rounded-lg bg-slate-900 px-2.5 py-0.5 font-mono text-xs font-bold text-white">
                          {c.complaint_code}
                        </span>
                        <span className="rounded-lg bg-slate-100 px-2.5 py-0.5 text-xs font-semibold text-slate-700">
                          {c.category}
                        </span>
                        {c.order_number && (
                          <span className="rounded-lg bg-teal-50 px-2.5 py-0.5 font-mono text-xs font-semibold text-teal-800">
                            Order: {c.order_number}
                          </span>
                        )}
                      </div>
                      <h2 className="mt-2 text-base font-bold text-slate-900">{c.subject}</h2>
                      <p className="mt-1 line-clamp-2 text-sm text-slate-600">{c.description}</p>
                    </div>

                    <div className="flex flex-col items-end gap-2">
                      <ComplaintStatusBadge status={c.status} />
                      <span className="text-xs text-slate-400">
                        Submitted {new Date(c.created_at).toLocaleString()}
                      </span>
                    </div>
                  </div>

                  {(c.admin_response || c.resolution_notes) && (
                    <div className="mt-3 grid gap-2 rounded-xl border border-teal-100 bg-teal-50/50 p-3 text-xs sm:grid-cols-2">
                      {c.admin_response && (
                        <div>
                          <span className="font-bold text-teal-800">Admin Response: </span>
                          <span className="text-slate-700">{c.admin_response}</span>
                        </div>
                      )}
                      {c.resolution_notes && (
                        <div>
                          <span className="font-bold text-emerald-800">Resolution Notes: </span>
                          <span className="text-slate-700">{c.resolution_notes}</span>
                        </div>
                      )}
                    </div>
                  )}

                  <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-3">
                    <div className="flex items-center gap-3 text-xs text-slate-500">
                      <span>{c.messages?.length || 0} follow-up message(s)</span>
                      {c.assigned_staff_name && <span>Assigned to {c.assigned_staff_name}</span>}
                      {c.attachment_url && <span>Image attached</span>}
                    </div>
                    <button
                      type="button"
                      onClick={() => setSelectedComplaint(c)}
                      className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2 text-xs font-bold text-slate-800 hover:bg-teal-50 hover:text-teal-800"
                    >
                      <Eye className="h-3.5 w-3.5" aria-hidden="true" />
                      Details &amp; Follow-Up
                    </button>
                  </div>
                </article>
              ))}
            </div>
          )}
        </div>
      )}

      {/* TAB 2: SUBMIT COMPLAINT */}
      {activeTab === 'submit' && (
        <div className="mx-auto max-w-3xl space-y-5">
          {lastCreatedComplaint && (
            <div role="status" className="rounded-2xl border border-emerald-200 bg-emerald-50 p-5 text-emerald-950 shadow-sm">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-2.5">
                  <CheckCircle2 className="h-5 w-5 text-emerald-600" aria-hidden="true" />
                  <div>
                    <p className="font-bold">Complaint Submitted Successfully</p>
                    <p className="text-xs text-emerald-800">
                      Your unique complaint ID is{' '}
                      <span className="rounded bg-white px-2 py-0.5 font-mono font-extrabold text-slate-900">
                        {lastCreatedComplaint.complaint_code}
                      </span>
                    </p>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => {
                    setSelectedComplaint(lastCreatedComplaint);
                    setActiveTab('complaints');
                  }}
                  className="rounded-xl bg-emerald-700 px-3.5 py-2 text-xs font-bold text-white hover:bg-emerald-800"
                >
                  Track Complaint
                </button>
              </div>
            </div>
          )}

          <form
            ref={formRef}
            onSubmit={handleComplaintSubmit}
            aria-labelledby="cmp-form-heading"
            className="space-y-5 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm"
          >
            <h2 id="cmp-form-heading" className="text-lg font-bold text-slate-900">
              Submit a New Complaint
            </h2>

            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label htmlFor="cmp-category" className="mb-1 block text-xs font-bold text-slate-700">
                  Complaint Category <span aria-hidden="true" className="text-rose-600">*</span>
                </label>
                <select
                  id="cmp-category"
                  name="category"
                  required
                  value={category}
                  onChange={(e) => setCategory(e.target.value)}
                  className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-sm text-slate-900"
                >
                  {COMPLAINT_CATEGORIES.map((cat) => (
                    <option key={cat} value={cat}>
                      {cat}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label htmlFor="cmp-order" className="mb-1 block text-xs font-bold text-slate-700">
                  Related Order (Optional)
                </label>
                <select
                  id="cmp-order"
                  name="order_id"
                  value={orderId}
                  onChange={(e) => setOrderId(e.target.value)}
                  className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 text-sm text-slate-900"
                >
                  <option value="">No specific order / General</option>
                  {orders.map((o) => (
                    <option key={o.id} value={o.id}>
                      {o.order_number} — ₹{Number(o.total_amount).toFixed(2)} ({o.status})
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div>
              <label htmlFor="cmp-subject" className="mb-1 block text-xs font-bold text-slate-700">
                Complaint Subject <span aria-hidden="true" className="text-rose-600">*</span>
              </label>
              <span id="cmp-subject-hint" className="mb-1 block text-xs text-slate-500">
                Brief summary (4–200 characters).
              </span>
              <input
                id="cmp-subject"
                name="subject"
                type="text"
                required
                minLength={4}
                maxLength={200}
                aria-describedby="cmp-subject-hint"
                value={subject}
                onChange={(e) => setSubject(e.target.value)}
                placeholder="e.g., Cold Masala Dosa served or missing Filter Coffee"
                className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm text-slate-900"
              />
              <span className="field-error-msg">Error: Subject must be at least 4 characters.</span>
            </div>

            <div>
              <label htmlFor="cmp-desc" className="mb-1 block text-xs font-bold text-slate-700">
                Detailed Description <span aria-hidden="true" className="text-rose-600">*</span>
              </label>
              <span id="cmp-desc-hint" className="mb-1 block text-xs text-slate-500">
                Describe what happened, counter/time details, and expected resolution (minimum 10 characters).
              </span>
              <textarea
                id="cmp-desc"
                name="description"
                rows={4}
                required
                minLength={10}
                maxLength={3000}
                aria-describedby="cmp-desc-hint"
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="Share clear details so canteen management can resolve this quickly..."
                className="w-full rounded-xl border border-slate-300 p-3.5 text-sm text-slate-900"
              />
              <span className="field-error-msg">Error: Description must be at least 10 characters.</span>
            </div>

            <div>
              <label htmlFor="cmp-attachment" className="mb-1 block text-xs font-bold text-slate-700">
                Image Attachment (Optional)
              </label>
              <span id="cmp-att-hint" className="mb-2 block text-xs text-slate-500">
                Accepted formats: JPG, PNG, or WEBP up to 5 MB.
              </span>
              <div className="flex flex-wrap items-center gap-3">
                <label className="inline-flex min-h-11 cursor-pointer items-center gap-2 rounded-xl border border-slate-300 bg-slate-50 px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-100">
                  <Upload className="h-4 w-4" aria-hidden="true" />
                  {uploadingImg ? 'Uploading...' : 'Upload Photo Proof'}
                  <input
                    id="cmp-attachment"
                    type="file"
                    accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp"
                    aria-describedby="cmp-att-hint"
                    onChange={handleAttachmentUpload}
                    className="visually-hidden"
                  />
                </label>

                {attachmentUrl && (
                  <div className="flex items-center gap-2 rounded-xl border border-slate-200 bg-slate-50 p-1.5">
                    <img
                      src={resolveMediaUrl(attachmentUrl)}
                      alt="Complaint attachment preview"
                      className="h-12 w-16 rounded-lg object-cover"
                    />
                    <button
                      type="button"
                      onClick={() => setAttachmentUrl('')}
                      aria-label="Remove attachment"
                      className="rounded-lg p-1.5 text-rose-600 hover:bg-rose-50"
                    >
                      <Trash2 className="h-4 w-4" aria-hidden="true" />
                    </button>
                  </div>
                )}
              </div>
            </div>

            <div className="flex justify-end border-t border-slate-100 pt-4">
              <button
                type="submit"
                disabled={submittingComplaint || uploadingImg}
                className="rounded-xl bg-teal-600 px-6 py-3 text-sm font-bold text-white shadow-sm hover:bg-teal-700 disabled:opacity-60"
              >
                {submittingComplaint ? 'Submitting Complaint...' : 'Submit Complaint'}
              </button>
            </div>
          </form>
        </div>
      )}

      {/* TAB 3: GENERAL FEEDBACK & RATINGS */}
      {activeTab === 'feedback' && (
        <div className="grid gap-6 lg:grid-cols-5">
          <form
            onSubmit={handleFeedbackSubmit}
            aria-labelledby="fb-form-heading"
            className="space-y-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm lg:col-span-3"
          >
            <h2 id="fb-form-heading" className="text-lg font-bold text-slate-900">
              Share General Feedback &amp; Ratings
            </h2>
            <p className="text-xs text-slate-500">
              General feedback helps improve menu quality and counter efficiency separately from formal complaints.
            </p>

            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label htmlFor="fb-cat" className="mb-1 block text-xs font-bold text-slate-700">
                  Feedback Focus
                </label>
                <select
                  id="fb-cat"
                  name="category"
                  value={fbCategory}
                  onChange={(e) => setFbCategory(e.target.value)}
                  className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm"
                >
                  {FEEDBACK_CATEGORIES.map((fc) => (
                    <option key={fc} value={fc}>
                      {fc}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label htmlFor="fb-order" className="mb-1 block text-xs font-bold text-slate-700">
                  Related Order (Optional)
                </label>
                <select
                  id="fb-order"
                  name="order_id"
                  value={fbOrderId}
                  onChange={(e) => setFbOrderId(e.target.value)}
                  className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm"
                >
                  <option value="">General Visit</option>
                  {orders.map((o) => (
                    <option key={o.id} value={o.id}>
                      {o.order_number} (₹{Number(o.total_amount).toFixed(2)})
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <RatingRadioGroup
              legend="Overall Food Court Experience Rating (1 = Poor, 5 = Excellent)"
              name="overall_rating"
              value={overallRating}
              onChange={setOverallRating}
            />
            <RatingRadioGroup
              legend="Food Taste & Freshness Rating"
              name="food_quality_rating"
              value={foodRating}
              onChange={setFoodRating}
            />
            <RatingRadioGroup
              legend="Queue & Service Speed Rating"
              name="service_speed_rating"
              value={speedRating}
              onChange={setSpeedRating}
            />

            <div>
              <label htmlFor="fb-comment" className="mb-1 block text-xs font-bold text-slate-700">
                Comments / Suggestions (Optional)
              </label>
              <textarea
                id="fb-comment"
                name="comment"
                rows={3}
                maxLength={2000}
                value={fbComment}
                onChange={(e) => setFbComment(e.target.value)}
                placeholder="Compliments, dish suggestions, or counter improvements..."
                className="w-full rounded-xl border border-slate-300 p-3 text-sm"
              />
            </div>

            <button
              type="submit"
              disabled={submittingFeedback}
              className="rounded-xl bg-amber-500 px-5 py-2.5 text-sm font-bold text-slate-950 hover:bg-amber-400 disabled:opacity-60"
            >
              {submittingFeedback ? 'Submitting...' : 'Submit Feedback'}
            </button>
          </form>

          <section className="space-y-3 lg:col-span-2">
            <h2 className="text-lg font-bold text-slate-900">Your Submitted Ratings ({feedbacks.length})</h2>
            {loadingFeedbacks ? (
              <div className="h-40 animate-pulse rounded-2xl bg-slate-200" />
            ) : feedbacks.length === 0 ? (
              <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-8 text-center text-xs text-slate-500">
                You haven&apos;t submitted general ratings yet.
              </div>
            ) : (
              <ul className="space-y-3">
                {feedbacks.map((fb) => (
                  <li key={fb.id} className="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
                    <div className="flex items-center justify-between gap-2">
                      <span className="rounded-lg bg-amber-50 px-2 py-0.5 text-xs font-bold text-amber-800">
                        {fb.category}
                      </span>
                      <span className="inline-flex items-center gap-1 text-sm font-extrabold text-slate-900">
                        <Star className="h-4 w-4 fill-amber-400 text-amber-500" aria-hidden="true" />
                        {fb.overall_rating}/5
                      </span>
                    </div>
                    <div className="mt-2 flex flex-wrap gap-3 text-[11px] text-slate-600">
                      <span>Food: {fb.food_quality_rating}/5</span>
                      <span>Speed: {fb.service_speed_rating}/5</span>
                      {fb.order_number && <span className="font-mono">Order: {fb.order_number}</span>}
                    </div>
                    {fb.comment && <p className="mt-2 text-xs text-slate-700">{fb.comment}</p>}
                    <p className="mt-2 text-[11px] text-slate-400">{new Date(fb.created_at).toLocaleString()}</p>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </div>
      )}

      {/* Complaint Detail & Follow-up Modal */}
      <NativeDialog
        open={Boolean(selectedComplaint)}
        onClose={() => setSelectedComplaint(null)}
        wide
        title={selectedComplaint ? `Complaint ${selectedComplaint.complaint_code}` : 'Complaint Details'}
      >
        <ComplaintDetailThread
          complaint={selectedComplaint}
          onSendMessage={handleSendFollowUp}
          sendingMessage={sendingMsg}
        />
      </NativeDialog>
    </div>
  );
}
