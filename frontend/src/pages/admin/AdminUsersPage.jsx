import { useCallback, useEffect, useState } from 'react';
import { UserPlus } from 'lucide-react';
import { api } from '../../services/api';
import { useToast } from '../../context/ToastContext';
import NativeDialog from '../../components/NativeDialog';

export default function AdminUsersPage() {
  const { showToast } = useToast();
  const [users, setUsers] = useState([]);
  const [roleFilter, setRoleFilter] = useState('all');
  const [loading, setLoading] = useState(true);
  const [staffDialog, setStaffDialog] = useState(false);

  const [staffForm, setStaffForm] = useState({
    full_name: '',
    email: '',
    password: '',
    employee_code: '',
    counter_name: 'Main Counter',
    shift: '08:00 - 16:00',
    phone: '',
  });

  const loadUsers = useCallback(async () => {
    setLoading(true);
    try {
      const url = roleFilter === 'all' ? '/api/admin/users' : `/api/admin/users?role=${roleFilter}`;
      const data = await api.get(url);
      setUsers(data);
    } catch (err) {
      showToast(err.message, { type: 'error' });
    } finally {
      setLoading(false);
    }
  }, [roleFilter, showToast]);

  useEffect(() => {
    loadUsers();
  }, [loadUsers]);

  const toggleStatus = async (u) => {
    try {
      await api.patch(`/api/admin/users/${u.id}/status`, { is_active: !u.is_active });
      showToast(`${u.full_name} ${!u.is_active ? 'activated' : 'deactivated'}.`, { type: 'info' });
      await loadUsers();
    } catch (err) {
      showToast(err.message, { type: 'error' });
    }
  };

  const handleCreateStaff = async (e) => {
    e.preventDefault();
    try {
      await api.post('/api/admin/staff', staffForm);
      showToast('Staff account created.', { type: 'success' });
      setStaffDialog(false);
      setStaffForm({
        full_name: '',
        email: '',
        password: '',
        employee_code: '',
        counter_name: 'Main Counter',
        shift: '08:00 - 16:00',
        phone: '',
      });
      await loadUsers();
    } catch (err) {
      showToast(err.message, { type: 'error' });
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Student &amp; Staff Accounts</h1>
          <p className="text-sm text-slate-500">Manage role permissions, staff onboarding, and account activation.</p>
        </div>
        <button
          type="button"
          onClick={() => setStaffDialog(true)}
          className="inline-flex items-center gap-2 rounded-xl bg-teal-600 px-4 py-2 text-xs font-bold text-white hover:bg-teal-700"
        >
          <UserPlus className="h-4 w-4" aria-hidden="true" />
          Add Staff Account
        </button>
      </div>

      <div className="flex gap-2">
        {['all', 'student', 'staff', 'admin'].map((r) => (
          <button
            key={r}
            type="button"
            onClick={() => setRoleFilter(r)}
            className={`rounded-xl px-4 py-1.5 text-xs font-semibold capitalize ${
              roleFilter === r ? 'bg-slate-900 text-white' : 'border border-slate-200 bg-white text-slate-700'
            }`}
          >
            {r}
          </button>
        ))}
      </div>

      <div className="rounded-2xl border border-slate-200 bg-white shadow-sm">
        {loading ? (
          <div className="p-8 text-center text-sm text-slate-500">Loading users...</div>
        ) : (
          <div tabIndex={0} role="region" aria-labelledby="users-cap" className="table-wrapper">
            <table className="w-full border-collapse text-left text-sm">
              <caption id="users-cap" className="visually-hidden">Registered platform users</caption>
              <thead className="bg-slate-50 text-xs font-semibold text-slate-600 uppercase">
                <tr>
                  <th scope="col" className="px-4 py-3">Name</th>
                  <th scope="col" className="px-4 py-3">Email</th>
                  <th scope="col" className="px-4 py-3">Role</th>
                  <th scope="col" className="px-4 py-3">Identifier</th>
                  <th scope="col" className="px-4 py-3">Status</th>
                  <th scope="col" className="px-4 py-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {users.map((u) => (
                  <tr key={u.id} className="hover:bg-slate-50/70">
                    <td className="px-4 py-3 font-bold text-slate-900">{u.full_name}</td>
                    <td className="px-4 py-3 text-xs text-slate-600">{u.email}</td>
                    <td className="px-4 py-3">
                      <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-semibold capitalize text-slate-800">
                        {u.role}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-600">
                      {u.student_profile?.roll_number || u.staff_profile?.employee_code || '—'}
                    </td>
                    <td className="px-4 py-3">
                      <span
                        className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                          u.is_active ? 'bg-emerald-100 text-emerald-800' : 'bg-rose-100 text-rose-800'
                        }`}
                      >
                        {u.is_active ? 'Active' : 'Deactivated'}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-right">
                      {u.role !== 'admin' && (
                        <button
                          type="button"
                          onClick={() => toggleStatus(u)}
                          className="rounded-lg border border-slate-200 px-3 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-100"
                        >
                          {u.is_active ? 'Deactivate' : 'Activate'}
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <NativeDialog open={staffDialog} onClose={() => setStaffDialog(false)} title="Create Canteen Staff Account">
        <form onSubmit={handleCreateStaff} className="space-y-3.5">
          <div>
            <label htmlFor="st-name" className="mb-1 block text-xs font-semibold text-slate-700">Full Name</label>
            <input id="st-name" type="text" required value={staffForm.full_name} onChange={(e) => setStaffForm((p) => ({ ...p, full_name: e.target.value }))} className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm" />
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label htmlFor="st-email" className="mb-1 block text-xs font-semibold text-slate-700">Email</label>
              <input id="st-email" type="email" required value={staffForm.email} onChange={(e) => setStaffForm((p) => ({ ...p, email: e.target.value }))} className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm" />
            </div>
            <div>
              <label htmlFor="st-code" className="mb-1 block text-xs font-semibold text-slate-700">Employee Code</label>
              <input id="st-code" type="text" required value={staffForm.employee_code} onChange={(e) => setStaffForm((p) => ({ ...p, employee_code: e.target.value }))} placeholder="EMP-103" className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm uppercase" />
            </div>
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label htmlFor="st-counter" className="mb-1 block text-xs font-semibold text-slate-700">Counter Name</label>
              <input id="st-counter" type="text" required value={staffForm.counter_name} onChange={(e) => setStaffForm((p) => ({ ...p, counter_name: e.target.value }))} className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm" />
            </div>
            <div>
              <label htmlFor="st-shift" className="mb-1 block text-xs font-semibold text-slate-700">Shift</label>
              <input id="st-shift" type="text" required value={staffForm.shift} onChange={(e) => setStaffForm((p) => ({ ...p, shift: e.target.value }))} className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm" />
            </div>
          </div>
          <div>
            <label htmlFor="st-pwd" className="mb-1 block text-xs font-semibold text-slate-700">Initial Password (min 8 chars)</label>
            <input id="st-pwd" type="password" required minLength={8} value={staffForm.password} onChange={(e) => setStaffForm((p) => ({ ...p, password: e.target.value }))} className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm" />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setStaffDialog(false)} className="rounded-xl border border-slate-200 px-4 py-2 text-xs font-semibold">Cancel</button>
            <button type="submit" className="rounded-xl bg-teal-600 px-4 py-2 text-xs font-bold text-white">Create Staff</button>
          </div>
        </form>
      </NativeDialog>
    </div>
  );
}
