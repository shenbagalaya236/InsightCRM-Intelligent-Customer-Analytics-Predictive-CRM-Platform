import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { AlertTriangle, RefreshCw } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "@/services/api";
import { useAuthStore } from "@/store/authStore";
import { formatCurrency } from "@/utils/format";
import { Badge, Button, Card, CardHeader, ErrorBanner, Select, Skeleton } from "@/components/ui/Primitives";

export const CLVPage: React.FC = () => {
  const { user } = useAuthStore();
  const canWrite = user?.role !== "viewer";
  const [tier, setTier] = useState("");
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [training, setTraining] = useState(false);
  const [error, setError] = useState("");

  const load = async () => {
    setLoading(true);
    setError("");
    try {
      const res = await api.get("/clv/dashboard", { params: tier ? { tier } : {} });
      setData(res.data);
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to load CLV predictions");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [tier]);

  const retrain = async () => {
    setTraining(true);
    try {
      const { data: res } = await api.post("/clv/train");
      setData(res);
    } finally {
      setTraining(false);
    }
  };

  if (loading) return <Skeleton className="h-96" />;
  if (error || !data) return <ErrorBanner message={error || "Unavailable"} onRetry={load} />;

  const s = data.summary;

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Customer Lifetime Value (CLV) Prediction</h1>
          <p className="mt-1 text-sm text-slate-500">
            Scikit-learn regression forecasting 12-month customer value ({data.best_model} selected).
          </p>
        </div>
        <div className="flex gap-2">
          <Select value={tier} onChange={(e) => setTier(e.target.value)}>
            <option value="">All Value Tiers</option>
            <option value="high">High Value</option>
            <option value="medium">Medium Value</option>
            <option value="low">Low Value</option>
          </Select>
          {canWrite && (
            <Button onClick={retrain} disabled={training}>
              <RefreshCw className={`h-4 w-4 ${training ? "animate-spin" : ""}`} />
              {training ? "Retraining..." : "Retrain CLV Model"}
            </Button>
          )}
        </div>
      </div>

      {/* Disclaimer */}
      <div className="flex items-start gap-3 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-900">
        <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
        <span>{data.limitations}</span>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
        <Card className="p-4">
          <div className="text-xs text-slate-500">Avg Historical Value</div>
          <div className="mt-1 text-xl font-bold text-slate-900">{formatCurrency(s.avg_historical_value)}</div>
        </Card>
        <Card className="p-4">
          <div className="text-xs text-slate-500">Avg Projected 12m</div>
          <div className="mt-1 text-xl font-bold text-brand-700">{formatCurrency(s.avg_predicted_future_value)}</div>
        </Card>
        <Card className="p-4">
          <div className="text-xs text-slate-500">Avg Total Est. CLV</div>
          <div className="mt-1 text-xl font-bold text-slate-900">{formatCurrency(s.avg_total_clv)}</div>
        </Card>
        <Card className="p-4">
          <div className="text-xs text-slate-500">Total Projected 12m</div>
          <div className="mt-1 text-xl font-bold text-emerald-700">{formatCurrency(s.total_projected_12m_value)}</div>
        </Card>
        <Card className="p-4">
          <div className="text-xs text-slate-500">High-Value Accounts</div>
          <div className="mt-1 text-xl font-bold text-slate-900">{s.high_value_customers}</div>
        </Card>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader title="CLV Value Distribution" subtitle="Customer count across estimated CLV bands" />
          <div className="h-72 p-4">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.distribution}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="bucket" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="customers" fill="#1E3A8A" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card>
          <CardHeader title="CLV by Customer Segment" />
          <div className="h-72 p-4">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.by_segment} layout="vertical">
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis type="number" tick={{ fontSize: 11 }} />
                <YAxis type="category" dataKey="segment" width={140} tick={{ fontSize: 11 }} />
                <Tooltip formatter={(val: number) => formatCurrency(val)} />
                <Bar dataKey="avg_clv" name="Avg CLV" fill="#2563EB" radius={[0, 6, 6, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card>
          <CardHeader title="CLV by Geographic Region" />
          <div className="h-72 p-4">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.by_region}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="region" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip formatter={(val: number) => formatCurrency(val)} />
                <Bar dataKey="avg_clv" name="Avg CLV" fill="#0EA5E9" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card>
          <CardHeader title="CLV Cohort Trends" subtitle="Average historical vs. estimated CLV by signup month" />
          <div className="h-72 p-4">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={data.trends}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip formatter={(val: number) => formatCurrency(val)} />
                <Line type="monotone" dataKey="avg_clv" name="Total Est. CLV" stroke="#2563EB" strokeWidth={2.5} />
                <Line type="monotone" dataKey="avg_historical" name="Historical" stroke="#64748B" strokeWidth={2} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      {/* Regression Benchmarks */}
      <Card className="overflow-hidden">
        <CardHeader title="Regression Model Benchmark" subtitle="Evaluated using MAE, RMSE, and R²" />
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-200 bg-slate-50 uppercase text-slate-500">
              <tr>
                <th className="px-5 py-3">Regressor</th>
                <th className="px-5 py-3">MAE ($)</th>
                <th className="px-5 py-3">RMSE ($)</th>
                <th className="px-5 py-3">R² Score</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {data.model_comparisons.map((m: any) => (
                <tr key={m.model_name} className={m.model_name === data.best_model ? "bg-blue-50/50" : ""}>
                  <td className="px-5 py-3 font-semibold text-slate-900">
                    {m.model_name} {m.model_name === data.best_model && <Badge tone="blue">Selected</Badge>}
                  </td>
                  <td className="px-5 py-3">{formatCurrency(m.mae)}</td>
                  <td className="px-5 py-3">{formatCurrency(m.rmse)}</td>
                  <td className="px-5 py-3 font-semibold">{m.r2.toFixed(3)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      {/* High-Value Customers */}
      <Card className="overflow-hidden">
        <CardHeader title="Individual CLV Predictions" />
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-200 bg-slate-50 uppercase text-slate-500">
              <tr>
                <th className="px-5 py-3">Customer</th>
                <th className="px-5 py-3">Segment</th>
                <th className="px-5 py-3">Historical Value</th>
                <th className="px-5 py-3">Projected 12m</th>
                <th className="px-5 py-3">Total Est. CLV</th>
                <th className="px-5 py-3">Exp. Orders (12m)</th>
                <th className="px-5 py-3">Tier</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {data.customers.slice(0, 40).map((c: any) => (
                <tr key={c.customer_id} className="hover:bg-slate-50">
                  <td className="px-5 py-3">
                    <Link to={`/customers/${c.customer_id}`} className="font-semibold text-brand-700 hover:underline">
                      {c.name}
                    </Link>
                    <div className="text-[11px] text-slate-400">{c.region}</div>
                  </td>
                  <td className="px-5 py-3">{c.segment}</td>
                  <td className="px-5 py-3">{formatCurrency(c.historical_value)}</td>
                  <td className="px-5 py-3 font-medium text-brand-700">{formatCurrency(c.predicted_future_value)}</td>
                  <td className="px-5 py-3 font-bold text-slate-900">{formatCurrency(c.total_estimated_clv)}</td>
                  <td className="px-5 py-3">{c.expected_orders_next_12m}</td>
                  <td className="px-5 py-3">
                    <Badge tone={c.value_tier === "high" ? "green" : c.value_tier === "medium" ? "blue" : "slate"}>
                      {c.value_tier.toUpperCase()}
                    </Badge>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
};
