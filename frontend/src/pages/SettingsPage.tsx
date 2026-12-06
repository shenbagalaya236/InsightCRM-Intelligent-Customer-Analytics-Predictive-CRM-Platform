import React, { useEffect, useState } from "react";
import { api } from "@/services/api";
import { useAuthStore } from "@/store/authStore";
import { ROLE_DISPLAY } from "@/utils/format";
import { Button, Card, CardHeader, Input } from "@/components/ui/Primitives";

export const SettingsPage: React.FC = () => {
  const { user, setUser } = useAuthStore();
  const isAdmin = user?.role === "super_admin" || user?.role === "org_admin";

  const [profileForm, setProfileForm] = useState({
    full_name: user?.full_name || "",
    current_password: "",
    new_password: "",
  });
  const [orgForm, setOrgForm] = useState({ name: "", industry: "", plan: "" });
  const [msg, setMsg] = useState("");

  useEffect(() => {
    api.get("/organizations/current").then((res) => {
      setOrgForm({
        name: res.data.name || "",
        industry: res.data.industry || "",
        plan: res.data.plan || "",
      });
    });
  }, []);

  const saveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg("");
    try {
      const payload: Record<string, string> = { full_name: profileForm.full_name };
      if (profileForm.new_password) {
        payload.current_password = profileForm.current_password;
        payload.new_password = profileForm.new_password;
      }
      const { data } = await api.put("/auth/me", payload);
      setUser(data);
      setProfileForm((p) => ({ ...p, current_password: "", new_password: "" }));
      setMsg("Profile updated successfully.");
    } catch (err: any) {
      alert(err.response?.data?.detail || "Update failed");
    }
  };

  const saveOrg = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg("");
    try {
      await api.put("/organizations/current", {
        name: orgForm.name,
        industry: orgForm.industry,
      });
      setMsg("Organization settings saved.");
    } catch (err: any) {
      alert(err.response?.data?.detail || "Organization update failed");
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Settings & Profile</h1>
        <p className="mt-1 text-sm text-slate-500">Manage your personal credentials and organization configuration.</p>
      </div>

      {msg && (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs text-emerald-800">
          {msg}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader title="User Profile" subtitle={`Signed in as ${user?.email} (${ROLE_DISPLAY[user?.role || "viewer"]})`} />
          <form onSubmit={saveProfile} className="space-y-4 p-6">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">Full Name</label>
              <Input
                required
                value={profileForm.full_name}
                onChange={(e) => setProfileForm({ ...profileForm, full_name: e.target.value })}
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">Current Password (only to change password)</label>
              <Input
                type="password"
                value={profileForm.current_password}
                onChange={(e) => setProfileForm({ ...profileForm, current_password: e.target.value })}
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">New Password</label>
              <Input
                type="password"
                minLength={8}
                value={profileForm.new_password}
                onChange={(e) => setProfileForm({ ...profileForm, new_password: e.target.value })}
              />
            </div>
            <Button type="submit">Save Profile</Button>
          </form>
        </Card>

        <Card>
          <CardHeader title="Organization Settings" subtitle="Multi-tenant workspace configuration" />
          <form onSubmit={saveOrg} className="space-y-4 p-6">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">Organization Name</label>
              <Input
                disabled={!isAdmin}
                value={orgForm.name}
                onChange={(e) => setOrgForm({ ...orgForm, name: e.target.value })}
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">Industry</label>
              <Input
                disabled={!isAdmin}
                value={orgForm.industry}
                onChange={(e) => setOrgForm({ ...orgForm, industry: e.target.value })}
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">Plan Tier</label>
              <Input disabled value={orgForm.plan} />
            </div>
            {isAdmin && <Button type="submit">Update Organization</Button>}
          </form>
        </Card>
      </div>
    </div>
  );
};
