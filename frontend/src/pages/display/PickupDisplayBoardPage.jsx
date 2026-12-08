import { useCallback, useEffect, useState } from 'react';
import { Monitor, Radio, RefreshCw, UtensilsCrossed } from 'lucide-react';
import { Link } from 'react-router-dom';
import { api, resolveWsUrl } from '../../services/api';

const LANE_THEME = {
  A: {
    bar: 'bg-emerald-500 text-slate-950',
    border: 'border-emerald-500/40',
    pill: 'bg-emerald-500/15 text-emerald-300 border-emerald-400/40',
  },
  B: {
    bar: 'bg-indigo-500 text-white',
    border: 'border-indigo-500/40',
    pill: 'bg-indigo-500/15 text-indigo-200 border-indigo-400/40',
  },
  C: {
    bar: 'bg-amber-400 text-slate-950',
    border: 'border-amber-400/40',
    pill: 'bg-amber-400/15 text-amber-200 border-amber-400/40',
  },
  D: {
    bar: 'bg-rose-500 text-white',
    border: 'border-rose-500/40',
    pill: 'bg-rose-500/15 text-rose-200 border-rose-400/40',
  },
};

export default function PickupDisplayBoardPage() {
  const [board, setBoard] = useState({ lanes: [], updated_at: null });
  const [wsState, setWsState] = useState('connecting');

  const fetchBoard = useCallback(async () => {
    try {
      const data = await api.get('/api/display/board');
      if (data?.lanes) setBoard(data);
    } catch {
      // keep existing state on transient error
    }
  }, []);

  useEffect(() => {
    fetchBoard();
    const poll = setInterval(fetchBoard, 15000);
    return () => clearInterval(poll);
  }, [fetchBoard]);

  useEffect(() => {
    let ws = null;
    let reconnectTimer = null;
    let pingTimer = null;
    let stopped = false;

    const connect = () => {
      if (stopped) return;
      const url = resolveWsUrl('/ws/display');
      ws = new WebSocket(url);

      ws.onopen = () => {
        setWsState('live');
        pingTimer = setInterval(() => {
          if (ws && ws.readyState === WebSocket.OPEN) ws.send('ping');
        }, 25000);
      };

      ws.onmessage = (evt) => {
        if (evt.data === 'pong') return;
        try {
          const msg = JSON.parse(evt.data);
          if (msg?.board?.lanes) {
            setBoard(msg.board);
          } else {
            fetchBoard();
          }
        } catch {
          // ignore malformed frame
        }
      };

      ws.onclose = () => {
        clearInterval(pingTimer);
        if (!stopped) {
          setWsState('reconnecting');
          reconnectTimer = setTimeout(connect, 2500);
        }
      };

      ws.onerror = () => ws?.close();
    };

    connect();
    return () => {
      stopped = true;
      clearInterval(pingTimer);
      clearTimeout(reconnectTimer);
      ws?.close();
    };
  }, [fetchBoard]);

  return (
    <div className="min-h-screen bg-slate-950 text-white flex flex-col">
      {/* Top Kiosk Header */}
      <header className="border-b border-slate-800 bg-slate-900/90 px-6 py-4">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-teal-500 text-slate-950 shadow-lg">
              <UtensilsCrossed className="h-6 w-6" aria-hidden="true" />
            </div>
            <div>
              <h1 className="text-xl font-black tracking-tight sm:text-2xl">
                SmartFoodCourt — Live Rack Pickup Board
              </h1>
              <p className="text-xs text-slate-400">
                Active paid pickup tokens grouped by Rack A, B, C, and D. Present your QR code at your assigned Rack.
              </p>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <span
              className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-bold ${
                wsState === 'live'
                  ? 'bg-emerald-500/20 text-emerald-300'
                  : 'bg-amber-500/20 text-amber-300'
              }`}
            >
              <Radio className="h-3.5 w-3.5" aria-hidden="true" />
              {wsState === 'live' ? 'LIVE SYNC' : 'RECONNECTING'}
            </span>
            {board.updated_at && (
              <span className="hidden font-mono text-xs text-slate-400 sm:inline">
                Updated {new Date(board.updated_at).toLocaleTimeString()}
              </span>
            )}
            <button
              type="button"
              onClick={fetchBoard}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-700 bg-slate-800 px-3 py-1.5 text-xs font-semibold text-slate-200 hover:bg-slate-700"
            >
              <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
              Refresh
            </button>
            <Link
              to="/login"
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-700 px-3 py-1.5 text-xs font-semibold text-slate-300 hover:bg-slate-800"
            >
              <Monitor className="h-3.5 w-3.5" aria-hidden="true" />
              Portal
            </Link>
          </div>
        </div>
      </header>

      {/* 4 Columns: A - READY, B - READY, C - READY, D - READY */}
      <main className="mx-auto grid w-full max-w-7xl flex-1 gap-5 p-6 md:grid-cols-2 xl:grid-cols-4">
        {board.lanes.map((lane) => {
          const theme = LANE_THEME[lane.lane_code] || LANE_THEME.A;
          return (
            <section
              key={lane.lane_code}
              aria-label={`Lane ${lane.lane_code} Ready Tokens`}
              className={`flex flex-col overflow-hidden rounded-3xl border bg-slate-900/90 shadow-xl ${theme.border}`}
            >
              <div className={`px-5 py-4 ${theme.bar}`}>
                <div className="flex items-center justify-between">
                  <h2 className="text-2xl font-black tracking-wide">
                    RACK {lane.lane_code}
                  </h2>
                  {!lane.is_active && (
                    <span className="rounded-full bg-black/25 px-2.5 py-0.5 text-xs font-bold uppercase">
                      Paused
                    </span>
                  )}
                </div>
                <p className="text-xs font-bold opacity-85">{lane.display_name}</p>
              </div>

              <div className="flex flex-1 flex-col justify-between p-4">
                <div>
                  {lane.ready_tokens.length === 0 ? (
                    <div className="flex h-44 items-center justify-center rounded-2xl border border-dashed border-slate-700 text-sm text-slate-500">
                      No orders ready yet
                    </div>
                  ) : (
                    <ul className="grid grid-cols-1 gap-3">
                      {lane.ready_tokens.map((tok) => (
                        <li
                          key={tok.pickup_token}
                          className={`flex items-center justify-between rounded-2xl border px-4 py-3 ${theme.pill}`}
                        >
                          <span className="font-mono text-3xl font-black tracking-wider">
                            {tok.pickup_token}
                          </span>
                          <div className="text-right">
                            <span className="block text-[10px] font-bold tracking-wider uppercase opacity-75">
                              Collection Rack
                            </span>
                            <span className="font-mono text-sm font-extrabold">
                              Rack {lane.lane_code}
                            </span>
                          </div>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              </div>
            </section>
          );
        })}
      </main>
    </div>
  );
}
