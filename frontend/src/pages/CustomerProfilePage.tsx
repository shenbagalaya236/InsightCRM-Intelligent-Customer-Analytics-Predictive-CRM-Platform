import React, { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, Building2, Mail, MapPin, Phone, ShieldAlert, Sparkles } from "lucide-react";
import { api } from "@/services/api";
import { formatCurrency, formatDate } from "@/utils/format";
import { Badge, Card, CardHeader, ErrorBanner, Skeleton } from "@/components/ui/Primitives";

export const CustomerProfilePage: React.FC = () => {
  const { id } = useParams();
  const [profile, setProfile] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    const load = async () => {
      setLoading(true);
      try {
        const { data } = await api.get(`/customers/${id}`);
        setProfile(data);
      } catch (err: any) {
        setError(err.response?.data?.detail || "Customer profile unavailable");
      } finally {
        setLoading(false);
      }
    };
    load();
  }, [id]);

  if (loading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-32" />
        <Skeleton className="h-64" />
      </div>
    );
  }
  if (error || !profile) return <ErrorBanner message={error || "Customer not found"} />;

  const c = profile.customer;
  const m = profile.metrics;

  return (
    <div className="space-y-6">
      <Link to="/customers" className="inline-flex items-center gap-1.5 text-xs font-medium text-brand-600 hover:underline">
        <ArrowLeft className="h-3.5 w-3.5" /> Back to Customers
      </Link>

      {/* Top Profile Banner */}
      <Card className="p-6">
        <div className="flex flex-col justify-between gap-4 md:flex-row md:items-center">
          <div>
            <div className="flex items-center gap-3">
              <h1 className="text-2xl font-bold text-slate-900">
                {c.first_name} {c.last_name}
              </h1>
              <Badge tone={c.status === "active" ? "green" : c.status === "at_risk" ? "amber" : "red"}>
                {c.status.replace("_", " ")}
              </Badge>
              {profile.segment && <Badge tone="indigo">{profile.segment.segment_name}</Badge>}
            </div>
            <div className="mt-2 flex flex-wrap gap-4 text-xs text-slate-500">
              <span className="inline-flex items-center gap-1"><Mail className="h-3.5 w-3.5" /> {c.email}</span>
              {c.phone && <span className="inline-flex items-center gap-1"><Phone className="h-3.5 w-3.5" /> {c.phone}</span>}
              {c.company_name && <span className="inline-flex items-center gap-1"><Building2 className="h-3.5 w-3.5" /> {c.company_name} ({c.industry})</span>}
              <span className="inline-flex items-center gap-1"><MapPin className="h-3.5 w-3.5" /> {c.location} ({c.region})</span>
            </div>
          </div>
          <div className="text-right text-xs text-slate-500">
            <div>Registered: {formatDate(c.registration_date)}</div>
            <div>Last Interaction: {formatDate(c.last_interaction_date)}</div>
            <div>Source: {c.source || "Direct"}</div>
          </div>
        </div>
      </Card>

      {/* Metrics Row */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card className="p-4">
          <div className="text-xs text-slate-500">Total Spending</div>
          <div className="mt-1 text-2xl font-bold text-slate-900">{formatCurrency(m.total_spending)}</div>
        </Card>
        <Card className="p-4">
          <div className="text-xs text-slate-500">Average Order Value</div>
          <div className="mt-1 text-2xl font-bold text-slate-900">{formatCurrency(m.average_order_value)}</div>
        </Card>
        <Card className="p-4">
          <div className="text-xs text-slate-500">Estimated Total CLV</div>
          <div className="mt-1 text-2xl font-bold text-brand-700">{formatCurrency(m.total_estimated_clv)}</div>
        </Card>
        <Card className="p-4">
          <div className="text-xs text-slate-500">Churn Risk Probability</div>
          <div className="mt-1 text-2xl font-bold text-slate-900">
            {profile.churn_risk ? `${(profile.churn_risk.churn_probability * 100).toFixed(1)}%` : "—"}
          </div>
        </Card>
      </div>

      {/* Segment & Churn Intelligence */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader title="RFM Segment Classification" subtitle="Behavioral grouping based on actual orders" />
          <div className="p-6 text-sm text-slate-700">
            {profile.segment ? (
              <div className="space-y-3">
                <div className="flex items-center gap-2">
                  <Sparkles className="h-4 w-4 text-brand-600" />
                  <span className="font-semibold text-slate-900">{profile.segment.segment_name}</span>
                  <Badge tone="blue">RFM {profile.segment.rfm_score}</Badge>
                </div>
                <p className="text-xs leading-relaxed text-slate-600">{profile.segment.explanation}</p>
              </div>
            ) : (
              <p className="text-xs text-slate-500">Customer has not been segmented yet.</p>
            )}
          </div>
        </Card>

        <Card>
          <CardHeader title="Churn Risk & Human-Reviewed Actions" subtitle="Advisory ML risk indicators" />
          <div className="p-6 text-sm text-slate-700">
            {profile.churn_risk ? (
              <div className="space-y-3">
                <div className="flex items-center gap-2">
                  <ShieldAlert className="h-4 w-4 text-amber-600" />
                  <span className="font-semibold uppercase text-slate-900">{profile.churn_risk.risk_level} risk</span>
                  {profile.churn_risk.confirmed_churn && <Badge tone="red">Confirmed Inactive</Badge>}
                </div>
                <div className="text-xs text-slate-600">
                  <strong>Contributing factors:</strong> {profile.churn_risk.top_factors.join(" • ")}
                </div>
                <ul className="list-disc space-y-1 pl-4 text-xs text-slate-600">
                  {profile.churn_risk.recommendations.map((rec: string, i: number) => (
                    <li key={i}>{rec}</li>
                  ))}
                </ul>
              </div>
            ) : (
              <p className="text-xs text-slate-500">No churn score generated yet.</p>
            )}
          </div>
        </Card>
      </div>

      {/* Orders & Activity Timeline */}
      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader title="Purchase History" subtitle={`${profile.orders.length} recorded order(s)`} />
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-100 bg-slate-50 text-slate-500">
                <tr>
                  <th className="px-4 py-3">Order #</th>
                  <th className="px-4 py-3">Date</th>
                  <th className="px-4 py-3">Channel</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3 text-right">Net Amount</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {profile.orders.map((o: any) => (
                  <tr key={o.id}>
                    <td className="px-4 py-3 font-medium text-slate-900">{o.order_number}</td>
                    <td className="px-4 py-3 text-slate-500">{formatDate(o.order_date)}</td>
                    <td className="px-4 py-3 text-slate-600">{o.channel}</td>
                    <td className="px-4 py-3">
                      <Badge tone={o.status === "completed" ? "green" : "amber"}>{o.status}</Badge>
                    </td>
                    <td className="px-4 py-3 text-right font-semibold">{formatCurrency(o.net_amount)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>

        <Card>
          <CardHeader title="Activity Timeline" />
          <div className="max-h-96 space-y-4 overflow-y-auto p-5">
            {profile.timeline.map((ev: any, idx: number) => (
              <div key={idx} className="border-l-2 border-brand-500 pl-3">
                <div className="text-xs font-semibold text-slate-800">{ev.title}</div>
                <div className="mt-0.5 flex items-center justify-between text-[11px] text-slate-500">
                  <span>{formatDate(ev.date)}</span>
                  <span className="font-medium text-slate-700">{formatCurrency(ev.amount)}</span>
                </div>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </div>
  );
};
