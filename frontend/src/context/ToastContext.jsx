import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { CheckCircle2, AlertTriangle, Info, X } from 'lucide-react';

const ToastContext = createContext(null);

function ToastItem({ toast, onDismiss }) {
  const ref = useRef(null);
  const timerRef = useRef(null);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    try {
      el.setAttribute('popover', 'manual');
      if (typeof el.showPopover === 'function') {
        el.showPopover();
      } else {
        el.classList.add(':popover-open');
      }
    } catch {
      el.classList.add(':popover-open');
    }

    timerRef.current = setTimeout(() => {
      if (el && !el.contains(document.activeElement)) {
        onDismiss(toast.id);
      }
    }, toast.duration || 5000);

    return () => clearTimeout(timerRef.current);
  }, [toast.id, toast.duration, onDismiss]);

  const styles = {
    success: 'bg-emerald-950 text-emerald-50 border-emerald-700',
    error: 'bg-red-950 text-red-50 border-red-700',
    info: 'bg-slate-900 text-slate-50 border-slate-700',
  }[toast.type || 'info'];

  const Icon = toast.type === 'success' ? CheckCircle2 : toast.type === 'error' ? AlertTriangle : Info;

  return (
    <div
      ref={ref}
      className={`toast-item pointer-events-auto relative m-0 flex w-full max-w-sm items-start gap-3 rounded-xl border p-3.5 shadow-xl ${styles}`}
      style={{ inset: 'auto' }}
    >
      <Icon className="mt-0.5 h-5 w-5 shrink-0" aria-hidden="true" />
      <div className="min-w-0 flex-1 text-sm">
        {toast.title && <p className="font-semibold">{toast.title}</p>}
        <p className="text-xs opacity-90">{toast.message}</p>
      </div>
      <button
        type="button"
        onClick={() => onDismiss(toast.id)}
        aria-label="Close notification"
        className="rounded-lg p-1 opacity-75 transition hover:bg-white/10 hover:opacity-100"
      >
        <X className="h-4 w-4" aria-hidden="true" />
      </button>
    </div>
  );
}

export function ToastProvider({ children }) {
  const [toasts, setToasts] = useState([]);
  const [announcement, setAnnouncement] = useState('');

  const dismiss = useCallback((id) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const showToast = useCallback((message, { type = 'info', title = '', duration = 5000 } = {}) => {
    const id = `${Date.now()}_${Math.random().toString(36).slice(2, 7)}`;
    setToasts((prev) => [...prev.slice(-3), { id, message, type, title, duration }]);
    setAnnouncement(`${title ? `${title}: ` : ''}${message}`);
  }, []);

  return (
    <ToastContext.Provider value={{ showToast, dismiss }}>
      {children}
      <p className="visually-hidden">Screen reader announcements</p>
      <div aria-live="polite" className="visually-hidden">
        {announcement}
      </div>
      <div
        role="region"
        aria-label="Notifications"
        className="pointer-events-none fixed right-4 bottom-4 z-50 flex flex-col gap-2.5"
      >
        {toasts.map((t) => (
          <ToastItem key={t.id} toast={t} onDismiss={dismiss} />
        ))}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast() {
  const ctx = useContext(ToastContext);
  if (!ctx) throw new Error('useToast must be used inside ToastProvider');
  return ctx;
}
