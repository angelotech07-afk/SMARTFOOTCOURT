import { useEffect, useRef, useState } from 'react';
import {
  Camera,
  CameraOff,
  CheckCircle2,
  KeyRound,
  PackageCheck,
  QrCode,
  ShieldAlert,
  ShieldCheck,
} from 'lucide-react';
import { api } from '../../services/api';
import { useToast } from '../../context/ToastContext';
import { COLLECTABLE_STATUSES, COLLECTED_STATUSES, StatusBadge } from '../../components/StatusStepper';

export default function StaffVerifyQRPage({ orders = [], onRefresh }) {
  const { showToast } = useToast();
  const [tokenInput, setTokenInput] = useState('');
  const [qrPayloadInput, setQrPayloadInput] = useState('');
  const [verifying, setVerifying] = useState(false);
  const [handoverBusy, setHandoverBusy] = useState(false);
  const [result, setResult] = useState(null);
  const [lookupMethod, setLookupMethod] = useState('QR');
  const [cameraActive, setCameraActive] = useState(false);
  const [cameraError, setCameraError] = useState('');

  const videoRef = useRef(null);
  const streamRef = useRef(null);
  const scanTimerRef = useRef(null);

  const uncollectedOrders = orders.filter((o) => COLLECTABLE_STATUSES.includes(o.status));

  const stopCamera = () => {
    clearInterval(scanTimerRef.current);
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
    setCameraActive(false);
  };

  useEffect(() => () => stopCamera(), []);

  // Preview ONLY (mark_completed = false): scanning must NEVER complete collection automatically!
  const verifyQrPreview = async ({ qrPayload = null, tokenCode = null }) => {
    setVerifying(true);
    setLookupMethod('QR');
    try {
      const res = await api.post('/api/staff/qr/verify', {
        qr_payload: qrPayload,
        token_code: tokenCode,
        mark_completed: false,
      });
      setResult(res);
      if (res.valid) {
        showToast(
          `Token ${res.order?.pickup_token || res.order?.order_number} verified. Click CONFIRM HANDOVER below.`,
          { type: 'info', title: 'QR Verified — Confirm Handover' }
        );
      } else {
        showToast(res.message, { type: 'error', title: 'Invalid / Rejected QR' });
      }
    } catch (err) {
      showToast(err.message, { type: 'error', title: 'Verification Error' });
    } finally {
      setVerifying(false);
    }
  };

  const lookupByTokenOrOrder = async (rawQuery) => {
    const q = rawQuery.trim().toUpperCase();
    if (!q) return;
    setVerifying(true);
    setLookupMethod(q.startsWith('TK-') ? 'QR' : 'TOKEN');
    try {
      const res = await api.get(`/api/staff/pickup/lookup?query=${encodeURIComponent(q)}`);
      setResult(res);
      if (res.valid) {
        showToast(
          `Found Token ${res.order?.pickup_token || res.order?.order_number} in Rack ${res.order?.pickup_lane || '-'}`,
          { type: 'info', title: 'Order Located — Confirm Handover' }
        );
      } else {
        showToast(res.message, { type: 'error', title: 'Collection Blocked' });
      }
    } catch (err) {
      showToast(err.message, { type: 'error', title: 'Lookup Error' });
    } finally {
      setVerifying(false);
    }
  };

  const handleConfirmHandover = async () => {
    if (!result?.order?.id) return;
    setHandoverBusy(true);
    try {
      const res = await api.post('/api/staff/pickup/collect', {
        order_id: result.order.id,
        collection_method: lookupMethod,
      });
      setResult(res);
      if (res.valid) {
        showToast(res.message, { type: 'success', title: 'Collection Completed' });
        await onRefresh?.();
      } else {
        showToast(res.message, { type: 'error', title: 'Handover Blocked' });
      }
    } catch (err) {
      showToast(err.message, { type: 'error', title: 'Handover Failed' });
    } finally {
      setHandoverBusy(false);
    }
  };

  const startCameraScanner = async () => {
    setCameraError('');
    if (!('BarcodeDetector' in window)) {
      setCameraError(
        'Browser BarcodeDetector API is unavailable here. Use Pickup Token Lookup or Paste QR Payload below.'
      );
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: 'environment' },
      });
      streamRef.current = stream;
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
        await videoRef.current.play();
      }
      setCameraActive(true);
      const detector = new window.BarcodeDetector({ formats: ['qr_code'] });

      scanTimerRef.current = setInterval(async () => {
        if (!videoRef.current || videoRef.current.readyState < 2) return;
        try {
          const codes = await detector.detect(videoRef.current);
          if (codes.length > 0 && codes[0].rawValue) {
            const raw = codes[0].rawValue;
            stopCamera();
            setQrPayloadInput(raw);
            await verifyQrPreview({ qrPayload: raw });
          }
        } catch {
          // ignore transient frame read errors
        }
      }, 450);
    } catch (err) {
      setCameraError(err.message || 'Unable to access camera.');
      stopCamera();
    }
  };

  const handleManualSubmit = (e) => {
    e.preventDefault();
    if (!tokenInput.trim()) return;
    lookupByTokenOrOrder(tokenInput);
  };

  const handlePayloadSubmit = (e) => {
    e.preventDefault();
    if (!qrPayloadInput.trim()) return;
    verifyQrPreview({ qrPayload: qrPayloadInput.trim() });
  };

  const canConfirmHandover = Boolean(
    result?.valid &&
      result?.order &&
      COLLECTABLE_STATUSES.includes(result.order.status) &&
      !result.order.collected_at
  );

  const isAlreadyCollected = Boolean(
    result?.order && (COLLECTED_STATUSES.includes(result.order.status) || result.order.collected_at)
  );

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">QR Pickup Scanner &amp; Counter Handover</h1>
        <p className="text-sm text-slate-500">
          Scan the student&apos;s QR code or enter Pickup Token (e.g. A1) to verify payment, locate the Rack, and confirm handover.
        </p>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        {/* Scanner & Manual Token Entry */}
        <div className="space-y-5">
          <form onSubmit={handlePayloadSubmit} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="flex items-center gap-2 text-base font-bold text-slate-900">
              <QrCode className="h-4 w-4 text-teal-600" aria-hidden="true" />
              QR Code Scanner
            </h2>
            <p className="mt-1 text-xs text-slate-500">
              Scanning shows parcel items and rack location. Collection completes only when you click Confirm Handover.
            </p>

            <div className="mt-3 flex flex-wrap gap-2">
              {!cameraActive ? (
                <button
                  type="button"
                  onClick={startCameraScanner}
                  className="inline-flex items-center gap-2 rounded-xl bg-teal-600 px-4 py-2 text-xs font-bold text-white hover:bg-teal-700"
                >
                  <Camera className="h-4 w-4" aria-hidden="true" />
                  Start Camera QR Scanner
                </button>
              ) : (
                <button
                  type="button"
                  onClick={stopCamera}
                  className="inline-flex items-center gap-2 rounded-xl bg-rose-600 px-4 py-2 text-xs font-bold text-white hover:bg-rose-700"
                >
                  <CameraOff className="h-4 w-4" aria-hidden="true" />
                  Stop Camera
                </button>
              )}
            </div>

            {cameraError && (
              <p className="mt-2 rounded-xl bg-amber-50 px-3 py-2 text-xs text-amber-800">{cameraError}</p>
            )}

            <div className={`mt-3 overflow-hidden rounded-xl bg-slate-950 ${cameraActive ? 'block' : 'hidden'}`}>
              <video ref={videoRef} muted playsInline className="h-56 w-full object-cover" />
            </div>

            <div className="mt-3">
              <label htmlFor="qr-payload-input" className="mb-1 block text-xs font-semibold text-slate-600">
                Or paste decoded QR payload / TK token
              </label>
              <div className="flex gap-2">
                <input
                  id="qr-payload-input"
                  type="text"
                  value={qrPayloadInput}
                  onChange={(e) => setQrPayloadInput(e.target.value)}
                  placeholder='{"t":"TK-...","o":"SC-...","s":"..."} or TK-...'
                  className="flex-1 rounded-xl border border-slate-300 px-3 py-2 font-mono text-xs"
                />
                <button
                  type="submit"
                  disabled={verifying}
                  className="rounded-xl bg-teal-600 px-4 py-2 text-xs font-bold text-white hover:bg-teal-700 disabled:opacity-60"
                >
                  Verify QR
                </button>
              </div>
            </div>
          </form>

          <form onSubmit={handleManualSubmit} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="flex items-center gap-2 text-base font-bold text-slate-900">
              <KeyRound className="h-4 w-4 text-amber-600" aria-hidden="true" />
              Manual Pickup Token Search
            </h2>
            <p className="mt-1 text-xs text-slate-500">
              Search by pickup token (e.g. A1, B4), QR code (TK-...), or Order ID (SC-...).
            </p>
            <div className="mt-3 flex gap-2">
              <label htmlFor="manual-token" className="visually-hidden">
                Pickup Token or QR Code
              </label>
              <input
                id="manual-token"
                type="text"
                required
                value={tokenInput}
                onChange={(e) => setTokenInput(e.target.value.toUpperCase())}
                placeholder="A1 or TK-XXXX-XXXX"
                className="flex-1 rounded-xl border border-slate-300 px-3.5 py-2.5 font-mono text-sm uppercase"
              />
              <button
                type="submit"
                disabled={verifying}
                className="rounded-xl bg-slate-900 px-4 py-2.5 text-xs font-bold text-white hover:bg-slate-800 disabled:opacity-60"
              >
                {verifying ? 'Checking…' : 'Search Token'}
              </button>
            </div>
          </form>

          {uncollectedOrders.length > 0 && (
            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <h3 className="text-sm font-bold text-slate-800">
                Waiting for Collection ({uncollectedOrders.length})
              </h3>
              <p className="mt-0.5 text-xs text-slate-500">Quick-select an uncollected token to inspect rack &amp; items.</p>
              <div className="mt-3 flex flex-wrap gap-2">
                {uncollectedOrders.map((ro) => {
                  const key = ro.pickup_token || ro.qr_token?.token_code || ro.order_number;
                  return (
                    <button
                      key={ro.id}
                      type="button"
                      onClick={() => {
                        setTokenInput(key);
                        lookupByTokenOrOrder(key);
                      }}
                      className="rounded-xl border border-teal-200 bg-teal-50 px-3 py-1.5 font-mono text-xs font-bold text-teal-900 hover:bg-teal-100"
                    >
                      {key} · Rack {ro.pickup_lane || '-'}
                    </button>
                  );
                })}
              </div>
            </div>
          )}
        </div>

        {/* Verification & Confirm Handover Panel */}
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="text-base font-bold text-slate-900">Verification &amp; Handover</h2>

          {!result ? (
            <div className="mt-8 rounded-2xl border border-dashed border-slate-200 p-10 text-center text-sm text-slate-400">
              Scan a QR code or search a Pickup Token (e.g. A1) to verify payment, see the rack location, and hand over the order.
            </div>
          ) : (
            <div className="mt-4 space-y-4">
              <div
                className={`flex items-start gap-3 rounded-2xl border p-4 ${
                  result.valid
                    ? 'border-emerald-200 bg-emerald-50 text-emerald-900'
                    : 'border-rose-200 bg-rose-50 text-rose-900'
                }`}
              >
                {result.valid ? (
                  <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-emerald-600" aria-hidden="true" />
                ) : (
                  <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0 text-rose-600" aria-hidden="true" />
                )}
                <div>
                  <p className="text-sm font-bold">
                    {result.valid
                      ? isAlreadyCollected
                        ? 'Collection Completed'
                        : 'Verified Paid Order — Ready for Handover'
                      : 'Collection Blocked'}
                  </p>
                  <p className="mt-0.5 text-xs">{result.message}</p>
                </div>
              </div>

              {result.order && (
                <div className="space-y-4 rounded-2xl border border-slate-200 bg-slate-50 p-4 text-sm">
                  <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl bg-slate-900 px-4 py-3 text-white">
                    <div>
                      <p className="text-[11px] font-bold tracking-wider text-teal-300 uppercase">
                        PICKUP TOKEN &amp; COLLECTION LOCATION
                      </p>
                      <p className="font-mono text-2xl font-black tracking-wider">
                        {result.order.pickup_token || 'N/A'}{' '}
                        <span className="ml-2 rounded-lg bg-teal-500 px-2.5 py-0.5 text-sm font-black text-slate-950 uppercase">
                          RACK {result.order.pickup_lane || '-'}
                        </span>
                      </p>
                    </div>
                    <StatusBadge status={result.order.status} />
                  </div>

                  <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-700">
                    <span>
                      Order: <strong className="font-mono text-slate-900">{result.order.order_number}</strong>
                    </span>
                    <span className="inline-flex items-center gap-1 rounded bg-emerald-100 px-2 py-0.5 font-bold text-emerald-800">
                      <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
                      PAYMENT: {result.order.payments?.some((p) => p.status === 'Successful') ? 'SUCCESSFUL' : 'UNPAID'}
                    </span>
                  </div>

                  <p className="text-xs text-slate-600">
                    Student: <strong>{result.order.student_name}</strong>{' '}
                    {result.order.student_roll_number ? `(${result.order.student_roll_number})` : ''}
                  </p>

                  <ul className="space-y-1.5 border-t border-slate-200 pt-2 text-xs">
                    {result.order.items.map((it) => (
                      <li key={it.id} className="flex items-center justify-between">
                        <span>
                          <strong>{it.quantity}×</strong> {it.item_name_snapshot}{' '}
                          <span className="ml-1 rounded bg-slate-200 px-1.5 py-0.5 text-[10px] font-bold text-slate-700">
                            {it.storage_temp || 'AMBIENT'}
                          </span>
                        </span>
                        <span className="font-semibold text-slate-800">₹{Number(it.line_total).toFixed(2)}</span>
                      </li>
                    ))}
                  </ul>

                  <div className="flex justify-between border-t border-slate-200 pt-2 text-sm font-bold">
                    <span>Total Paid</span>
                    <span>₹{Number(result.order.total_amount).toFixed(2)}</span>
                  </div>

                  {canConfirmHandover && (
                    <button
                      type="button"
                      disabled={handoverBusy}
                      onClick={handleConfirmHandover}
                      className="flex w-full items-center justify-center gap-2 rounded-xl bg-emerald-600 px-5 py-3 text-sm font-black tracking-wide text-white shadow-sm hover:bg-emerald-700 disabled:opacity-60"
                    >
                      <PackageCheck className="h-5 w-5" aria-hidden="true" />
                      {handoverBusy
                        ? 'Completing Handover…'
                        : `CONFIRM HANDOVER (${result.order.pickup_token || result.order.order_number})`}
                    </button>
                  )}

                  {isAlreadyCollected && (
                    <div className="rounded-xl border border-emerald-200 bg-white px-3 py-2 text-xs text-slate-700">
                      Collected via <strong>{result.order.collection_method || 'QR'}</strong>
                      {result.order.collected_by_name ? ` by ${result.order.collected_by_name}` : ''}
                      {result.order.collected_at
                        ? ` on ${new Date(result.order.collected_at).toLocaleString()}`
                        : ''}
                    </div>
                  )}
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
