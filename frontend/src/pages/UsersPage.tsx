import React, { useEffect, useState } from "react";
import { Plus, Trash2 } from "lucide-react";
import { api } from "@/services/api";
import { useAuthStore } from "@/store/authStore";
import type { User } from "@/types";
import { ROLE_DISPLAY, formatDate } from "@/utils/format";
import { Badge, Button, Card, CardHeader, ErrorBanner, Input, Modal, Select } from "@/components/ui/Primitives";

export const UsersPage: React.FC = () => {
  const { user: currentUser } = useAuthStore();
  const [users, setUsers] = useState<User[]>([]);
  const [auditLogs, setAuditLogs] = useState<any[]>([]);
  const [modalOpen, setModalOpen] = useState(false);
  const [error, setError] = useState("");
  const [form, setForm] = useState({ full_name: "", email: "", password: "", role: "analyst" });

  const load = async () => {
    setError("");
    try {
      const [uRes, aRes] = await Promise.all([api.get("/users"), api.get("/audit-logs?limit=20")]);
      setUsers(uRes.data);
      setAuditLogs(aRes.data);
    } catch (err: any) {
      setError(err.response?.data?.detail || "Access denied or failed to load users");
    }
  };

  useEffect(() => {
    load();
  }, []);

  const createUser = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.post("/users", form);
      setModalOpen(false);
      setForm({ full_name: "", email: "", password: "", role: "analyst" });
      load();
    } catch (err: any) {
      alert(err.response?.data?.detail || "Failed to create user");
    }
  };

  const updateRole = async (id: number, role: string) => {
    await api.put(`/users/${id}`, { role });
    load();
  };

  const toggleStatus = async (u: User) => {
    const next = u.status === "active" ? "suspended" : "active";
    await api.put(`/users/${u.id}`, { status: next });
    load();
  };

  const deleteUser = async (id: number) => {
    if (!confirm("Remove this user?")) return;
    await api.delete(`/users/${id}`);
    load();
  };

  if (error) return <ErrorBanner message={error} onRetry={load} />;

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">User Management & RBAC</h1>
          <p className="mt-1 text-sm text-slate-500">
            Manage organization members, role-based access permissions, and security audit logs.
          </p>
        </div>
        <Button onClick={() => setModalOpen(true)}>
          <Plus className="h-4 w-4" /> Invite User
        </Button>
      </div>

      <Card className="overflow-hidden">
        <CardHeader title="Team Members" />
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-200 bg-slate-50 uppercase text-slate-500">
              <tr>
                <th className="px-5 py-3">User</th>
                <th className="px-5 py-3">Organization</th>
                <th className="px-5 py-3">Role</th>
                <th className="px-5 py-3">Status</th>
                <th className="px-5 py-3">Last Login</th>
                <th className="px-5 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {users.map((u) => (
                <tr key={u.id}>
                  <td className="px-5 py-3">
                    <div className="font-semibold text-slate-900">{u.full_name}</div>
                    <div className="text-[11px] text-slate-500">{u.email}</div>
                  </td>
                  <td className="px-5 py-3 text-slate-600">{u.organization_name || u.organization_id}</td>
                  <td className="px-5 py-3">
                    <Select
                      value={u.role}
                      disabled={u.id === currentUser?.id}
                      onChange={(e) => updateRole(u.id, e.target.value)}
                      className="text-xs"
                    >
                      {currentUser?.role === "super_admin" && <option value="super_admin">Super Admin</option>}
                      <option value="org_admin">Organization Admin</option>
                      <option value="manager">Manager</option>
                      <option value="analyst">Analyst</option>
                      <option value="viewer">Viewer</option>
                    </Select>
                  </td>
                  <td className="px-5 py-3">
                    <button onClick={() => u.id !== currentUser?.id && toggleStatus(u)}>
                      <Badge tone={u.status === "active" ? "green" : "red"}>{u.status}</Badge>
                    </button>
                  </td>
                  <td className="px-5 py-3 text-slate-500">{formatDate(u.last_login)}</td>
                  <td className="px-5 py-3 text-right">
                    {u.id !== currentUser?.id && (
                      <button onClick={() => deleteUser(u.id)} className="text-slate-400 hover:text-rose-600">
                        <Trash2 className="h-4 w-4" />
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      <Card className="overflow-hidden">
        <CardHeader title="Recent Security Audit Logs" />
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-200 bg-slate-50 uppercase text-slate-500">
              <tr>
                <th className="px-5 py-3">Action</th>
                <th className="px-5 py-3">Resource</th>
                <th className="px-5 py-3">Details</th>
                <th className="px-5 py-3">Timestamp</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {auditLogs.map((l) => (
                <tr key={l.id}>
                  <td className="px-5 py-2.5 font-mono font-semibold text-slate-800">{l.action}</td>
                  <td className="px-5 py-2.5 text-slate-600">{l.resource_type} #{l.resource_id || "-"}</td>
                  <td className="px-5 py-2.5 font-mono text-[11px] text-slate-500">{l.details_json}</td>
                  <td className="px-5 py-2.5 text-slate-500">{formatDate(l.created_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      <Modal open={modalOpen} onClose={() => setModalOpen(false)} title="Create Organization User">
        <form onSubmit={createUser} className="space-y-4">
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">Full Name</label>
            <Input required value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">Email</label>
            <Input type="email" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">Temporary Password</label>
            <Input type="password" required minLength={8} value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">Role</label>
            <Select className="w-full" value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })}>
              {Object.entries(ROLE_DISPLAY)
                .filter(([k]) => currentUser?.role === "super_admin" || k !== "super_admin")
                .map(([k, v]) => (
                  <option key={k} value={k}>{v}</option>
                ))}
            </Select>
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setModalOpen(false)}>Cancel</Button>
            <Button type="submit">Create User</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
