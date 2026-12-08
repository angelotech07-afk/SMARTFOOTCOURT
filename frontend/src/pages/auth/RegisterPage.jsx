import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ChefHat, Eye, EyeOff } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useToast } from '../../context/ToastContext';

export default function RegisterPage() {
  const { registerStudent } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();

  const [form, setForm] = useState({
    full_name: '',
    email: '',
    roll_number: '',
    department: 'Computer Science',
    year_of_study: 3,
    phone: '',
    password: '',
  });
  const [showPwd, setShowPwd] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  const handleChange = (e) => {
    const { name, value } = e.target;
    setForm((prev) => ({
      ...prev,
      [name]: name === 'year_of_study' ? Number(value) : value,
    }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      await registerStudent(form);
      showToast('Student account created successfully!', { type: 'success', title: 'Welcome to SmartFoodCourt' });
      navigate('/student/menu', { replace: true });
    } catch (err) {
      setError(err.message || 'Registration failed.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-gradient-to-br from-slate-950 via-slate-900 to-teal-950 px-4 py-10">
      <main className="w-full max-w-lg rounded-3xl border border-slate-200 bg-white p-6 shadow-2xl sm:p-8">
        <div className="mb-6 flex items-center gap-3">
          <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-teal-600 text-white">
            <ChefHat className="h-6 w-6" aria-hidden="true" />
          </div>
          <div>
            <h1 className="text-xl font-bold text-slate-900">Student Registration</h1>
            <p className="text-xs text-slate-500">Order meals ahead and skip the food court queue</p>
          </div>
        </div>

        {error && (
          <div role="alert" className="mb-4 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label htmlFor="reg-name" className="mb-1 block text-sm font-semibold text-slate-700">
              Full Name
            </label>
            <input
              id="reg-name"
              name="full_name"
              type="text"
              required
              minLength={2}
              autoComplete="name"
              value={form.full_name}
              onChange={handleChange}
              placeholder="e.g. Ananya Rao"
              className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm"
            />
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="reg-email" className="mb-1 block text-sm font-semibold text-slate-700">
                College Email
              </label>
              <input
                id="reg-email"
                name="email"
                type="email"
                required
                autoComplete="email"
                value={form.email}
                onChange={handleChange}
                placeholder="ananya@smartcanteen.edu"
                className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm"
              />
            </div>

            <div>
              <label htmlFor="reg-roll" className="mb-1 block text-sm font-semibold text-slate-700">
                Roll Number
              </label>
              <input
                id="reg-roll"
                name="roll_number"
                type="text"
                required
                minLength={2}
                value={form.roll_number}
                onChange={handleChange}
                placeholder="CS2024055"
                className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm uppercase"
              />
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="reg-dept" className="mb-1 block text-sm font-semibold text-slate-700">
                Department
              </label>
              <input
                id="reg-dept"
                name="department"
                type="text"
                required
                value={form.department}
                onChange={handleChange}
                className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm"
              />
            </div>

            <div>
              <label htmlFor="reg-year" className="mb-1 block text-sm font-semibold text-slate-700">
                Year of Study
              </label>
              <select
                id="reg-year"
                name="year_of_study"
                value={form.year_of_study}
                onChange={handleChange}
                className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm"
              >
                <option value={1}>1st Year</option>
                <option value={2}>2nd Year</option>
                <option value={3}>3rd Year</option>
                <option value={4}>4th Year</option>
              </select>
            </div>
          </div>

          <div>
            <label htmlFor="reg-phone" className="mb-1 block text-sm font-semibold text-slate-700">
              Phone Number (Optional)
            </label>
            <input
              id="reg-phone"
              name="phone"
              type="tel"
              autoComplete="tel"
              value={form.phone}
              onChange={handleChange}
              placeholder="9876543210"
              className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm"
            />
          </div>

          <div>
            <label htmlFor="reg-password" className="mb-1 block text-sm font-semibold text-slate-700">
              Password
            </label>
            <p id="reg-pwd-hint" className="mb-1.5 text-xs text-slate-500">
              Minimum 8 characters.
            </p>
            <div className="relative">
              <input
                id="reg-password"
                name="password"
                type={showPwd ? 'text' : 'password'}
                required
                minLength={8}
                autoComplete="new-password"
                aria-describedby="reg-pwd-hint"
                value={form.password}
                onChange={handleChange}
                className="w-full rounded-xl border border-slate-300 py-2.5 pr-11 pl-3.5 text-sm"
              />
              <button
                type="button"
                onClick={() => setShowPwd((v) => !v)}
                aria-pressed={showPwd}
                aria-label={showPwd ? 'Hide password' : 'Show password'}
                className="absolute top-2 right-2 rounded-lg p-1 text-slate-500 hover:bg-slate-100"
              >
                {showPwd ? <EyeOff className="h-4 w-4" aria-hidden="true" /> : <Eye className="h-4 w-4" aria-hidden="true" />}
              </button>
            </div>
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="w-full rounded-xl bg-teal-600 px-4 py-3 text-sm font-semibold text-white transition hover:bg-teal-700 disabled:opacity-60"
          >
            {submitting ? 'Creating account...' : 'Create Student Account'}
          </button>
        </form>

        <p className="mt-5 text-center text-sm text-slate-600">
          Already registered?{' '}
          <Link to="/login" className="font-semibold text-teal-700 hover:underline">
            Sign in
          </Link>
        </p>
      </main>
    </div>
  );
}
