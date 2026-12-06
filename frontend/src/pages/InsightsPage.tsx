import React, { useEffect, useState } from "react";
import { CheckCircle2, RefreshCw, Sparkles } from "lucide-react";
import { api } from "@/services/api";
import { useAuthStore } from "@/store/authStore";
import { Badge, Button, Card, ErrorBanner, Select, Skeleton } from "@/components/ui/Primitives";

const CATEGORIES = [
  "Revenue Insights",
  "Customer Insights",
  "Retention Insights",
  "Churn Alerts",
  "Sales Insights",
  "Growth Opportunities",
];

export const InsightsPage: React.FC = () => {
  const { user } = useAuthStore();
  const canWrite = user?.role !== "viewer";
  const [items, setItems] = useState<any[]>([]);
  const [category, setCategory] = useState("");
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState("");

  const load = async () => {
    setLoading(true);
    setError("");
    try {
      const { data } = await api.get("/insights", { params: category ? { category } : {} });
      setItems(data.items);
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to load insights");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [category]);

  const regenerate = async () => {
    setGenerating(true);
    try {
      const { data } = await api.post("/insights/generate?range_days=90");
      setItems(data.items);
    } finally {
      setGenerating(false);
    }
  };

  const toggleReviewed = async (id: number, current: boolean) => {
    await api.post(`/insights/${id}/review?reviewed=${!current}`);
    setItems((prev) => prev.map((it) => (it.id === id ? { ...it, is_reviewed: !current } : it)));
  };

  const impTone = (imp: string) =>
    imp === "critical" ? "red" : imp === "high" ? "amber" : imp === "medium" ? "blue" : "slate";

  if (loading) return <Skeleton className="h-96" />;
  if (error) return <ErrorBanner message={error} onRetry={load} />;

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">AI Business Insights</h1>
          <p className="mt-1 text-sm text-slate-500">
            Deterministic Python analytics translating verified metrics into executive recommendations (zero PII exposed).
          </p>
        </div>
        <div className="flex gap-2">
          <Select value={category} onChange={(e) => setCategory(e.target.value)}>
            <option value="">All Categories</option>
            {CATEGORIES.map((c) => (
              <option key={c} value={c}>{c}</option>
            ))}
          </Select>
          {canWrite && (
            <Button onClick={regenerate} disabled={generating}>
              <RefreshCw className={`h-4 w-4 ${generating ? "animate-spin" : ""}`} />
              {generating ? "Analyzing..." : "Refresh Insights"}
            </Button>
          )}
        </div>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        {items.map((item) => (
          <Card key={item.id} className={`p-6 ${item.is_reviewed ? "opacity-75" : ""}`}>
            <div className="flex items-start justify-between gap-3">
              <div className="flex flex-wrap items-center gap-2">
                <Badge tone={impTone(item.importance)}>{item.importance.toUpperCase()}</Badge>
                <Badge tone="indigo">{item.category}</Badge>
                <span className="text-[11px] text-slate-400">{item.date_range_label}</span>
              </div>
              {canWrite && (
                <button
                  onClick={() => toggleReviewed(item.id, item.is_reviewed)}
                  className={`inline-flex items-center gap-1 rounded-lg border px-2.5 py-1 text-xs font-medium transition ${
                    item.is_reviewed
                      ? "border-emerald-200 bg-emerald-50 text-emerald-700"
                      : "border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
                  }`}
                >
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  {item.is_reviewed ? "Reviewed" : "Mark Reviewed"}
                </button>
              )}
            </div>

            <h3 className="mt-3 flex items-center gap-2 text-base font-semibold text-slate-900">
              <Sparkles className="h-4 w-4 shrink-0 text-brand-600" />
              {item.title}
            </h3>
            <p className="mt-1.5 text-sm text-slate-600">{item.description}</p>

            <div className="mt-4 rounded-lg border border-blue-100 bg-blue-50/50 p-3 text-xs text-navy-900">
              <strong>Recommended Action:</strong> {item.recommendation}
            </div>

            <div className="mt-4 flex flex-wrap gap-2">
              {Object.entries(item.supporting_metrics || {}).map(([k, v]) => (
                <span key={k} className="rounded-md bg-slate-100 px-2 py-1 font-mono text-[11px] text-slate-700">
                  {k}: {String(v)}
                </span>
              ))}
            </div>
          </Card>
        ))}
      </div>
    </div>
  );
};
