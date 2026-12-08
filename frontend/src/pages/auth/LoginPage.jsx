import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ChefHat, Eye, EyeOff, Lock, Mail, Sparkles } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useToast } from '../../context/ToastContext';

function getLandingRoute(role) {
  if (role === 'admin') return '/admin/overview';
  if (role === 'staff') return '/staff/queue';
  return '/student/menu';
}

export default function LoginPage() {
  const { login } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPwd, setShowPwd] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      const user = await login(email, password);
      showToast(`Welcome back, ${user.full_name}`, { type: 'success', title: 'Signed In' });
      navigate(getLandingRoute(user.role), { replace: true });
    } catch (err) {
      setError(err.message || 'Unable to sign in. Please check your credentials.');
    } finally {
      setSubmitting(false);
    }
  };

  const fillDemo = (demoEmail, demoPwd) => {
    setEmail(demoEmail);
    setPassword(demoPwd);
    setError('');
  };

  return (
    <div className="flex min-h-screen flex-col justify-center bg-gradient-to-br from-slate-950 via-slate-900 to-teal-950 px-4 py-12">
      <div className="mx-auto grid w-full max-w-5xl gap-8 lg:grid-cols-2 lg:items-center">
        <div className="text-white">
          <div className="mb-4 inline-flex items-center gap-2 rounded-full border border-teal-500/30 bg-teal-500/10 px-3.5 py-1 text-xs font-semibold text-teal-300">
            <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
            AI-Powered Campus Food Court Platform
          </div>
          <h1 className="text-3xl font-extrabold tracking-tight sm:text-4xl">
            SmartFoodCourt
          </h1>
          <p className="mt-3 text-base text-slate-300">
            Pre-order campus meals online, receive secure QR pickup tokens, track food preparation live, and forecast food demand using Machine Learning.
          </p>

          <div className="mt-6 rounded-2xl border border-slate-800 bg-slate-900/80 p-4">
            <p className="mb-2.5 text-xs font-semibold tracking-wider text-slate-400 uppercase">
              Quick Demo Credentials (Click to autofill)
            </p>
            <div className="grid gap-2 sm:grid-cols-3">
              <button
                type="button"
                onClick={() => fillDemo('student@smartcanteen.edu', 'Student@123')}
                className="rounded-xl border border-slate-700 bg-slate-800/70 p-2.5 text-left transition hover:border-teal-500"
              >
                <span className="block text-xs font-bold text-teal-300">Student</span>
                <span className="block truncate text-[11px] text-slate-300">student@smartcanteen.edu</span>
              </button>
              <button
                type="button"
                onClick={() => fillDemo('staff@smartcanteen.edu', 'Staff@123')}
                className="rounded-xl border border-slate-700 bg-slate-800/70 p-2.5 text-left transition hover:border-amber-500"
              >
                <span className="block text-xs font-bold text-amber-300">Food Court Staff</span>
                <span className="block truncate text-[11px] text-slate-300">staff@smartcanteen.edu</span>
              </button>
              <button
                type="button"
                onClick={() => fillDemo('admin@smartcanteen.edu', 'Admin@123')}
                className="rounded-xl border border-slate-700 bg-slate-800/70 p-2.5 text-left transition hover:border-sky-500"
              >
                <span className="block text-xs font-bold text-sky-300">Admin</span>
                <span className="block truncate text-[11px] text-slate-300">admin@smartcanteen.edu</span>
              </button>
            </div>
          </div>
        </div>

        <main className="rounded-3xl border border-slate-200 bg-white p-6 shadow-2xl sm:p-8">
          <div className="mb-6 flex items-center gap-3">
            <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-teal-600 text-white">
              <ChefHat className="h-6 w-6" aria-hidden="true" />
            </div>
            <div>
              <h2 className="text-xl font-bold text-slate-900">Sign in to your account</h2>
              <p className="text-xs text-slate-500">Role-based portal redirects automatically</p>
            </div>
          </div>

          {error && (
            <div role="alert" className="mb-4 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label htmlFor="login-email" className="mb-1 block text-sm font-semibold text-slate-700">
                Email Address
              </label>
              <div className="relative">
                <Mail className="pointer-events-none absolute top-3.5 left-3.5 h-4 w-4 text-slate-400" aria-hidden="true" />
                <input
                  id="login-email"
                  name="email"
                  type="email"
                  required
                  autoComplete="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="you@smartcanteen.edu"
                  className="w-full rounded-xl border border-slate-300 py-2.5 pr-3.5 pl-10 text-sm text-slate-900 transition"
                />
                <span className="field-error-msg">Enter a valid email address.</span>
              </div>
            </div>

            <div>
              <label htmlFor="login-password" className="mb-1 block text-sm font-semibold text-slate-700">
                Password
              </label>
              <div className="relative">
                <Lock className="pointer-events-none absolute top-3.5 left-3.5 h-4 w-4 text-slate-400" aria-hidden="true" />
                <input
                  id="login-password"
                  name="password"
                  type={showPwd ? 'text' : 'password'}
                  required
                  autoComplete="current-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Enter your password"
                  className="w-full rounded-xl border border-slate-300 py-2.5 pr-11 pl-10 text-sm text-slate-900 transition"
                />
                <button
                  type="button"
                  onClick={() => setShowPwd((v) => !v)}
                  aria-pressed={showPwd}
                  aria-label={showPwd ? 'Hide password' : 'Show password'}
                  className="absolute top-2.5 right-2.5 rounded-lg p-1 text-slate-500 hover:bg-slate-100"
                >
                  {showPwd ? <EyeOff className="h-4 w-4" aria-hidden="true" /> : <Eye className="h-4 w-4" aria-hidden="true" />}
                </button>
              </div>
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="w-full rounded-xl bg-teal-600 px-4 py-3 text-sm font-semibold text-white shadow-sm transition hover:bg-teal-700 disabled:opacity-60"
            >
              {submitting ? 'Signing in...' : 'Sign In'}
            </button>
          </form>

          <p className="mt-5 text-center text-sm text-slate-600">
            New student?{' '}
            <Link to="/register" className="font-semibold text-teal-700 hover:underline">
              Create student account
            </Link>
          </p>
        </main>
      </div>
    </div>
  );
}
