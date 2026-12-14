import { NavLink, Outlet, useNavigate } from 'react-router-dom';
import {
  BarChart3,
  Boxes,
  ChefHat,
  ClipboardList,
  History,
  LogOut,
  MessageSquareWarning,
  Monitor,
  QrCode,
  Wifi,
  WifiOff,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';

export default function StaffLayout({ wsStatus, alertCount = 0 }) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    navigate('/login');
  };

  const navItems = [
    { to: '/staff/queue', label: 'Kitchen Orders', icon: ClipboardList },
    { to: '/staff/inventory', label: 'Inventory & Stock', icon: Boxes, badge: alertCount },
    { to: '/staff/verify', label: 'QR Pickup Scanner', icon: QrCode },
    { to: '/staff/history', label: 'Collection History', icon: History },
    { to: '/staff/summary', label: 'Daily Summary', icon: BarChart3 },
    { to: '/staff/complaints', label: 'Assigned Complaints', icon: MessageSquareWarning },
    { to: '/display', label: 'Live Rack Board', icon: Monitor },
  ];

  return (
    <div className="min-h-screen bg-slate-100 lg:flex">
      <aside className="flex flex-col justify-between bg-slate-900 text-slate-100 lg:w-64 lg:shrink-0">
        <div>
          <div className="flex items-center justify-between border-b border-slate-800 px-5 py-4">
            <div className="flex items-center gap-3">
              <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-amber-500 text-slate-950">
                <ChefHat className="h-5 w-5" aria-hidden="true" />
              </div>
              <div>
                <p className="text-sm font-bold tracking-tight text-white">SmartFoodCourt</p>
                <p className="text-[11px] text-amber-300">Kitchen &amp; Counter Staff</p>
              </div>
            </div>
          </div>

          <nav aria-label="Staff navigation" className="flex gap-2 overflow-x-auto p-3 lg:flex-col">
            {navItems.map((item) => {
              const Icon = item.icon;
              return (
                <NavLink
                  key={item.to}
                  to={item.to}
                  className={({ isActive }) =>
                    `inline-flex shrink-0 items-center gap-2.5 rounded-xl px-3.5 py-2.5 text-sm font-medium transition ${
                      isActive
                        ? 'bg-amber-500 text-slate-950 font-semibold'
                        : 'text-slate-300 hover:bg-slate-800 hover:text-white'
                    }`
                  }
                >
                  <Icon className="h-4 w-4" aria-hidden="true" />
                  <span className="flex-1">{item.label}</span>
                  {item.badge > 0 && (
                    <span className="rounded-full bg-rose-500 px-2 py-0.5 text-[10px] font-black text-white">
                      {item.badge}
                    </span>
                  )}
                </NavLink>
              );
            })}
          </nav>
        </div>

        <div className="border-t border-slate-800 p-4">
          <div className="mb-3 flex items-center justify-between text-xs">
            <span className="text-slate-400">Live Queue Sync</span>
            <span className={`inline-flex items-center gap-1 font-semibold ${wsStatus === 'connected' ? 'text-emerald-400' : 'text-amber-400'}`}>
              {wsStatus === 'connected' ? <Wifi className="h-3.5 w-3.5" aria-hidden="true" /> : <WifiOff className="h-3.5 w-3.5" aria-hidden="true" />}
              {wsStatus === 'connected' ? 'Connected' : 'Reconnecting'}
            </span>
          </div>
          <div className="mb-3 rounded-xl bg-slate-800/80 p-3 text-xs">
            <p className="font-semibold text-white">{user?.full_name}</p>
            <p className="text-slate-400">{user?.staff_profile?.counter_name || 'Canteen Counter'}</p>
          </div>
          <button
            type="button"
            onClick={handleLogout}
            className="flex w-full items-center justify-center gap-2 rounded-xl border border-slate-700 px-3 py-2 text-xs font-semibold text-slate-200 transition hover:bg-slate-800"
          >
            <LogOut className="h-4 w-4" aria-hidden="true" />
            Sign Out
          </button>
        </div>
      </aside>

      <main className="min-w-0 flex-1 p-4 sm:p-6 lg:p-8">
        <Outlet />
      </main>
    </div>
  );
}
