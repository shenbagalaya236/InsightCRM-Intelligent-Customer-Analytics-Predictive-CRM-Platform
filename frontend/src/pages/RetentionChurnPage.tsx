import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { BrainCircuit, RefreshCw, ShieldAlert } from "lucide-react";
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api } from "@/services/api";
import { useAuthStore } from "@/store/authStore";
import { formatCurrency } from "@/utils/format";
import { Badge, Button, Card, CardHeader, ErrorBanner, Select, Skeleton } from "@/components/ui/Primitives";

export const RetentionChurnPage: React.FC = () => {
  const { user } = useAuthStore();
  const canWrite = user?.role !== "viewer";

  const [retData, setRetData] = useState<any>(null);
  const [churnData, setChurnData] = useState<any>(null);
  const [riskFilter, setRiskFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [training, setTraining] = useState(false);
  const [error, setError] = useState("");

  const load = async () => {
    setLoading(true);
    setError("");
    try {
      const [rRes, cRes] = await Promise.all([
        api.get("/retention/analytics"),
        api.get("/churn/dashboard", { params: riskFilter ? { risk_level: riskFilter } : {} }),
      ]);
      setRetData(rRes.data);
      setChurnData(cRes.data);
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to load retention and churn analytics");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [riskFilter]);

  const retrain = async () => {
    setTraining(true);
    try {
      const { data } = await api.post("/churn/train");
      setChurnData(data);
    } finally {
      setTraining(false);
    }
  };

  if (loading) return <Skeleton className="h-96" />;
  if (error || !retData || !churnData) return <ErrorBanner message={error || "Unavailable"} onRetry={load} />;

  const rm = retData.metrics;
  const rs = churnData.risk_summary;

  const heatColor = (rate: number | null) => {
    if (rate === null || rate === undefined) return "bg-slate-50 text-slate-300";
    if (rate >= 70) return "bg-blue-700 text-white";
    if (rate >= 45) return "bg-blue-500 text-white";
    if (rate >= 25) return "bg-blue-200 text-navy-900";
    return "bg-blue-50 text-slate-700";
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Retention & Churn Prediction (ML)</h1>
          <p className="mt-1 text-sm text-slate-500">
            Cohort retention heatmap + Scikit-learn churn classification ({churnData.best_model} active).
          </p>
        </div>
        <div className="flex gap-2">
          <Select value={riskFilter} onChange={(e) => setRiskFilter(e.target.value)}>
            <option value="">All Risk Tiers</option>
            <option value="high">High Risk</option>
            <option value="medium">Medium Risk</option>
            <option value="low">Low Risk</option>
          </Select>
          {canWrite && (
            <Button onClick={retrain} disabled={training}>
              <RefreshCw className={`h-4 w-4 ${training ? "animate-spin" : ""}`} />
              {training ? "Training Models..." : "Retrain Churn ML"}
            </Button>
          )}
        </div>
      </div>

      {/* KPI Cards */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
        <Card className="p-4">
          <div className="text-xs text-slate-500">Retention Rate</div>
          <div className="mt-1 text-2xl font-bold text-emerald-700">{rm.retention_rate}%</div>
        </Card>
        <Card className="p-4">
          <div className="text-xs text-slate-500">Repeat Purchase Rate</div>
          <div className="mt-1 text-2xl font-bold text-slate-900">{rm.repeat_purchase_rate}%</div>
        </Card>
        <Card className="p-4">
          <div className="text-xs text-slate-500">Predicted High Risk</div>
          <div className="mt-1 text-2xl font-bold text-rose-600">{rs.high_risk}</div>
        </Card>
        <Card className="p-4">
          <div className="text-xs text-slate-500">Predicted Medium Risk</div>
          <div className="mt-1 text-2xl font-bold text-amber-600">{rs.medium_risk}</div>
        </Card>
        <Card className="p-4">
          <div className="text-xs text-slate-500">Confirmed Churned</div>
          <div className="mt-1 text-2xl font-bold text-slate-800">{rs.confirmed_churn}</div>
        </Card>
      </div>

      {/* Cohort Heatmap + Retention Trend */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card className="overflow-hidden">
          <CardHeader title="Cohort Retention Heatmap" subtitle="First-purchase month cohorts tracked across subsequent months" />
          <div className="overflow-x-auto p-4">
            <table className="w-full text-center text-xs">
              <thead>
                <tr className="text-slate-500">
                  <th className="py-2 text-left">Cohort</th>
                  <th className="py-2">Users</th>
                  {[0, 1, 2, 3, 4, 5, 6].map((m) => (
                    <th key={m} className="py-2">M{m}</th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {retData.cohorts.map((row: any) => (
                  <tr key={row.cohort}>
                    <td className="py-1.5 text-left font-semibold text-slate-800">{row.cohort}</td>
                    <td className="py-1.5 text-slate-500">{row.size}</td>
                    {row.periods.map((p: any) => (
                      <td key={p.month_index} className="p-1">
                        <div className={`rounded py-1 font-medium ${heatColor(p.rate)}`}>
                          {p.rate !== null ? `${p.rate}%` : "—"}
                        </div>
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>

        <Card>
          <CardHeader title="Monthly Retention & Churn Trend" />
          <div className="h-72 p-4">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={retData.trends}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Line type="monotone" dataKey="retention_rate" name="Retention %" stroke="#10B981" strokeWidth={2.5} />
                <Line type="monotone" dataKey="churn_rate" name="Churn %" stroke="#E11D48" strokeWidth={2} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      {/* ML Model Comparison */}
      <Card className="overflow-hidden">
        <CardHeader
          title="Scikit-Learn Model Benchmark (Stratified Split, Leakage-Free Cutoff)"
          subtitle="Comparison across Logistic Regression, Random Forest, and Gradient Boosting"
        />
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-200 bg-slate-50 uppercase text-slate-500">
              <tr>
                <th className="px-5 py-3">Model</th>
                <th className="px-5 py-3">Accuracy</th>
                <th className="px-5 py-3">Precision</th>
                <th className="px-5 py-3">Recall</th>
                <th className="px-5 py-3">F1-Score</th>
                <th className="px-5 py-3">ROC-AUC</th>
                <th className="px-5 py-3">Confusion Matrix [[TN,FP],[FN,TP]]</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {churnData.model_comparisons.map((mc: any) => (
                <tr key={mc.model_name} className={mc.model_name === churnData.best_model ? "bg-blue-50/50" : ""}>
                  <td className="px-5 py-3 font-semibold text-slate-900">
                    {mc.model_name}{" "}
                    {mc.model_name === churnData.best_model && <Badge tone="blue">Selected</Badge>}
                  </td>
                  <td className="px-5 py-3">{(mc.accuracy * 100).toFixed(1)}%</td>
                  <td className="px-5 py-3">{(mc.precision * 100).toFixed(1)}%</td>
                  <td className="px-5 py-3">{(mc.recall * 100).toFixed(1)}%</td>
                  <td className="px-5 py-3">{(mc.f1_score * 100).toFixed(1)}%</td>
                  <td className="px-5 py-3 font-semibold">{mc.roc_auc.toFixed(3)}</td>
                  <td className="px-5 py-3 font-mono">{JSON.stringify(mc.confusion_matrix)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      {/* Customer Churn Risk Queue */}
      <Card className="overflow-hidden">
        <CardHeader
          title="Customer Risk & Human-Reviewed Retention Recommendations"
          subtitle="Recommendations are advisory—no automated messages or discounts are sent without human approval"
        />
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-200 bg-slate-50 uppercase text-slate-500">
              <tr>
                <th className="px-5 py-3">Customer</th>
                <th className="px-5 py-3">Revenue</th>
                <th className="px-5 py-3">Churn Prob</th>
                <th className="px-5 py-3">Status</th>
                <th className="px-5 py-3">Top Risk Factors</th>
                <th className="px-5 py-3">Recommended Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {churnData.customers.slice(0, 40).map((c: any) => (
                <tr key={c.customer_id} className="hover:bg-slate-50">
                  <td className="px-5 py-3">
                    <Link to={`/customers/${c.customer_id}`} className="font-semibold text-brand-700 hover:underline">
                      {c.name}
                    </Link>
                    <div className="text-[11px] text-slate-400">{c.company_name}</div>
                  </td>
                  <td className="px-5 py-3 font-medium">{formatCurrency(c.total_revenue)}</td>
                  <td className="px-5 py-3 font-bold text-slate-900">{(c.churn_probability * 100).toFixed(1)}%</td>
                  <td className="px-5 py-3 space-x-1">
                    <Badge tone={c.risk_level === "high" ? "red" : c.risk_level === "medium" ? "amber" : "green"}>
                      {c.risk_level.toUpperCase()}
                    </Badge>
                    {c.confirmed_churn && <Badge tone="slate">Confirmed</Badge>}
                  </td>
                  <td className="px-5 py-3 text-slate-600">{c.top_factors.join(" • ")}</td>
                  <td className="px-5 py-3 text-slate-700">{c.recommendations[0]}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      {/* Governance & Limitations */}
      <Card className="border-blue-100 bg-blue-50/40 p-5 text-xs text-slate-700">
        <div className="flex items-center gap-2 font-semibold text-navy-900">
          <BrainCircuit className="h-4 w-4 text-brand-600" /> Model Governance & Limitations
        </div>
        <p className="mt-2"><strong>Target Definition:</strong> {churnData.documentation.target_definition}</p>
        <p className="mt-1"><strong>Assumptions:</strong> {churnData.documentation.assumptions}</p>
        <p className="mt-1"><strong>Limitations:</strong> {churnData.documentation.limitations}</p>
      </Card>
    </div>
  );
};
