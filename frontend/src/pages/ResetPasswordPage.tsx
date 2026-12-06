import React, { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "@/services/api";
import { Button, Input } from "@/components/ui/Primitives";

export const ResetPasswordPage: React.FC = () => {
  const [email, setEmail] = useState("");
  const [token, setToken] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  const requestReset = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setMessage("");
    try {
      const { data } = await api.post("/auth/forgot-password", { email });
      setMessage(data.message);
      if (data.reset_token_preview) {
        setToken(data.reset_token_preview);
      }
    } catch (err: any) {
      setError(err.response?.data?.detail || "Request failed");
    }
  };

  const confirmReset = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setMessage("");
    try {
      const { data } = await api.post("/auth/reset-password", {
        token,
        new_password: newPassword,
      });
      setMessage(data.message);
    } catch (err: any) {
      setError(err.response?.data?.detail || "Reset failed");
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-50 px-4 py-12">
      <div className="w-full max-w-md space-y-6 rounded-2xl border border-slate-200 bg-white p-8 shadow-elevated">
        <div>
          <h2 className="text-xl font-bold text-slate-900">Reset Password</h2>
          <p className="mt-1 text-xs text-slate-500">Request a reset token and set a new password</p>
        </div>

        {message && (
          <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-3.5 py-2.5 text-xs text-emerald-700">
            {message}
          </div>
        )}
        {error && (
          <div className="rounded-lg border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs text-rose-700">
            {error}
          </div>
        )}

        <form onSubmit={requestReset} className="space-y-3 border-b border-slate-100 pb-5">
          <label className="block text-xs font-medium text-slate-700">1. Account Email</label>
          <Input
            type="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="you@company.com"
          />
          <Button type="submit" variant="outline" size="sm">
            Generate Reset Token
          </Button>
        </form>

        <form onSubmit={confirmReset} className="space-y-3">
          <label className="block text-xs font-medium text-slate-700">2. Reset Token</label>
          <Input required value={token} onChange={(e) => setToken(e.target.value)} placeholder="Paste token" />
          <label className="block text-xs font-medium text-slate-700">3. New Password</label>
          <Input
            type="password"
            required
            minLength={8}
            value={newPassword}
            onChange={(e) => setNewPassword(e.target.value)}
            placeholder="Minimum 8 characters"
          />
          <Button type="submit" className="w-full">
            Update Password
          </Button>
        </form>

        <p className="text-center text-xs text-slate-500">
          <Link to="/login" className="font-semibold text-brand-600 hover:underline">
            Back to Sign In
          </Link>
        </p>
      </div>
    </div>
  );
};
