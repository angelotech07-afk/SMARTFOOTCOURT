import { useState } from 'react';
import { Save } from 'lucide-react';
import { api } from '../../services/api';
import { useAuth } from '../../context/AuthContext';
import { useToast } from '../../context/ToastContext';

export default function StudentProfilePage() {
  const { user, setUser } = useAuth();
  const { showToast } = useToast();

  const [fullName, setFullName] = useState(user?.full_name || '');
  const [department, setDepartment] = useState(user?.student_profile?.department || '');
  const [yearOfStudy, setYearOfStudy] = useState(user?.student_profile?.year_of_study || 3);
  const [phone, setPhone] = useState(user?.student_profile?.phone || '');
  const [saving, setSaving] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      const updated = await api.put('/api/auth/profile', {
        full_name: fullName,
        department,
        year_of_study: Number(yearOfStudy),
        phone,
      });
      setUser(updated);
      showToast('Profile details updated.', { type: 'success', title: 'Saved' });
    } catch (err) {
      showToast(err.message, { type: 'error' });
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Student Profile</h1>
        <p className="text-sm text-slate-500">Manage your academic details and contact number.</p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label htmlFor="prof-email" className="mb-1 block text-xs font-semibold text-slate-500">
              Email (Read-only)
            </label>
            <input
              id="prof-email"
              type="email"
              value={user?.email || ''}
              disabled
              className="w-full rounded-xl border border-slate-200 bg-slate-100 px-3.5 py-2.5 text-sm text-slate-600"
            />
          </div>

          <div>
            <label htmlFor="prof-roll" className="mb-1 block text-xs font-semibold text-slate-500">
              Roll Number (Read-only)
            </label>
            <input
              id="prof-roll"
              type="text"
              value={user?.student_profile?.roll_number || ''}
              disabled
              className="w-full rounded-xl border border-slate-200 bg-slate-100 px-3.5 py-2.5 text-sm text-slate-600"
            />
          </div>
        </div>

        <div>
          <label htmlFor="prof-name" className="mb-1 block text-sm font-semibold text-slate-700">
            Full Name
          </label>
          <input
            id="prof-name"
            type="text"
            required
            minLength={2}
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
            className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm"
          />
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label htmlFor="prof-dept" className="mb-1 block text-sm font-semibold text-slate-700">
              Department
            </label>
            <input
              id="prof-dept"
              type="text"
              required
              value={department}
              onChange={(e) => setDepartment(e.target.value)}
              className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm"
            />
          </div>

          <div>
            <label htmlFor="prof-year" className="mb-1 block text-sm font-semibold text-slate-700">
              Year of Study
            </label>
            <select
              id="prof-year"
              value={yearOfStudy}
              onChange={(e) => setYearOfStudy(Number(e.target.value))}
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
          <label htmlFor="prof-phone" className="mb-1 block text-sm font-semibold text-slate-700">
            Phone Number
          </label>
          <input
            id="prof-phone"
            type="tel"
            value={phone}
            onChange={(e) => setPhone(e.target.value)}
            className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm"
          />
        </div>

        <button
          type="submit"
          disabled={saving}
          className="inline-flex items-center gap-2 rounded-xl bg-teal-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-teal-700 disabled:opacity-60"
        >
          <Save className="h-4 w-4" aria-hidden="true" />
          {saving ? 'Saving...' : 'Save Changes'}
        </button>
      </form>
    </div>
  );
}
