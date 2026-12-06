import React, { useEffect, useState } from "react";
import { Download, Eye, FileSpreadsheet, FileText } from "lucide-react";
import { api } from "@/services/api";
import { formatDate } from "@/utils/format";
import { Badge, Button, Card, CardHeader, ErrorBanner, Select } from "@/components/ui/Primitives";

export const ReportsPage: React.FC = () => {
  const [reportTypes, setReportTypes] = useState<string[]>([]);
  const [selectedType, setSelectedType] = useState("Customer Overview Report");
  const [rangeDays, setRangeDays] = useState(90);
  const [region, setRegion] = useState("");
  const [preview, setPreview] = useState<any>(null);
  const [history, setHistory] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const loadMeta = async () => {
    try {
      const [tRes, hRes] = await Promise.all([api.get("/reports/types"), api.get("/reports/history")]);
      setReportTypes(tRes.data.types);
      setHistory(hRes.data.items);
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to load reports center");
    }
  };

  useEffect(() => {
    loadMeta();
  }, []);

  const runPreview = async () => {
    setLoading(true);
    setError("");
    try {
      const { data } = await api.post("/reports/preview", {
        report_type: selectedType,
        range_days: rangeDays,
        region: region || null,
      });
      setPreview(data);
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to generate preview");
    } finally {
      setLoading(false);
    }
  };

  const downloadReport = async (format: "pdf" | "xlsx" | "csv") => {
    try {
      const res = await api.post(
        "/reports/export",
        {
          report_type: selectedType,
          format,
          range_days: rangeDays,
          region: region || null,
        },
        { responseType: "blob" }
      );
      const url = URL.createObjectURL(res.data);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${selectedType.toLowerCase().replace(/\s+/g, "_")}.${format}`;
      a.click();
      URL.revokeObjectURL(url);
      loadMeta();
    } catch (err: any) {
      alert(err.response?.data?.detail || "Export failed");
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Reports & Export Center</h1>
        <p className="mt-1 text-sm text-slate-500">
          Generate branded PDF briefings, multi-sheet Excel workbooks, and CSV datasets scoped to your organization.
        </p>
      </div>

      {error && <ErrorBanner message={error} />}

      <Card className="p-6">
        <div className="grid gap-4 md:grid-cols-4">
          <div className="md:col-span-2">
            <label className="mb-1 block text-xs font-medium text-slate-700">Report Category</label>
            <Select className="w-full" value={selectedType} onChange={(e) => setSelectedType(e.target.value)}>
              {reportTypes.map((t) => (
                <option key={t} value={t}>{t}</option>
              ))}
            </Select>
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">Date Range</label>
            <Select className="w-full" value={rangeDays} onChange={(e) => setRangeDays(Number(e.target.value))}>
              <option value={30}>Last 30 days</option>
              <option value={90}>Last 90 days</option>
              <option value={365}>Last 12 months</option>
            </Select>
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">Region Filter</label>
            <Select className="w-full" value={region} onChange={(e) => setRegion(e.target.value)}>
              <option value="">All Regions</option>
              <option value="North America">North America</option>
              <option value="Europe">Europe</option>
              <option value="Asia Pacific">Asia Pacific</option>
              <option value="Latin America">Latin America</option>
            </Select>
          </div>
        </div>

        <div className="mt-5 flex flex-wrap gap-2.5">
          <Button variant="secondary" onClick={runPreview} disabled={loading}>
            <Eye className="h-4 w-4" /> {loading ? "Building Preview..." : "Preview Report"}
          </Button>
          <Button onClick={() => downloadReport("pdf")}>
            <FileText className="h-4 w-4" /> Download PDF
          </Button>
          <Button variant="outline" onClick={() => downloadReport("xlsx")}>
            <FileSpreadsheet className="h-4 w-4" /> Export Excel (.xlsx)
          </Button>
          <Button variant="outline" onClick={() => downloadReport("csv")}>
            <Download className="h-4 w-4" /> Export CSV
          </Button>
        </div>
      </Card>

      {preview && (
        <Card className="overflow-hidden">
          <CardHeader
            title={preview.report_type}
            subtitle={`${preview.organization_name} • Generated ${preview.generated_at}`}
          />
          <div className="space-y-5 p-6">
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              {preview.kpis.map((k: any) => (
                <div key={k.label} className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                  <div className="text-xs text-slate-500">{k.label}</div>
                  <div className="mt-1 text-lg font-bold text-slate-900">
                    {k.format === "currency"
                      ? `$${Number(k.value).toLocaleString()}`
                      : k.format === "percent"
                      ? `${k.value}%`
                      : String(k.value)}
                  </div>
                </div>
              ))}
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-200 bg-slate-50 uppercase text-slate-500">
                  <tr>
                    {preview.columns.map((col: string) => (
                      <th key={col} className="px-4 py-2.5">{col}</th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {preview.rows.slice(0, 15).map((row: any[], i: number) => (
                    <tr key={i}>
                      {row.map((cell, j) => (
                        <td key={j} className="px-4 py-2 text-slate-700">{String(cell)}</td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </Card>
      )}

      <Card className="overflow-hidden">
        <CardHeader title="Recent Export History" />
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-200 bg-slate-50 uppercase text-slate-500">
              <tr>
                <th className="px-5 py-3">Report Title</th>
                <th className="px-5 py-3">Format</th>
                <th className="px-5 py-3">Filters</th>
                <th className="px-5 py-3">Generated At</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {history.map((h) => (
                <tr key={h.id}>
                  <td className="px-5 py-3 font-medium text-slate-900">{h.title}</td>
                  <td className="px-5 py-3"><Badge tone="blue">{h.format.toUpperCase()}</Badge></td>
                  <td className="px-5 py-3 font-mono text-[11px] text-slate-500">{h.filters_json}</td>
                  <td className="px-5 py-3 text-slate-500">{formatDate(h.created_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
};
