import { useCallback, useEffect, useState } from "react";
import { Shield, UserCheck, UserPlus, UserX } from "lucide-react";
import { ConfirmDialog } from "../../components/common/ConfirmDialog";
import { Modal } from "../../components/common/Modal";
import { PageHeader } from "../../components/common/StateViews";
import { StatusBadge } from "../../components/common/StatusBadge";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { authService } from "../../services/authService";
import { organizationService } from "../../services/organizationService";
import { extractErrorMessage } from "../../utils/formatters";

const ASSIGNABLE_ROLES = [
  { code: "COMPANY_ADMIN", label: "Company Admin", description: "Full access to organization settings, team & data" },
  { code: "MANAGER", label: "Manager", description: "Manage catalog, inventory, suppliers, customers & orders" },
  { code: "EMPLOYEE", label: "Employee", description: "Create orders, manage customers & view stock" },
  { code: "BUSINESS_ANALYST", label: "Business Analyst", description: "BI analytics, ML forecasting & report exports" },
];

const EMPTY_NEW_USER = {
  first_name: "",
  last_name: "",
  email: "",
  password: "",
  job_title: "",
  roles: ["EMPLOYEE"],
};

export function SettingsPage() {
  const { user, organization, hasRole, refreshSession } = useAuth();
  const toast = useToast();
  const isAdmin = hasRole("COMPANY_ADMIN");

  const [profile, setProfile] = useState({ first_name: "", last_name: "", phone: "", job_title: "" });
  const [orgForm, setOrgForm] = useState({ name: "", currency: "USD", timezone: "UTC", email: "", phone: "" });
  const [users, setUsers] = useState([]);

  const [addModalOpen, setAddModalOpen] = useState(false);
  const [newUserForm, setNewUserForm] = useState(EMPTY_NEW_USER);
  const [savingUser, setSavingUser] = useState(false);

  const [roleTarget, setRoleTarget] = useState(null);
  const [selectedRoles, setSelectedRoles] = useState([]);
  const [savingRoles, setSavingRoles] = useState(false);

  const [statusTarget, setStatusTarget] = useState(null);
  const [togglingStatus, setTogglingStatus] = useState(false);

  const loadUsers = useCallback(() => {
    if (!isAdmin) return;
    organizationService
      .listUsers({ page_size: 50 })
      .then((r) => setUsers(r.data || []))
      .catch(() => {});
  }, [isAdmin]);

  useEffect(() => {
    if (user) {
      setProfile({
        first_name: user.first_name || "",
        last_name: user.last_name || "",
        phone: user.phone || "",
        job_title: user.job_title || "",
      });
    }
    if (organization) {
      setOrgForm({
        name: organization.name || "",
        currency: organization.currency || "USD",
        timezone: organization.timezone || "UTC",
        email: organization.email || "",
        phone: organization.phone || "",
      });
    }
    loadUsers();
  }, [user, organization, loadUsers]);

  const handleProfileSave = async (e) => {
    e.preventDefault();
    try {
      await authService.updateMe(profile);
      await refreshSession();
      toast.success("Profile updated.");
    } catch (err) {
      toast.error(extractErrorMessage(err));
    }
  };

  const handleOrgSave = async (e) => {
    e.preventDefault();
    try {
      await organizationService.updateCurrent(orgForm);
      await refreshSession();
      toast.success("Organization settings updated.");
    } catch (err) {
      toast.error(extractErrorMessage(err));
    }
  };

  const toggleRoleInList = (currentList, code) => {
    if (currentList.includes(code)) {
      return currentList.filter((r) => r !== code);
    }
    return [...currentList, code];
  };

  const handleCreateUser = async (e) => {
    e.preventDefault();
    if (newUserForm.roles.length === 0) {
      toast.error("Select at least one role for the new team member.");
      return;
    }
    setSavingUser(true);
    try {
      await organizationService.createUser(newUserForm);
      toast.success("Team member added.");
      setNewUserForm(EMPTY_NEW_USER);
      setAddModalOpen(false);
      loadUsers();
    } catch (err) {
      toast.error(extractErrorMessage(err));
    } finally {
      setSavingUser(false);
    }
  };

  const openRoleModal = (member) => {
    setRoleTarget(member);
    setSelectedRoles(member.roles || []);
  };

  const handleSaveRoles = async (e) => {
    e.preventDefault();
    if (!roleTarget) return;
    if (selectedRoles.length === 0) {
      toast.error("User must retain at least one role. Deactivate the user instead to revoke all access.");
      return;
    }
    setSavingRoles(true);
    try {
      await organizationService.assignRoles(roleTarget.id, selectedRoles);
      toast.success(`Updated roles for ${roleTarget.full_name}.`);
      setRoleTarget(null);
      loadUsers();
    } catch (err) {
      toast.error(extractErrorMessage(err));
    } finally {
      setSavingRoles(false);
    }
  };

  const handleToggleActive = async () => {
    if (!statusTarget) return;
    setTogglingStatus(true);
    try {
      const nextActive = !statusTarget.is_active;
      await organizationService.updateUser(statusTarget.id, { is_active: nextActive });
      toast.success(
        `${statusTarget.full_name} has been ${nextActive ? "activated" : "deactivated"}.`
      );
      setStatusTarget(null);
      loadUsers();
    } catch (err) {
      toast.error(extractErrorMessage(err));
    } finally {
      setTogglingStatus(false);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader title="Workspace Settings" subtitle="Manage your user profile, organization preferences, and team roles" />

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <form onSubmit={handleProfileSave} className="glass-card p-6 space-y-4">
          <h2 className="text-base font-semibold text-white">Your Profile</h2>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-200">First Name</label>
              <input type="text" required value={profile.first_name} onChange={(e) => setProfile({ ...profile, first_name: e.target.value })} className="w-full rounded-lg border border-white/15 px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-200">Last Name</label>
              <input type="text" required value={profile.last_name} onChange={(e) => setProfile({ ...profile, last_name: e.target.value })} className="w-full rounded-lg border border-white/15 px-3 py-2 text-sm" />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-200">Job Title</label>
              <input type="text" value={profile.job_title} onChange={(e) => setProfile({ ...profile, job_title: e.target.value })} className="w-full rounded-lg border border-white/15 px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-200">Phone</label>
              <input type="text" value={profile.phone} onChange={(e) => setProfile({ ...profile, phone: e.target.value })} className="w-full rounded-lg border border-white/15 px-3 py-2 text-sm" />
            </div>
          </div>
          <button type="submit" className="rounded-lg bg-cyan-600 px-4 py-2 text-sm font-medium text-white hover:bg-cyan-500">
            Save Profile
          </button>
        </form>

        {isAdmin && (
          <form onSubmit={handleOrgSave} className="glass-card p-6 space-y-4">
            <h2 className="text-base font-semibold text-white">Organization Settings</h2>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-200">Organization Name</label>
                <input type="text" required value={orgForm.name} onChange={(e) => setOrgForm({ ...orgForm, name: e.target.value })} className="w-full rounded-lg border border-white/15 px-3 py-2 text-sm" />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-200">Currency</label>
                <select value={orgForm.currency} onChange={(e) => setOrgForm({ ...orgForm, currency: e.target.value })} className="w-full rounded-lg border border-white/15 px-3 py-2 text-sm">
                  <option value="USD">USD</option>
                  <option value="EUR">EUR</option>
                  <option value="GBP">GBP</option>
                  <option value="INR">INR</option>
                </select>
              </div>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-200">Contact Email</label>
                <input type="email" value={orgForm.email} onChange={(e) => setOrgForm({ ...orgForm, email: e.target.value })} className="w-full rounded-lg border border-white/15 px-3 py-2 text-sm" />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-200">Timezone</label>
                <input type="text" value={orgForm.timezone} onChange={(e) => setOrgForm({ ...orgForm, timezone: e.target.value })} className="w-full rounded-lg border border-white/15 px-3 py-2 text-sm" />
              </div>
            </div>
            <button type="submit" className="rounded-lg bg-cyan-600 px-4 py-2 text-sm font-medium text-white hover:bg-cyan-500">
              Update Organization
            </button>
          </form>
        )}
      </div>

      {isAdmin && (
        <div className="glass-card p-6">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-base font-semibold text-white">Team Members & Roles</h2>
              <p className="text-xs text-slate-400">Add members, update or remove roles, or deactivate user access</p>
            </div>
            <button
              type="button"
              onClick={() => setAddModalOpen(true)}
              className="inline-flex items-center gap-2 rounded-lg bg-cyan-600 px-3.5 py-2 text-sm font-medium text-white hover:bg-cyan-500"
            >
              <UserPlus className="h-4 w-4" /> Add Member
            </button>
          </div>

          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-white/10 text-left text-sm">
              <thead className="text-xs uppercase text-slate-400">
                <tr>
                  <th className="py-2 pr-4">Name</th>
                  <th className="py-2 pr-4">Email</th>
                  <th className="py-2 pr-4">Roles</th>
                  <th className="py-2 pr-4">Status</th>
                  <th className="py-2 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/10">
                {users.map((u) => {
                  const isSelf = u.id === user?.id;
                  return (
                    <tr key={u.id}>
                      <td className="py-2.5 pr-4 font-medium text-white">
                        {u.full_name}
                        {isSelf && <span className="ml-2 text-xs text-slate-400">(You)</span>}
                      </td>
                      <td className="py-2.5 pr-4 text-slate-300">{u.email}</td>
                      <td className="py-2.5 pr-4">
                        <div className="flex flex-wrap gap-1.5">
                          {(u.roles || []).map((role) => (
                            <span
                              key={role}
                              className="rounded-md border border-white/15 bg-white/5 px-2 py-0.5 text-xs font-medium text-slate-200"
                            >
                              {role.replace(/_/g, " ")}
                            </span>
                          ))}
                        </div>
                      </td>
                      <td className="py-2.5 pr-4">
                        <StatusBadge value={u.is_active ? "ACTIVE" : "INACTIVE"} />
                      </td>
                      <td className="py-2.5 text-right">
                        <div className="inline-flex items-center gap-2">
                          <button
                            type="button"
                            onClick={() => openRoleModal(u)}
                            className="inline-flex items-center gap-1 rounded-md border border-white/15 bg-white/10 px-2.5 py-1 text-xs font-medium text-slate-200 hover:bg-white/10"
                          >
                            <Shield className="h-3.5 w-3.5" /> Manage Roles
                          </button>
                          {!isSelf && (
                            <button
                              type="button"
                              onClick={() => setStatusTarget(u)}
                              className={`inline-flex items-center gap-1 rounded-md border px-2.5 py-1 text-xs font-medium ${
                                u.is_active
                                  ? "border-rose-400/30 bg-rose-500/15 text-rose-300 hover:bg-rose-100"
                                  : "border-emerald-400/30 bg-emerald-500/15 text-emerald-300 hover:bg-emerald-100"
                              }`}
                            >
                              {u.is_active ? (
                                <>
                                  <UserX className="h-3.5 w-3.5" /> Deactivate
                                </>
                              ) : (
                                <>
                                  <UserCheck className="h-3.5 w-3.5" /> Activate
                                </>
                              )}
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <Modal open={addModalOpen} onClose={() => setAddModalOpen(false)} title="Add Team Member">
        <form onSubmit={handleCreateUser} className="space-y-4">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-200">First Name</label>
              <input type="text" required value={newUserForm.first_name} onChange={(e) => setNewUserForm({ ...newUserForm, first_name: e.target.value })} className="w-full rounded-lg border border-white/15 px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-200">Last Name</label>
              <input type="text" required value={newUserForm.last_name} onChange={(e) => setNewUserForm({ ...newUserForm, last_name: e.target.value })} className="w-full rounded-lg border border-white/15 px-3 py-2 text-sm" />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-200">Email</label>
              <input type="email" required value={newUserForm.email} onChange={(e) => setNewUserForm({ ...newUserForm, email: e.target.value })} className="w-full rounded-lg border border-white/15 px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-200">Job Title</label>
              <input type="text" value={newUserForm.job_title} onChange={(e) => setNewUserForm({ ...newUserForm, job_title: e.target.value })} className="w-full rounded-lg border border-white/15 px-3 py-2 text-sm" />
            </div>
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-200">Temporary Password (min 8 chars)</label>
            <input type="password" required minLength={8} value={newUserForm.password} onChange={(e) => setNewUserForm({ ...newUserForm, password: e.target.value })} className="w-full rounded-lg border border-white/15 px-3 py-2 text-sm" />
          </div>
          <div>
            <label className="mb-1.5 block text-xs font-medium text-slate-200">Assign Roles</label>
            <div className="space-y-2">
              {ASSIGNABLE_ROLES.map((r) => (
                <label key={r.code} className="flex items-start gap-2.5 rounded-lg border border-white/15 p-2.5 text-xs hover:bg-white/10 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={newUserForm.roles.includes(r.code)}
                    onChange={() =>
                      setNewUserForm({
                        ...newUserForm,
                        roles: toggleRoleInList(newUserForm.roles, r.code),
                      })
                    }
                    className="mt-0.5 rounded border-white/15"
                  />
                  <div>
                    <p className="font-semibold text-white">{r.label}</p>
                    <p className="text-slate-400">{r.description}</p>
                  </div>
                </label>
              ))}
            </div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setAddModalOpen(false)} className="rounded-lg border border-white/15 px-4 py-2 text-sm">
              Cancel
            </button>
            <button type="submit" disabled={savingUser} className="rounded-lg bg-cyan-600 px-4 py-2 text-sm font-medium text-white disabled:opacity-50">
              {savingUser ? "Creating..." : "Create Member"}
            </button>
          </div>
        </form>
      </Modal>

      <Modal
        open={Boolean(roleTarget)}
        onClose={() => setRoleTarget(null)}
        title={`Manage Roles: ${roleTarget?.full_name || ""}`}
      >
        <form onSubmit={handleSaveRoles} className="space-y-4">
          <p className="text-xs text-slate-400">
            Check or uncheck roles below to assign or remove access for <strong>{roleTarget?.email}</strong>. At least one role must remain selected.
          </p>
          <div className="space-y-2">
            {ASSIGNABLE_ROLES.map((r) => (
              <label key={r.code} className="flex items-start gap-2.5 rounded-lg border border-white/15 p-2.5 text-xs hover:bg-white/10 cursor-pointer">
                <input
                  type="checkbox"
                  checked={selectedRoles.includes(r.code)}
                  onChange={() => setSelectedRoles((prev) => toggleRoleInList(prev, r.code))}
                  className="mt-0.5 rounded border-white/15"
                />
                <div>
                  <p className="font-semibold text-white">{r.label}</p>
                  <p className="text-slate-400">{r.description}</p>
                </div>
              </label>
            ))}
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setRoleTarget(null)} className="rounded-lg border border-white/15 px-4 py-2 text-sm">
              Cancel
            </button>
            <button type="submit" disabled={savingRoles} className="rounded-lg bg-cyan-600 px-4 py-2 text-sm font-medium text-white disabled:opacity-50">
              {savingRoles ? "Saving..." : "Save Roles"}
            </button>
          </div>
        </form>
      </Modal>

      <ConfirmDialog
        open={Boolean(statusTarget)}
        onClose={() => setStatusTarget(null)}
        onConfirm={handleToggleActive}
        title={statusTarget?.is_active ? "Deactivate User" : "Activate User"}
        message={
          statusTarget?.is_active
            ? `Revoke login and API access for ${statusTarget?.full_name} (${statusTarget?.email})?`
            : `Restore login and API access for ${statusTarget?.full_name} (${statusTarget?.email})?`
        }
        confirmLabel={statusTarget?.is_active ? "Deactivate" : "Activate"}
        danger={Boolean(statusTarget?.is_active)}
        loading={togglingStatus}
      />
    </div>
  );
}
