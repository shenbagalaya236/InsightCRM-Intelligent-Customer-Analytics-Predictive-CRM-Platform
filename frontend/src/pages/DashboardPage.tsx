import React, { useEffect, useState } from "react";
import { motion } from "framer-motion";
import {
  Activity,
  ArrowDownRight,
  ArrowUpRight,
  Calendar,
  DollarSign,
  HeartHandshake,
  Minus,
  ShoppingCart,
  TrendingUp,
  UserCheck,
  UserMinus,
  UserPlus,
  Users,
} from "lucide-react";
import {
  Area,
  AreaChart,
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
import type { DashboardData, KPIItem } from "@/types";
import { formatCurrency, formatNumber, formatPercent } from "@/utils/format";
import { Card, CardHeader, EmptyState, ErrorBanner, Input, Skeleton } from "@/components/ui/Primitives";

const PALETTE = ["#1E3A8A", "#2563EB", "#0EA5E9", "#10B981", "#F59E0B", "#6366F1", "#EC4899", "#64748B"];

const KPI_ICONS: Record<string, React.ElementType> = {
  total_customers: Users,
  active_customers: UserCheck,
  total_revenue: DollarSign,
  average_order_value: ShoppingCart,
  retention_rate: HeartHandshake,
  churn_rate: UserMinus,
  clv: TrendingUp,
  new_customers: UserPlus,
};

const DATE_PRESETS = [
  { label: "Last 7 days", days: 7 },
  { label: "Last 30 days", days: 30 },
  { label: "Last 90 days", days: 90 },
  { label: "Last 12 months", days: 365 },
  { label: "Custom range", days: 0 },
];

export const DashboardPage: React.FC = () => {
  const { user } = useAuthStore();
  const [rangeDays, setRangeDays] = useState<number>(90);
  const [customMode, setCustomMode] = useState(false);
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [data, setData] = useState<DashboardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const fetchDashboard = async () => {
    setLoading(true);
    setError("");
    try {
      const params: Record<string, string | number> = {};
      if (customMode && startDate && endDate) {
        params.start_date = startDate;
        params.end_date = endDate;
      } else {
        params.range_days = rangeDays || 90;
      }
      const res = await api.get<DashboardData>("/dashboard/overview", { params });
      setData(res.data);
    } catch (err: any) {
      setError(err.response?.data?.detail || "Unable to load dashboard analytics");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (!customMode || (startDate && endDate)) {
      fetchDashboard();
    }
  }, [rangeDays, customMode, startDate, endDate]);

  const formatKpi = (kpi: KPIItem, val: number) => {
    if (kpi.format === "currency") return formatCurrency(val);
    if (kpi.format === "percent") return formatPercent(val);
    return formatNumber(val);
  };

  return (
    <div className="space-y-6">
      {/* Header & Filters */}
      <div className="flex flex-col justify-between gap-4 lg:flex-row lg:items-end">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            Customer Intelligence Overview
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Monitor customer behaviour, understand business performance and discover opportunities for sustainable growth.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="inline-flex rounded-xl border border-slate-200 bg-white p-1 shadow-xs">
            {DATE_PRESETS.map((p) => {
              const active = p.days === 0 ? customMode : !customMode && rangeDays === p.days;
              return (
                <button
                  key={p.label}
                  onClick={() => {
                    if (p.days === 0) {
                      setCustomMode(true);
                    } else {
                      setCustomMode(false);
                      setRangeDays(p.days);
                    }
                  }}
                  className={`rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                    active ? "bg-navy-900 text-white" : "text-slate-600 hover:bg-slate-100"
                  }`}
                >
                  {p.label}
                </button>
              );
            })}
          </div>
          {customMode && (
            <div className="flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-3 py-1.5">
              <Calendar className="h-3.5 w-3.5 text-slate-400" />
              <Input
                type="date"
                value={startDate}
                onChange={(e) => setStartDate(e.target.value)}
                className="w-36 border-0 p-0 text-xs focus:ring-0"
              />
              <span className="text-xs text-slate-400">to</span>
              <Input
                type="date"
                value={endDate}
                onChange={(e) => setEndDate(e.target.value)}
                className="w-36 border-0 p-0 text-xs focus:ring-0"
              />
            </div>
          )}
        </div>
      </div>

      {/* Welcome Banner */}
      <motion.div
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        className="rounded-2xl bg-gradient-to-r from-navy-950 via-navy-900 to-navy-700 p-6 text-white shadow-elevated"
      >
        <div className="flex flex-col justify-between gap-4 md:flex-row md:items-center">
          <div>
            <h2 className="text-xl font-semibold">Welcome back, {user?.full_name || "Leader"}!</h2>
            <p className="mt-1 text-sm text-blue-100/90">
              Your business performance at a glance. Explore customer trends, revenue patterns and actionable insights.
            </p>
          </div>
          {data && (
            <div className="rounded-xl border border-white/15 bg-white/10 px-4 py-2.5 text-right backdrop-blur-xs">
              <div className="text-[11px] uppercase tracking-wider text-blue-200">Active Window</div>
              <div className="text-sm font-semibold">{data.range_label}</div>
            </div>
          )}
        </div>
      </motion.div>

      {error && <ErrorBanner message={error} onRetry={fetchDashboard} />}

      {/* 8 KPI Cards */}
      {loading ? (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {Array.from({ length: 8 }).map((_, idx) => (
            <Skeleton key={idx} className="h-32" />
          ))}
        </div>
      ) : data ? (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {data.kpis.map((kpi, idx) => {
            const Icon = KPI_ICONS[kpi.key] || Activity;
            const TrendIcon =
              kpi.trend === "up" ? ArrowUpRight : kpi.trend === "down" ? ArrowDownRight : Minus;
            return (
              <motion.div
                key={kpi.key}
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: idx * 0.03 }}
              >
                <Card className="p-5">
                  <div className="flex items-start justify-between">
                    <span className="text-xs font-medium text-slate-500">{kpi.label}</span>
                    <div className="rounded-lg bg-brand-50 p-2 text-brand-600">
                      <Icon className="h-4 w-4" />
                    </div>
                  </div>
                  <div className="mt-2 text-2xl font-bold tracking-tight text-slate-900">
                    {formatKpi(kpi, kpi.current_value)}
                  </div>
                  <div className="mt-3 flex items-center justify-between text-xs">
                    <span className="text-slate-400">
                      Prev: {formatKpi(kpi, kpi.previous_value)}
                    </span>
                    <span
                      className={`inline-flex items-center gap-0.5 rounded-full px-2 py-0.5 font-semibold ${
                        kpi.trend === "neutral"
                          ? "bg-slate-100 text-slate-600"
                          : kpi.is_positive
                          ? "bg-emerald-50 text-emerald-700"
                          : "bg-rose-50 text-rose-700"
                      }`}
                    >
                      <TrendIcon className="h-3 w-3" />
                      {Math.abs(kpi.percentage_change).toFixed(1)}%
                    </span>
                  </div>
                </Card>
              </motion.div>
            );
          })}
        </div>
      ) : null}

      {/* 7 Charts */}
      {!loading && data && (
        <div className="grid gap-6 lg:grid-cols-2">
          {/* 1. Revenue Trends */}
          <Card>
            <CardHeader title="Revenue Trends" subtitle="Monthly net revenue across orders" />
            <div className="h-72 p-4">
              {data.charts.revenue_trends.length === 0 ? (
                <EmptyState title="No revenue records" description="Import or create orders to visualize revenue trends." />
              ) : (
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={data.charts.revenue_trends}>
                    <defs>
                      <linearGradient id="revGrad" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="#2563EB" stopOpacity={0.25} />
                        <stop offset="95%" stopColor="#2563EB" stopOpacity={0} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis dataKey="month" tick={{ fontSize: 11, fill: "#64748B" }} />
                    <YAxis tick={{ fontSize: 11, fill: "#64748B" }} />
                    <Tooltip formatter={(val: number) => formatCurrency(val)} />
                    <Area type="monotone" dataKey="revenue" stroke="#2563EB" strokeWidth={2.5} fill="url(#revGrad)" />
                  </AreaChart>
                </ResponsiveContainer>
              )}
            </div>
          </Card>

          {/* 2. Customer Acquisition */}
          <Card>
            <CardHeader title="Customer Acquisition" subtitle="New customers onboarded per month" />
            <div className="h-72 p-4">
              {data.charts.customer_acquisition.length === 0 ? (
                <EmptyState title="No acquisition data" description="Add customers to track monthly growth." />
              ) : (
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.charts.customer_acquisition}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis dataKey="month" tick={{ fontSize: 11, fill: "#64748B" }} />
                    <YAxis tick={{ fontSize: 11, fill: "#64748B" }} />
                    <Tooltip />
                    <Bar dataKey="new_customers" fill="#1E3A8A" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              )}
            </div>
          </Card>

          {/* 3. Customer Segmentation */}
          <Card>
            <CardHeader title="Customer Segmentation" subtitle="RFM distribution across customer base" />
            <div className="h-72 p-4">
              {data.charts.customer_segmentation.length === 0 ? (
                <EmptyState title="No segments yet" description="Run RFM segmentation to classify customers." />
              ) : (
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={data.charts.customer_segmentation.slice(0, 8)}
                      dataKey="count"
                      nameKey="segment"
                      cx="50%"
                      cy="50%"
                      innerRadius={55}
                      outerRadius={90}
                      paddingAngle={2}
                    >
                      {data.charts.customer_segmentation.slice(0, 8).map((_, i) => (
                        <Cell key={i} fill={PALETTE[i % PALETTE.length]} />
                      ))}
                    </Pie>
                    <Tooltip />
                  </PieChart>
                </ResponsiveContainer>
              )}
            </div>
          </Card>

          {/* 4. Customer Retention */}
          <Card>
            <CardHeader title="Customer Retention" subtitle="Month-over-month returning buyer rate (%)" />
            <div className="h-72 p-4">
              {data.charts.customer_retention.length === 0 ? (
                <EmptyState title="Insufficient history" description="Need at least two months of orders to compute retention." />
              ) : (
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={data.charts.customer_retention}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis dataKey="month" tick={{ fontSize: 11, fill: "#64748B" }} />
                    <YAxis domain={[0, 100]} tick={{ fontSize: 11, fill: "#64748B" }} />
                    <Tooltip formatter={(val: number) => `${val}%`} />
                    <Line type="monotone" dataKey="retention_rate" stroke="#10B981" strokeWidth={2.5} dot={{ r: 3 }} />
                  </LineChart>
                </ResponsiveContainer>
              )}
            </div>
          </Card>

          {/* 5. Sales Performance */}
          <Card>
            <CardHeader title="Sales Performance by Category" subtitle="Revenue generated across product categories" />
            <div className="h-72 p-4">
              {data.charts.sales_performance.length === 0 ? (
                <EmptyState title="No category sales" description="No product orders found in the selected range." />
              ) : (
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.charts.sales_performance} layout="vertical">
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis type="number" tick={{ fontSize: 11, fill: "#64748B" }} />
                    <YAxis type="category" dataKey="category" width={125} tick={{ fontSize: 11, fill: "#475569" }} />
                    <Tooltip formatter={(val: number) => formatCurrency(val)} />
                    <Bar dataKey="revenue" fill="#2563EB" radius={[0, 6, 6, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              )}
            </div>
          </Card>

          {/* 6. Customer Activity */}
          <Card>
            <CardHeader title="Customer Activity" subtitle="Monthly active buyers and order volume" />
            <div className="h-72 p-4">
              {data.charts.customer_activity.length === 0 ? (
                <EmptyState title="No activity logged" description="Orders will appear here as customer engagement trends." />
              ) : (
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={data.charts.customer_activity}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis dataKey="month" tick={{ fontSize: 11, fill: "#64748B" }} />
                    <YAxis tick={{ fontSize: 11, fill: "#64748B" }} />
                    <Tooltip />
                    <Line type="monotone" dataKey="active_customers" name="Active Buyers" stroke="#0EA5E9" strokeWidth={2.5} />
                    <Line type="monotone" dataKey="orders" name="Orders" stroke="#1E3A8A" strokeWidth={2} />
                  </LineChart>
                </ResponsiveContainer>
              )}
            </div>
          </Card>

          {/* 7. Geographic Distribution */}
          <Card className="lg:col-span-2">
            <CardHeader title="Geographic Distribution" subtitle="Customer concentration and cumulative revenue by region" />
            <div className="h-72 p-4">
              {data.charts.geographic_distribution.length === 0 ? (
                <EmptyState title="No regional data" description="Assign regions to customers to view geographic breakdown." />
              ) : (
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.charts.geographic_distribution}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis dataKey="region" tick={{ fontSize: 12, fill: "#475569" }} />
                    <YAxis yAxisId="left" tick={{ fontSize: 11, fill: "#64748B" }} />
                    <YAxis yAxisId="right" orientation="right" tick={{ fontSize: 11, fill: "#64748B" }} />
                    <Tooltip />
                    <Bar yAxisId="left" dataKey="customers" name="Customers" fill="#1E3A8A" radius={[6, 6, 0, 0]} />
                    <Bar yAxisId="right" dataKey="revenue" name="Revenue ($)" fill="#3B82F6" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              )}
            </div>
          </Card>
        </div>
      )}
    </div>
  );
};
