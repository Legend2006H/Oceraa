import React, { useState, useEffect } from 'react';
import {
  Building,
  Users,
  UserPlus,
  Shield,
  GraduationCap,
  Briefcase,
  Search,
  CheckCircle,
  XCircle,
  Loader2,
  BookOpen,
} from 'lucide-react';
import { useApp } from '../../context/AppContext';
import { apiRequest } from '../../api/client';

interface AdminUserItem {
  id: string;
  institution_id: string;
  email: string;
  full_name: string;
  role: 'INSTITUTION_ADMIN' | 'TEACHER' | 'STUDENT';
  roll_number?: string | null;
  is_active: boolean;
  created_at: string;
}

export const AdminPortalView: React.FC = () => {
  const { authToken, courses, addToast } = useApp();

  const [users, setUsers] = useState<AdminUserItem[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [searchQuery, setSearchQuery] = useState<string>('');
  const [roleFilter, setRoleFilter] = useState<string>('ALL');

  // Add User Modal
  const [showAddModal, setShowAddModal] = useState<boolean>(false);
  const [newFullName, setNewFullName] = useState<string>('');
  const [newEmail, setNewEmail] = useState<string>('');
  const [newRole, setNewRole] = useState<'TEACHER' | 'STUDENT' | 'INSTITUTION_ADMIN'>('TEACHER');
  const [newRoll, setNewRoll] = useState<string>('');
  const [newPassword, setNewPassword] = useState<string>('password123');
  const [isCreating, setIsCreating] = useState<boolean>(false);

  const fetchUsers = async () => {
    setLoading(true);
    try {
      const data: AdminUserItem[] = await apiRequest('/auth/users', { method: 'GET' }, authToken);
      setUsers(data);
    } catch (err: any) {
      console.warn('Failed to load admin users from backend:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchUsers();
  }, [authToken]);

  const handleCreateUser = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newFullName.trim() || !newEmail.trim()) return;

    setIsCreating(true);
    try {
      const createdUser = await apiRequest(
        '/auth/users',
        {
          method: 'POST',
          body: JSON.stringify({
            full_name: newFullName.trim(),
            email: newEmail.trim().toLowerCase(),
            role: newRole,
            roll_number: newRole === 'STUDENT' ? newRoll.trim().toUpperCase() : null,
            password: newPassword.trim() || 'password123',
          }),
        },
        authToken
      );
      setUsers((prev) => [createdUser, ...prev]);
      addToast('success', `Created ${newRole} account for ${newFullName}`);
      setShowAddModal(false);
      setNewFullName('');
      setNewEmail('');
      setNewRoll('');
    } catch (err: any) {
      addToast('error', err?.message || 'Failed to create user account');
    } finally {
      setIsCreating(false);
    }
  };

  const filteredUsers = users.filter((u) => {
    const matchesSearch =
      u.full_name.toLowerCase().includes(searchQuery.toLowerCase()) ||
      u.email.toLowerCase().includes(searchQuery.toLowerCase()) ||
      (u.roll_number && u.roll_number.toLowerCase().includes(searchQuery.toLowerCase()));
    if (!matchesSearch) return false;

    if (roleFilter !== 'ALL' && u.role !== roleFilter) return false;
    return true;
  });

  const teacherCount = users.filter((u) => u.role === 'TEACHER').length;
  const studentCount = users.filter((u) => u.role === 'STUDENT').length;

  return (
    <div className="w-full h-full overflow-y-auto bg-[#0B0F19] p-6 lg:p-8 space-y-8 font-sans">
      {/* Top Banner */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-[#1E293B] pb-6">
        <div>
          <div className="flex items-center space-x-2 text-xs font-mono text-[#38BDF8] mb-1">
            <Building size={16} />
            <span>INSTITUTION GOVERNANCE & ACCESS CONTROL</span>
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-white flex items-center space-x-3">
            <span>Apex Institute of Technology</span>
            <span className="text-xs font-mono font-medium px-2 py-0.5 rounded bg-sky-500/20 text-[#38BDF8] border border-sky-500/30">
              Code: APEX
            </span>
          </h1>
          <p className="text-sm text-[#94A3B8] mt-1 max-w-3xl">
            Multi-tenant administrative console. Manage faculty accounts, student identity enrollments, course instructor assignments, and zero-trust RBAC boundaries.
          </p>
        </div>

        <button
          type="button"
          onClick={() => setShowAddModal(true)}
          className="flex items-center space-x-2 px-5 py-2.5 rounded-lg bg-[#2563EB] hover:bg-[#1D4ED8] text-white text-xs font-semibold transition shadow-lg shadow-blue-500/20 shrink-0"
        >
          <UserPlus size={15} />
          <span>Provision Account</span>
        </button>
      </div>

      {/* Metrics Row */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="p-4 rounded-xl bg-[#0F172A] border border-[#1E293B] flex items-center space-x-3.5">
          <div className="p-2.5 rounded-lg bg-sky-500/10 text-[#38BDF8] border border-sky-500/20">
            <Building size={20} />
          </div>
          <div>
            <p className="text-[11px] text-[#94A3B8] font-mono">Academic Tenant</p>
            <p className="text-base font-bold text-white">APEX-UNIV</p>
          </div>
        </div>

        <div className="p-4 rounded-xl bg-[#0F172A] border border-[#1E293B] flex items-center space-x-3.5">
          <div className="p-2.5 rounded-lg bg-blue-500/10 text-blue-400 border border-blue-500/20">
            <Shield size={20} />
          </div>
          <div>
            <p className="text-[11px] text-[#94A3B8] font-mono">Faculty Instructors</p>
            <p className="text-base font-bold text-white">{teacherCount || 1}</p>
          </div>
        </div>

        <div className="p-4 rounded-xl bg-[#0F172A] border border-[#1E293B] flex items-center space-x-3.5">
          <div className="p-2.5 rounded-lg bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
            <GraduationCap size={20} />
          </div>
          <div>
            <p className="text-[11px] text-[#94A3B8] font-mono">Enrolled Students</p>
            <p className="text-base font-bold text-white">{studentCount || 4}</p>
          </div>
        </div>

        <div className="p-4 rounded-xl bg-[#0F172A] border border-[#1E293B] flex items-center space-x-3.5">
          <div className="p-2.5 rounded-lg bg-purple-500/10 text-purple-400 border border-purple-500/20">
            <BookOpen size={20} />
          </div>
          <div>
            <p className="text-[11px] text-[#94A3B8] font-mono">Active Courses</p>
            <p className="text-base font-bold text-white">{courses.length || 1}</p>
          </div>
        </div>
      </div>

      {/* User Accounts Management Section */}
      <div className="bg-[#0F172A] border border-[#1E293B] rounded-2xl overflow-hidden shadow-xl">
        <div className="p-4 border-b border-[#1E293B] flex flex-col md:flex-row md:items-center justify-between gap-3">
          <div className="flex items-center space-x-2">
            <Users size={16} className="text-[#38BDF8]" />
            <h2 className="text-sm font-bold text-white tracking-tight">Institutional Accounts Directory</h2>
            <span className="px-2 py-0.5 rounded-full bg-[#1E293B] text-[10px] font-mono text-[#94A3B8]">
              {filteredUsers.length} Users
            </span>
          </div>

          <div className="flex items-center space-x-3">
            {/* Search */}
            <div className="relative">
              <Search size={14} className="absolute left-3 top-2.5 text-[#64748B]" />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search by name, email, roll..."
                className="bg-[#0B0F19] border border-[#1E293B] rounded-lg pl-8 pr-3 py-1.5 text-xs text-white placeholder-[#475569] focus:outline-none focus:border-[#2563EB] w-56"
              />
            </div>

            {/* Role Filter */}
            <div className="flex items-center bg-[#0B0F19] p-1 rounded-lg border border-[#1E293B] text-xs">
              {(['ALL', 'TEACHER', 'STUDENT', 'INSTITUTION_ADMIN'] as const).map((r) => (
                <button
                  key={r}
                  type="button"
                  onClick={() => setRoleFilter(r)}
                  className={`px-2.5 py-1 rounded-md text-[11px] font-mono transition ${
                    roleFilter === r
                      ? 'bg-[#2563EB] text-white shadow'
                      : 'text-[#94A3B8] hover:text-white'
                  }`}
                >
                  {r === 'INSTITUTION_ADMIN' ? 'ADMIN' : r}
                </button>
              ))}
            </div>
          </div>
        </div>

        {/* Users Table */}
        <div className="overflow-x-auto">
          {loading ? (
            <div className="p-12 flex flex-col items-center justify-center space-y-2 text-[#64748B]">
              <Loader2 size={24} className="animate-spin text-[#38BDF8]" />
              <span className="text-xs font-mono">Loading institutional accounts...</span>
            </div>
          ) : filteredUsers.length === 0 ? (
            <div className="p-12 text-center text-xs text-[#64748B] font-mono">
              No institutional accounts matching criteria.
            </div>
          ) : (
            <table className="w-full text-left text-xs text-[#94A3B8]">
              <thead className="bg-[#0B0F19]/60 text-[10px] font-mono uppercase tracking-wider text-[#64748B] border-b border-[#1E293B]">
                <tr>
                  <th className="px-4 py-3">Account Name & Email</th>
                  <th className="px-4 py-3">System Role</th>
                  <th className="px-4 py-3">Roll / Reg No</th>
                  <th className="px-4 py-3">Tenant ID</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Created</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#1E293B]">
                {filteredUsers.map((u) => (
                  <tr key={u.id} className="hover:bg-[#1E293B]/40 transition">
                    <td className="px-4 py-3.5">
                      <div className="font-semibold text-white">{u.full_name}</div>
                      <div className="text-[11px] font-mono text-[#64748B]">{u.email}</div>
                    </td>
                    <td className="px-4 py-3.5">
                      <span
                        className={`inline-flex items-center space-x-1 px-2 py-0.5 rounded text-[10px] font-mono border ${
                          u.role === 'INSTITUTION_ADMIN'
                            ? 'bg-amber-500/10 text-amber-300 border-amber-500/20'
                            : u.role === 'TEACHER'
                            ? 'bg-blue-500/10 text-blue-300 border-blue-500/20'
                            : 'bg-emerald-500/10 text-emerald-300 border-emerald-500/20'
                        }`}
                      >
                        {u.role === 'INSTITUTION_ADMIN' ? (
                          <Shield size={10} />
                        ) : u.role === 'TEACHER' ? (
                          <Briefcase size={10} />
                        ) : (
                          <GraduationCap size={10} />
                        )}
                        <span>{u.role}</span>
                      </span>
                    </td>
                    <td className="px-4 py-3.5 font-mono text-white">
                      {u.roll_number || <span className="text-[#475569]">—</span>}
                    </td>
                    <td className="px-4 py-3.5 font-mono text-[10px] text-[#64748B] truncate max-w-xs">
                      {u.institution_id}
                    </td>
                    <td className="px-4 py-3.5">
                      {u.is_active ? (
                        <span className="flex items-center space-x-1 text-emerald-400 font-mono text-[11px]">
                          <CheckCircle size={12} />
                          <span>Active</span>
                        </span>
                      ) : (
                        <span className="flex items-center space-x-1 text-rose-400 font-mono text-[11px]">
                          <XCircle size={12} />
                          <span>Inactive</span>
                        </span>
                      )}
                    </td>
                    <td className="px-4 py-3.5 font-mono text-[11px] text-[#64748B]">
                      {new Date(u.created_at).toLocaleDateString()}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </div>

      {/* Provision Account Modal */}
      {showAddModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 backdrop-blur-sm p-4">
          <div className="w-full max-w-md bg-[#0F172A] border border-[#1E293B] rounded-2xl shadow-2xl overflow-hidden">
            <div className="flex items-center justify-between px-6 py-4 border-b border-[#1E293B] bg-[#0B0F19]/60">
              <div className="flex items-center space-x-2">
                <UserPlus size={16} className="text-[#38BDF8]" />
                <h3 className="text-sm font-bold text-white">Provision Institutional Account</h3>
              </div>
              <button
                type="button"
                onClick={() => setShowAddModal(false)}
                className="text-[#64748B] hover:text-white"
              >
                ✕
              </button>
            </div>

            <form onSubmit={handleCreateUser} className="p-6 space-y-4">
              <div>
                <label className="block text-[11px] font-mono text-[#94A3B8] uppercase mb-1">
                  Full Legal Name
                </label>
                <input
                  type="text"
                  required
                  value={newFullName}
                  onChange={(e) => setNewFullName(e.target.value)}
                  placeholder="e.g. Dr. Anita Roy"
                  className="w-full bg-[#0B0F19] border border-[#1E293B] rounded-lg px-3 py-2 text-xs text-white focus:outline-none focus:border-[#2563EB]"
                />
              </div>

              <div>
                <label className="block text-[11px] font-mono text-[#94A3B8] uppercase mb-1">
                  Institutional Email
                </label>
                <input
                  type="email"
                  required
                  value={newEmail}
                  onChange={(e) => setNewEmail(e.target.value)}
                  placeholder="e.g. anita.roy@apex.edu"
                  className="w-full bg-[#0B0F19] border border-[#1E293B] rounded-lg px-3 py-2 text-xs text-white focus:outline-none focus:border-[#2563EB]"
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-[11px] font-mono text-[#94A3B8] uppercase mb-1">
                    System Role
                  </label>
                  <select
                    value={newRole}
                    onChange={(e) => setNewRole(e.target.value as any)}
                    className="w-full bg-[#0B0F19] border border-[#1E293B] rounded-lg px-3 py-2 text-xs text-white focus:outline-none focus:border-[#2563EB]"
                  >
                    <option value="TEACHER">Teacher</option>
                    <option value="STUDENT">Student</option>
                    <option value="INSTITUTION_ADMIN">Admin</option>
                  </select>
                </div>

                {newRole === 'STUDENT' && (
                  <div>
                    <label className="block text-[11px] font-mono text-[#94A3B8] uppercase mb-1">
                      Roll Number
                    </label>
                    <input
                      type="text"
                      required
                      value={newRoll}
                      onChange={(e) => setNewRoll(e.target.value)}
                      placeholder="e.g. 21CS099"
                      className="w-full bg-[#0B0F19] border border-[#1E293B] rounded-lg px-3 py-2 text-xs text-white focus:outline-none focus:border-[#2563EB]"
                    />
                  </div>
                )}
              </div>

              <div>
                <label className="block text-[11px] font-mono text-[#94A3B8] uppercase mb-1">
                  Temporary Password
                </label>
                <input
                  type="password"
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  placeholder="Default: password123"
                  className="w-full bg-[#0B0F19] border border-[#1E293B] rounded-lg px-3 py-2 text-xs text-white focus:outline-none focus:border-[#2563EB]"
                />
              </div>

              <div className="flex items-center justify-end space-x-3 pt-3 border-t border-[#1E293B]">
                <button
                  type="button"
                  onClick={() => setShowAddModal(false)}
                  className="px-4 py-2 rounded-lg text-xs text-[#94A3B8] hover:text-white"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={isCreating}
                  className="flex items-center space-x-1.5 px-5 py-2 rounded-lg bg-[#2563EB] hover:bg-[#1D4ED8] disabled:opacity-50 text-white text-xs font-semibold shadow"
                >
                  {isCreating ? <Loader2 size={13} className="animate-spin" /> : <UserPlus size={13} />}
                  <span>Save Account</span>
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
