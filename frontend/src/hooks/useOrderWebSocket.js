import { useEffect, useRef, useState } from 'react';
import { getStoredToken, resolveWsUrl } from '../services/api';

function useAuthenticatedWebSocket(wsPath, onEvent, enabled = true) {
  const [status, setStatus] = useState('connecting'); // connecting | connected | reconnecting | offline
  const onEventRef = useRef(onEvent);
  onEventRef.current = onEvent;

  useEffect(() => {
    if (!enabled) return;
    const token = getStoredToken();
    if (!token) {
      setStatus('offline');
      return;
    }

    let ws = null;
    let reconnectTimer = null;
    let pingTimer = null;
    let stopped = false;
    let attempt = 0;

    const connect = () => {
      if (stopped) return;
      const url = resolveWsUrl(`${wsPath}?token=${encodeURIComponent(token)}`);
      setStatus(attempt === 0 ? 'connecting' : 'reconnecting');

      ws = new WebSocket(url);
      ws.onopen = () => {
        attempt = 0;
        setStatus('connected');
        pingTimer = setInterval(() => {
          if (ws && ws.readyState === WebSocket.OPEN) {
            ws.send('ping');
          }
        }, 25000);
      };

      ws.onmessage = (evt) => {
        if (evt.data === 'pong') return;
        try {
          const parsed = JSON.parse(evt.data);
          onEventRef.current?.(parsed);
        } catch {
          // ignore non-JSON frames
        }
      };

      ws.onclose = () => {
        clearInterval(pingTimer);
        if (!stopped) {
          attempt += 1;
          setStatus('reconnecting');
          const delay = Math.min(15000, 1500 * Math.pow(1.5, Math.min(attempt, 6)));
          reconnectTimer = setTimeout(connect, delay);
        }
      };

      ws.onerror = () => {
        ws?.close();
      };
    };

    connect();

    return () => {
      stopped = true;
      clearTimeout(reconnectTimer);
      clearInterval(pingTimer);
      ws?.close();
    };
  }, [wsPath, enabled]);

  return status;
}

export function useOrderWebSocket(rolePath, onEvent, enabled = true) {
  return useAuthenticatedWebSocket(`/ws/orders/${rolePath}`, onEvent, enabled);
}

export function useInventoryWebSocket(onEvent, enabled = true) {
  return useAuthenticatedWebSocket('/ws/inventory', onEvent, enabled);
}
