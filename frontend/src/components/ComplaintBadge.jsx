import { CheckCircle2, Clock, Eye, Loader2, Send, XCircle } from 'lucide-react';
import { useState } from 'react';
import { resolveMediaUrl } from '../services/api';

export const COMPLAINT_CATEGORIES = [
  'Food Quality',
  'Wrong Food Item',
  'Missing Food Item',
  'Payment Issue',
  'Order Delay',
  'Staff Behaviour',
  'Hygiene and Cleanliness',
  'QR / Token Issue',
  'Other',
];

export const COMPLAINT_STATUSES = [
  'SUBMITTED',
  'UNDER_REVIEW',
  'IN_PROGRESS',
  'RESOLVED',
  'REJECTED',
];

const STATUS_STYLE = {
  SUBMITTED: {
    label: 'Submitted',
    classes: 'border-sky-200 bg-sky-50 text-sky-800',
    icon: Clock,
  },
  UNDER_REVIEW: {
    label: 'Under Review',
    classes: 'border-indigo-200 bg-indigo-50 text-indigo-800',
    icon: Eye,
  },
  IN_PROGRESS: {
    label: 'In Progress',
    classes: 'border-amber-200 bg-amber-50 text-amber-800',
    icon: Loader2,
  },
  RESOLVED: {
    label: 'Resolved',
    classes: 'border-emerald-200 bg-emerald-50 text-emerald-800',
    icon: CheckCircle2,
  },
  REJECTED: {
    label: 'Rejected',
    classes: 'border-rose-200 bg-rose-50 text-rose-800',
    icon: XCircle,
  },
};

export function ComplaintStatusBadge({ status }) {
  const cfg = STATUS_STYLE[status] || STATUS_STYLE.SUBMITTED;
  const Icon = cfg.icon;
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-bold ${cfg.classes}`}
    >
      <Icon className="h-3.5 w-3.5" aria-hidden="true" />
      {cfg.label}
    </span>
  );
}

export function ComplaintDetailThread({
  complaint,
  onSendMessage,
  sendingMessage = false,
  canReply = true,
  replyPlaceholder = 'Write a follow-up message or clarification...',
}) {
  const [msgText, setMsgText] = useState('');

  if (!complaint) return null;

  const handleSubmit = async (e) => {
    e.preventDefault();
    const trimmed = msgText.trim();
    if (trimmed.length < 2) return;
    const ok = await onSendMessage?.(complaint.id, trimmed);
    if (ok !== false) setMsgText('');
  };

  return (
    <div className="space-y-5">
      <div className="rounded-2xl border border-slate-200 bg-slate-50 p-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-2">
            <span className="rounded-lg bg-slate-900 px-2.5 py-1 font-mono text-xs font-bold text-white">
              {complaint.complaint_code}
            </span>
            <span className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-semibold text-slate-700">
              {complaint.category}
            </span>
            {complaint.order_number && (
              <span className="rounded-lg bg-teal-50 px-2.5 py-1 font-mono text-xs font-semibold text-teal-800">
                Order: {complaint.order_number}
              </span>
            )}
          </div>
          <ComplaintStatusBadge status={complaint.status} />
        </div>

        <h2 className="mt-3 text-base font-bold text-slate-900">{complaint.subject}</h2>
        <p className="mt-1.5 whitespace-pre-wrap text-sm leading-relaxed text-slate-700">
          {complaint.description}
        </p>

        <div className="mt-3 flex flex-wrap gap-x-5 gap-y-1 text-xs text-slate-500">
          <span>
            Student: <strong className="text-slate-700">{complaint.student_name}</strong>
            {complaint.student_roll_number ? ` (${complaint.student_roll_number})` : ''}
          </span>
          <span>Submitted: {new Date(complaint.created_at).toLocaleString()}</span>
          {complaint.assigned_staff_name && (
            <span>
              Assigned Staff: <strong className="text-slate-700">{complaint.assigned_staff_name}</strong>
            </span>
          )}
          {complaint.resolved_at && (
            <span>Resolved: {new Date(complaint.resolved_at).toLocaleString()}</span>
          )}
        </div>

        {complaint.attachment_url && (
          <div className="mt-3">
            <p className="mb-1 text-xs font-semibold text-slate-600">Attachment</p>
            <a
              href={resolveMediaUrl(complaint.attachment_url)}
              target="_blank"
              rel="noreferrer"
              className="inline-block overflow-hidden rounded-xl border border-slate-200 bg-white"
            >
              <img
                src={resolveMediaUrl(complaint.attachment_url)}
                alt={`Attachment for complaint ${complaint.complaint_code}`}
                className="max-h-48 w-auto object-contain"
              />
            </a>
          </div>
        )}
      </div>

      {(complaint.admin_response || complaint.resolution_notes) && (
        <div className="grid gap-3 sm:grid-cols-2">
          {complaint.admin_response && (
            <div className="rounded-xl border border-teal-200 bg-teal-50/70 p-3.5">
              <p className="text-xs font-bold tracking-wide text-teal-800 uppercase">Admin Response</p>
              <p className="mt-1 whitespace-pre-wrap text-sm text-slate-800">{complaint.admin_response}</p>
            </div>
          )}
          {complaint.resolution_notes && (
            <div className="rounded-xl border border-emerald-200 bg-emerald-50/70 p-3.5">
              <p className="text-xs font-bold tracking-wide text-emerald-800 uppercase">Resolution Details</p>
              <p className="mt-1 whitespace-pre-wrap text-sm text-slate-800">{complaint.resolution_notes}</p>
            </div>
          )}
        </div>
      )}

      {/* Conversation Thread */}
      <div>
        <h3 className="text-sm font-bold text-slate-900">
          Follow-up Messages ({complaint.messages?.length || 0})
        </h3>
        {!complaint.messages?.length ? (
          <p className="mt-2 rounded-xl border border-dashed border-slate-200 p-3 text-xs text-slate-500">
            No follow-up messages yet.
          </p>
        ) : (
          <ul className="mt-2 space-y-2.5">
            {complaint.messages.map((m) => {
              const isStudent = m.sender_role === 'student';
              return (
                <li
                  key={m.id}
                  className={`rounded-xl border p-3 text-sm ${
                    isStudent
                      ? 'border-slate-200 bg-white'
                      : 'border-teal-200 bg-teal-50/50'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2 text-xs">
                    <span className="font-bold text-slate-800">
                      {m.sender_name || 'User'}{' '}
                      <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-semibold text-slate-600 uppercase">
                        {m.sender_role}
                      </span>
                    </span>
                    <span className="text-slate-400">{new Date(m.created_at).toLocaleString()}</span>
                  </div>
                  <p className="mt-1 whitespace-pre-wrap text-slate-700">{m.message}</p>
                </li>
              );
            })}
          </ul>
        )}

        {canReply && onSendMessage && (
          <form onSubmit={handleSubmit} className="mt-3 flex gap-2">
            <label htmlFor={`reply-${complaint.id}`} className="visually-hidden">
              Follow-up message
            </label>
            <input
              id={`reply-${complaint.id}`}
              name="follow_up_message"
              type="text"
              minLength={2}
              maxLength={2000}
              required
              value={msgText}
              onChange={(e) => setMsgText(e.target.value)}
              placeholder={replyPlaceholder}
              className="flex-1 rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
            <button
              type="submit"
              disabled={sendingMessage}
              className="inline-flex items-center gap-1.5 rounded-xl bg-teal-600 px-4 py-2 text-xs font-bold text-white hover:bg-teal-700 disabled:opacity-60"
            >
              <Send className="h-3.5 w-3.5" aria-hidden="true" />
              {sendingMessage ? 'Sending...' : 'Send'}
            </button>
          </form>
        )}
      </div>

      {/* Audit Activity History */}
      <div>
        <h3 className="text-sm font-bold text-slate-900">
          Complaint Activity History ({complaint.history?.length || 0})
        </h3>
        <ol className="mt-2 space-y-2 border-l-2 border-slate-200 pl-4">
          {(complaint.history || []).map((h) => (
            <li key={h.id} className="relative text-xs text-slate-600">
              <span className="absolute top-1.5 -left-[21px] h-2.5 w-2.5 rounded-full border-2 border-white bg-teal-600" />
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-bold text-slate-800">
                  {h.action_type.replaceAll('_', ' ')}
                  {h.to_status && h.from_status !== h.to_status
                    ? ` (${h.from_status ? `${h.from_status} → ` : ''}${h.to_status})`
                    : ''}
                </span>
                <span className="text-slate-400">{new Date(h.created_at).toLocaleString()}</span>
              </div>
              {h.note && <p className="mt-0.5 text-slate-600">{h.note}</p>}
            </li>
          ))}
        </ol>
      </div>
    </div>
  );
}
