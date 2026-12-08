import { NavLink, Outlet, useNavigate } from 'react-router-dom';
import {
  BrainCircuit,
  FileSpreadsheet,
  Layers,
  LayoutDashboard,
  LogOut,
  MessageSquareWarning,
  ReceiptIndianRupee,
  ShieldCheck,
  Users,
  Utensils,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';

export default function AdminLayout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    navigate('/login');
  };

  const navItems = [
    { to: '/admin/overview', label: 'Overview', icon: LayoutDashboard },
    { to: '/admin/lanes', label: 'Pickup Racks (A–D)', icon: Layers },
    { to: '/admin/menu', label: 'Menu & Categories', icon: Utensils },
    { to: '/admin/users', label: 'Users & Staff', icon: Users },
    { to: '/admin/transactions', label: 'Orders & Payments', icon: ReceiptIndianRupee },
    { to: '/admin/complaints', label: 'Complaint Management', icon: MessageSquareWarning },
    { to: '/admin/analytics', label: 'Analytics & AI/ML', icon: BrainCircuit },
    { to: '/admin/reports', label: 'Reports & Wastage', icon: FileSpreadsheet },
  ];

  return (
    <div className="min-h-screen bg-slate-50 lg:flex">
      <aside className="flex flex-col justify-between bg-slate-950 text-slate-100 lg:w-68 lg:shrink-0">
        <div>
          <div className="flex items-center gap-3 border-b border-slate-800 px-5 py-4">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-teal-500 text-slate-950">
              <ShieldCheck className="h-5 w-5" aria-hidden="true" />
            </div>
            <div>
              <p className="text-sm font-bold tracking-tight text-white">SmartFoodCourt Admin</p>
              <p className="text-[11px] text-teal-300">Operations &amp; AI Analytics</p>
            </div>
          </div>

          <nav aria-label="Admin navigation" className="flex gap-1.5 overflow-x-auto p-3 lg:flex-col">
            {navItems.map((item) => {
              const Icon = item.icon;
              return (
                <NavLink
                  key={item.to}
                  to={item.to}
                  className={({ isActive }) =>
                    `inline-flex shrink-0 items-center gap-2.5 rounded-xl px-3.5 py-2.5 text-sm font-medium transition ${
                      isActive
                        ? 'bg-teal-500 text-slate-950 font-semibold shadow-sm'
                        : 'text-slate-300 hover:bg-slate-900 hover:text-white'
                    }`
                  }
                >
                  <Icon className="h-4 w-4" aria-hidden="true" />
                  {item.label}
                </NavLink>
              );
            })}
          </nav>
        </div>

        <div className="border-t border-slate-800 p-4">
          <div className="mb-3 rounded-xl bg-slate-900 p-3 text-xs">
            <p className="font-semibold text-white">{user?.full_name}</p>
            <p className="text-slate-400">{user?.email}</p>
          </div>
          <button
            type="button"
            onClick={handleLogout}
            className="flex w-full items-center justify-center gap-2 rounded-xl border border-slate-700 px-3 py-2 text-xs font-semibold text-slate-200 transition hover:bg-slate-900"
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
