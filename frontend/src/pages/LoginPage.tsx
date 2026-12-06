import React, { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { BarChart3, Lock, Mail, ShieldCheck } from "lucide-react";
import { useAuthStore } from "@/store/authStore";
import { Button, Input } from "@/components/ui/Primitives";

const DEMO_ACCOUNTS = [
  { label: "Org Admin", email: "admin@insightcrm.demo" },
  { label: "Manager", email: "manager@insightcrm.demo" },
  { label: "Analyst", email: "analyst@insightcrm.demo" },
  { label: "Viewer", email: "viewer@insightcrm.demo" },
];

export const LoginPage: React.FC = () => {
  const { login, loading } = useAuthStore();
  const navigate = useNavigate();
  const [email, setEmail] = useState("admin@insightcrm.demo");
  const [password, setPassword] = useState("InsightDemo123!");
  const [error, setError] = useState("");

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      await login(email, password);
      navigate("/dashboard");
    } catch (err: any) {
      setError(err.response?.data?.detail || "Invalid credentials");
    }
  };

  return (
    <div className="grid min-h-screen lg:grid-cols-2">
      {/* Left Enterprise Brand Panel */}
      <div className="hidden flex-col justify-between bg-navy-950 p-12 text-white lg:flex">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-brand-600 shadow-lg">
            <BarChart3 className="h-6 w-6 text-white" />
          </div>
          <span className="text-xl font-bold tracking-tight">InsightCRM</span>
        </div>

        <div className="max-w-lg space-y-6">
          <div className="inline-flex items-center gap-2 rounded-full border border-brand-500/30 bg-brand-500/10 px-3 py-1 text-xs font-medium text-brand-100">
            <ShieldCheck className="h-3.5 w-3.5" />
            Enterprise Customer Analytics & ML Platform
          </div>
          <h1 className="text-4xl font-bold leading-tight tracking-tight">
            Turn Customer Data Into Business Decisions.
          </h1>
          <p className="text-base leading-relaxed text-slate-300">
            Monitor customer behaviour, evaluate RFM segments, track net revenue and cohorts,
            predict churn risk and lifetime value with Scikit-learn, and export executive reports.
          </p>
        </div>

        <div className="text-xs text-slate-400">
          Multi-tenant organization isolation • Role-based access control • Predictive ML pipelines
        </div>
      </div>

      {/* Right Sign-In Form */}
      <div className="flex items-center justify-center bg-slate-50 px-6 py-12">
        <div className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-8 shadow-elevated">
          <div className="mb-6">
            <h2 className="text-2xl font-bold text-slate-900">Sign in to InsightCRM</h2>
            <p className="mt-1 text-sm text-slate-500">Access your organization intelligence workspace</p>
          </div>

          {error && (
            <div className="mb-4 rounded-lg border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs text-rose-700">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="mb-1.5 block text-xs font-medium text-slate-700">Work Email</label>
              <div className="relative">
                <Mail className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
                <Input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="pl-9"
                  placeholder="you@company.com"
                />
              </div>
            </div>

            <div>
              <div className="mb-1.5 flex items-center justify-between">
                <label className="text-xs font-medium text-slate-700">Password</label>
                <Link to="/reset-password" className="text-xs font-medium text-brand-600 hover:underline">
                  Forgot password?
                </Link>
              </div>
              <div className="relative">
                <Lock className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
                <Input
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="pl-9"
                  placeholder="••••••••"
                />
              </div>
            </div>

            <Button type="submit" className="w-full" disabled={loading}>
              {loading ? "Signing in..." : "Sign In"}
            </Button>
          </form>

          <div className="mt-6 border-t border-slate-100 pt-5">
            <div className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              Quick Demo Credentials (Password: InsightDemo123!)
            </div>
            <div className="grid grid-cols-2 gap-2">
              {DEMO_ACCOUNTS.map((acc) => (
                <button
                  key={acc.email}
                  type="button"
                  onClick={() => {
                    setEmail(acc.email);
                    setPassword("InsightDemo123!");
                  }}
                  className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-left text-xs transition hover:border-brand-500 hover:bg-brand-50"
                >
                  <div className="font-semibold text-slate-800">{acc.label}</div>
                  <div className="truncate text-[10px] text-slate-500">{acc.email}</div>
                </button>
              ))}
            </div>
          </div>

          <p className="mt-6 text-center text-xs text-slate-500">
            New organization?{" "}
            <Link to="/register" className="font-semibold text-brand-600 hover:underline">
              Create an account
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
};
