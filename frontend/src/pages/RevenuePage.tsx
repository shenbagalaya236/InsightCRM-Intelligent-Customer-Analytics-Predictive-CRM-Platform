import React, { useEffect, useState } from "react";
import { Download } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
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
import { formatCurrency, formatNumber, formatPercent } from "@/utils/format";
import { Button, Card, CardHeader, ErrorBanner, Select, Skeleton } from "@/components/ui/Primitives";

const COLORS = ["#1E3A8A", "#2563EB", "#0EA5E9", "#10B981", "#F59E0B", "#6366F1"];

export const RevenuePage: React.FC = () => {
  const [granularity, setGranularity] = useState("monthly");
  const [rangeDays, setRangeDays] = useState(365);
  const [category, setCategory] = useState("");
  const [region, setRegion] = useState("");
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = async () => {
    setLoading(true);
    setError("");
    try {
      const res = await api.get("/revenue/analytics", {
        params: {
          granularity,
          range_days: rangeDays,
          category: category || undefined,
          region: region || undefined,
        },
      });
      setData(res.data);
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to load revenue analytics");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [granularity, rangeDays, category, region]);

  const exportFile = async (format: "csv" | "pdf") => {
    const res = await api.post(
      "/reports/export",
      { report_type: "Revenue Report", format, range_days: rangeDays, category: category || null, region: region || null },
      { responseType: "blob" }
    );
    const url = URL.createObjectURL(res.data);
    const a = document.createElement("a");
    a.href = url;
    a.download = `insightcrm_revenue_report.${format}`;
    a.click();
    URL.revokeObjectURL(url);
  };

  if (loading) return <Skeleton className="h-96" />;
  if (error || !data) return <ErrorBanner message={error || "Unavailable"} onRetry={load} />;

  const m = data.metrics;

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 lg:flex-row lg:items-center">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Revenue & Sales Analytics</h1>
          <p className="mt-1 text-sm text-slate-500">
            Transaction-verified gross revenue, refunds, net revenue, and product performance.
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <Select value={granularity} onChange={(e) => setGranularity(e.target.value)}>
            <option value="daily">Daily</option>
            <option value="weekly">Weekly</option>
            <option value="monthly">Monthly</option>
            <option value="quarterly">Quarterly</option>
            <option value="annual">Annual</option>
          </Select>
          <Select value={rangeDays} onChange={(e) => setRangeDays(Number(e.target.value))}>
            <option value={30}>Last 30 days</option>
            <option value={90}>Last 90 days</option>
            <option value={365}>Last 12 months</option>
            <option value={730}>Last 24 months</option>
          </Select>
          <Select value={category} onChange={(e) => setCategory(e.target.value)}>
            <option value="">All Categories</option>
            {data.filter_options.categories.map((cat: string) => (
              <option key={cat} value={cat}>{cat}</option>
            ))}
          </Select>
          <Select value={region} onChange={(e) => setRegion(e.target.value)}>
            <option value="">All Regions</option>
            <option value="North America">North America</option>
            <option value="Europe">Europe</option>
            <option value="Asia Pacific">Asia Pacific</option>
            <option value="Latin America">Latin America</option>
          </Select>
          <Button variant="outline" onClick={() => exportFile("csv")}>
            <Download className="h-4 w-4" /> CSV
          </Button>
          <Button onClick={() => exportFile("pdf")}>
            <Download className="h-4 w-4" /> PDF
          </Button>
        </div>
      </div>

      {/* KPI Strip */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card className="p-4">
          <div className="text-xs text-slate-500">Gross Revenue</div>
          <div className="mt-1 text-xl font-bold text-slate-900">{formatCurrency(m.gross_revenue)}</div>
          <div className="mt-1 text-[11px] text-slate-400">Discounts: {formatCurrency(m.discounts)}</div>
        </Card>
        <Card className="p-4">
          <div className="text-xs text-slate-500">Refunds Issued</div>
          <div className="mt-1 text-xl font-bold text-rose-600">-{formatCurrency(m.refunds)}</div>
          <div className="mt-1 text-[11px] text-slate-400">Refund Rate: {formatPercent(m.refund_rate_pct)}</div>
        </Card>
        <Card className="p-4">
          <div className="text-xs text-slate-500">Net Revenue</div>
          <div className="mt-1 text-xl font-bold text-brand-700">{formatCurrency(m.net_revenue)}</div>
          <div className="mt-1 text-[11px] text-slate-400">Growth: {m.revenue_growth_pct > 0 ? "+" : ""}{m.revenue_growth_pct}%</div>
        </Card>
        <Card className="p-4">
          <div className="text-xs text-slate-500">MRR / AOV / Orders</div>
          <div className="mt-1 text-xl font-bold text-slate-900">{formatCurrency(m.mrr)} MRR</div>
          <div className="mt-1 text-[11px] text-slate-400">
            AOV {formatCurrency(m.average_order_value)} • {formatNumber(m.total_orders)} orders • {formatPercent(m.repeat_purchase_rate_pct)} repeat
          </div>
        </Card>
      </div>

      {/* Charts */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card className="lg:col-span-2">
          <CardHeader title="Gross vs. Net Revenue & Refunds" subtitle={`Time series (${granularity})`} />
          <div className="h-80 p-4">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={data.charts.revenue_series}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="period" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip formatter={(val: number) => formatCurrency(val)} />
                <Legend />
                <Line type="monotone" dataKey="gross_revenue" name="Gross Revenue" stroke="#94A3B8" strokeWidth={2} />
                <Line type="monotone" dataKey="net_revenue" name="Net Revenue" stroke="#2563EB" strokeWidth={2.5} />
                <Line type="monotone" dataKey="refunds" name="Refunds" stroke="#E11D48" strokeWidth={2} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card>
          <CardHeader title="Top Products by Revenue" />
          <div className="h-72 p-4">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.charts.by_product.slice(0, 8)} layout="vertical">
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis type="number" tick={{ fontSize: 11 }} />
                <YAxis type="category" dataKey="name" width={140} tick={{ fontSize: 10 }} />
                <Tooltip formatter={(val: number) => formatCurrency(val)} />
                <Bar dataKey="revenue" fill="#1E3A8A" radius={[0, 6, 6, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card>
          <CardHeader title="Category Distribution" />
          <div className="h-72 p-4">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={data.charts.by_category} dataKey="revenue" nameKey="category" innerRadius={55} outerRadius={90}>
                  {data.charts.by_category.map((_: any, i: number) => (
                    <Cell key={i} fill={COLORS[i % COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip formatter={(val: number) => formatCurrency(val)} />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card>
          <CardHeader title="Revenue by Customer Segment" />
          <div className="h-72 p-4">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.charts.by_segment}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="segment" tick={{ fontSize: 10 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip formatter={(val: number) => formatCurrency(val)} />
                <Bar dataKey="revenue" fill="#2563EB" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card>
          <CardHeader title="Order Volume Trend" />
          <div className="h-72 p-4">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.charts.revenue_series}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="period" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="orders" name="Orders" fill="#0EA5E9" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      {/* Metric Definitions */}
      <Card>
        <CardHeader title="Metric Definitions & Calculation Governance" />
        <div className="grid gap-4 p-6 md:grid-cols-2">
          {Object.entries(data.metric_definitions).map(([k, v]) => (
            <div key={k} className="rounded-lg border border-slate-100 bg-slate-50 p-3">
              <div className="text-xs font-semibold text-slate-900">{k}</div>
              <div className="mt-1 text-xs text-slate-600">{String(v)}</div>
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
};
