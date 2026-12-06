import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Download, RefreshCw } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "@/services/api";
import { useAuthStore } from "@/store/authStore";
import { formatCurrency } from "@/utils/format";
import { Badge, Button, Card, CardHeader, ErrorBanner, Select, Skeleton } from "@/components/ui/Primitives";

const COLORS = ["#1E3A8A", "#2563EB", "#0EA5E9", "#10B981", "#F59E0B", "#6366F1", "#EC4899", "#8B5CF6", "#14B8A6", "#64748B"];

export const SegmentationPage: React.FC = () => {
  const { user } = useAuthStore();
  const canWrite = user?.role !== "viewer";
  const [data, setData] = useState<any>(null);
  const [selectedSegment, setSelectedSegment] = useState("");
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");

  const load = async () => {
    setLoading(true);
    setError("");
    try {
      const res = await api.get("/segmentation", {
        params: selectedSegment ? { segment: selectedSegment } : {},
      });
      setData(res.data);
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to load RFM segmentation");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [selectedSegment]);

  const recalculate = async () => {
    setRunning(true);
    try {
      const res = await api.post("/segmentation/recalculate");
      setData(res.data);
    } finally {
      setRunning(false);
    }
  };

  const exportCsv = async () => {
    const res = await api.get("/segmentation/export/csv", {
      params: selectedSegment ? { segment: selectedSegment } : {},
      responseType: "blob",
    });
    const url = URL.createObjectURL(res.data);
    const a = document.createElement("a");
    a.href = url;
    a.download = "insightcrm_segments.csv";
    a.click();
    URL.revokeObjectURL(url);
  };

  if (loading) return <Skeleton className="h-96" />;
  if (error || !data) return <ErrorBanner message={error || "Unavailable"} onRetry={load} />;

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">RFM Customer Segmentation</h1>
          <p className="mt-1 text-sm text-slate-500">
            Pandas-powered Recency, Frequency & Monetary scoring across {data.processed} customers.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Select value={selectedSegment} onChange={(e) => setSelectedSegment(e.target.value)}>
            <option value="">All 10 Segments</option>
            {data.summary.map((s: any) => (
              <option key={s.segment} value={s.segment}>
                {s.segment} ({s.customer_count})
              </option>
            ))}
          </Select>
          <Button variant="outline" onClick={exportCsv}>
            <Download className="h-4 w-4" /> Export CSV
          </Button>
          {canWrite && (
            <Button onClick={recalculate} disabled={running}>
              <RefreshCw className={`h-4 w-4 ${running ? "animate-spin" : ""}`} />
              {running ? "Recalculating..." : "Recalculate RFM"}
            </Button>
          )}
        </div>
      </div>

      {/* Visualizations */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader title="Customer Segment Share" subtitle="Donut breakdown of active RFM groups" />
          <div className="h-72 p-4">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={data.summary} dataKey="customer_count" nameKey="segment" innerRadius={55} outerRadius={90}>
                  {data.summary.map((_: any, i: number) => (
                    <Cell key={i} fill={COLORS[i % COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card>
          <CardHeader title="Segment Revenue Comparison" subtitle="Cumulative monetary value by segment" />
          <div className="h-72 p-4">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.summary} layout="vertical">
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis type="number" tick={{ fontSize: 11 }} />
                <YAxis type="category" dataKey="segment" width={145} tick={{ fontSize: 11 }} />
                <Tooltip formatter={(val: number) => formatCurrency(val)} />
                <Bar dataKey="total_revenue" fill="#2563EB" radius={[0, 6, 6, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card>
          <CardHeader title="RFM Score Distribution (1-5)" subtitle="Count of customers across Recency, Frequency, Monetary quintiles" />
          <div className="h-72 p-4">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.rfm_distribution}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="score" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="recency" name="Recency" fill="#1E3A8A" />
                <Bar dataKey="frequency" name="Frequency" fill="#2563EB" />
                <Bar dataKey="monetary" name="Monetary" fill="#10B981" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card>
          <CardHeader title="Segment Growth Trends" subtitle="Top segments by customer cohort month" />
          <div className="h-72 p-4">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={data.growth_trends}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                {(data.top_segments || []).map((segName: string, i: number) => (
                  <Line key={segName} type="monotone" dataKey={segName} stroke={COLORS[i % COLORS.length]} strokeWidth={2} />
                ))}
              </LineChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      {/* Segment Comparison Table */}
      <Card className="overflow-hidden">
        <CardHeader title="Segment Comparison" subtitle="Click any segment to filter customer records below" />
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-200 bg-slate-50 uppercase text-slate-500">
              <tr>
                <th className="px-5 py-3">Segment</th>
                <th className="px-5 py-3">Customers</th>
                <th className="px-5 py-3">Share</th>
                <th className="px-5 py-3">Total Revenue</th>
                <th className="px-5 py-3">Avg Spend</th>
                <th className="px-5 py-3">Avg Orders</th>
                <th className="px-5 py-3">Avg Recency</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {data.summary.map((s: any) => (
                <tr
                  key={s.segment}
                  onClick={() => setSelectedSegment(selectedSegment === s.segment ? "" : s.segment)}
                  className="cursor-pointer hover:bg-blue-50/50"
                >
                  <td className="px-5 py-3">
                    <div className="font-semibold text-slate-900">{s.segment}</div>
                    <div className="text-[11px] text-slate-500">{s.description}</div>
                  </td>
                  <td className="px-5 py-3 font-medium">{s.customer_count}</td>
                  <td className="px-5 py-3">{s.customer_share}%</td>
                  <td className="px-5 py-3 font-semibold text-slate-900">{formatCurrency(s.total_revenue)}</td>
                  <td className="px-5 py-3">{formatCurrency(s.avg_monetary)}</td>
                  <td className="px-5 py-3">{s.avg_frequency}</td>
                  <td className="px-5 py-3">{s.avg_recency_days} days</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      {/* Customer List with RFM Explanations */}
      <Card className="overflow-hidden">
        <CardHeader
          title={`Customer RFM Explanations (${data.customers.length})`}
          subtitle="Transparent scoring rationale for every customer"
        />
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-200 bg-slate-50 uppercase text-slate-500">
              <tr>
                <th className="px-5 py-3">Customer</th>
                <th className="px-5 py-3">Segment</th>
                <th className="px-5 py-3">RFM</th>
                <th className="px-5 py-3">Spend</th>
                <th className="px-5 py-3">Classification Explanation</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {data.customers.slice(0, 50).map((c: any) => (
                <tr key={c.customer_id} className="hover:bg-slate-50">
                  <td className="px-5 py-3">
                    <Link to={`/customers/${c.customer_id}`} className="font-semibold text-brand-700 hover:underline">
                      {c.name}
                    </Link>
                    <div className="text-[11px] text-slate-400">{c.company_name}</div>
                  </td>
                  <td className="px-5 py-3">
                    <Badge tone="indigo">{c.segment_name}</Badge>
                  </td>
                  <td className="px-5 py-3 font-mono font-semibold text-slate-800">{c.rfm_score}</td>
                  <td className="px-5 py-3 font-semibold">{formatCurrency(c.monetary_value)}</td>
                  <td className="px-5 py-3 text-slate-600">{c.explanation}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
};
