import React, { useEffect, useState } from "react";
import { Download, Key, Plus, Trash2, UploadCloud, Webhook } from "lucide-react";
import { api } from "@/services/api";
import { useAuthStore } from "@/store/authStore";
import { formatDate } from "@/utils/format";
import { Badge, Button, Card, CardHeader, Input, Select } from "@/components/ui/Primitives";

export const ImportIntegrationPage: React.FC = () => {
  const { user } = useAuthStore();
  const isAdmin = user?.role === "super_admin" || user?.role === "org_admin";
  const canWrite = user?.role !== "viewer";

  const [file, setFile] = useState<File | null>(null);
  const [importType, setImportType] = useState("customers");
  const [preview, setPreview] = useState<any>(null);
  const [mapping, setMapping] = useState<Record<string, string>>({});
  const [result, setResult] = useState<any>(null);
  const [history, setHistory] = useState<any[]>([]);
  const [busy, setBusy] = useState(false);

  const [apiKeys, setApiKeys] = useState<any[]>([]);
  const [newKeyName, setNewKeyName] = useState("");
  const [createdSecret, setCreatedSecret] = useState("");
  const [webhooks, setWebhooks] = useState<any[]>([]);
  const [hookForm, setHookForm] = useState({ name: "", url: "" });

  const loadAll = async () => {
    try {
      const hRes = await api.get("/imports/history");
      setHistory(hRes.data.items);
      if (isAdmin) {
        const [kRes, wRes] = await Promise.all([
          api.get("/integrations/api-keys"),
          api.get("/integrations/webhooks"),
        ]);
        setApiKeys(kRes.data.items);
        setWebhooks(wRes.data.items);
      }
    } catch {
      // ignore
    }
  };

  useEffect(() => {
    loadAll();
  }, [isAdmin]);

  const handlePreview = async () => {
    if (!file) return;
    setBusy(true);
    setResult(null);
    try {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("import_type", importType);
      const { data } = await api.post("/imports/preview", fd, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      setPreview(data);
      const cleanMap: Record<string, string> = {};
      Object.entries(data.suggested_mapping || {}).forEach(([k, v]) => {
        if (v) cleanMap[k] = String(v);
      });
      setMapping(cleanMap);
    } catch (err: any) {
      alert(err.response?.data?.detail || "Failed to parse file");
    } finally {
      setBusy(false);
    }
  };

  const handleImport = async () => {
    if (!file) return;
    setBusy(true);
    try {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("import_type", importType);
      fd.append("mapping_json", JSON.stringify(mapping));
      const { data } = await api.post("/imports/execute", fd, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      setResult(data);
      loadAll();
    } catch (err: any) {
      alert(err.response?.data?.detail || "Import failed");
    } finally {
      setBusy(false);
    }
  };

  const downloadErrors = async (importId: number) => {
    const res = await api.get(`/imports/${importId}/errors`, { responseType: "blob" });
    const url = URL.createObjectURL(res.data);
    const a = document.createElement("a");
    a.href = url;
    a.download = `import_${importId}_errors.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const createKey = async (e: React.FormEvent) => {
    e.preventDefault();
    const { data } = await api.post("/integrations/api-keys", { name: newKeyName });
    setCreatedSecret(data.secret_key);
    setNewKeyName("");
    loadAll();
  };

  const createHook = async (e: React.FormEvent) => {
    e.preventDefault();
    await api.post("/integrations/webhooks", { name: hookForm.name, url: hookForm.url });
    setHookForm({ name: "", url: "" });
    loadAll();
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Data Import & API Integrations</h1>
        <p className="mt-1 text-sm text-slate-500">
          Upload CSV/Excel records with column mapping, duplicate detection, and manage REST API keys & webhooks.
        </p>
      </div>

      {/* File Upload & Mapping */}
      {canWrite && (
        <Card className="p-6 space-y-5">
          <div className="flex flex-col gap-4 md:flex-row md:items-end">
            <div className="flex-1">
              <label className="mb-1 block text-xs font-medium text-slate-700">Select CSV or XLSX File</label>
              <Input
                type="file"
                accept=".csv,.xlsx,.xls"
                onChange={(e) => {
                  setFile(e.target.files?.[0] || null);
                  setPreview(null);
                  setResult(null);
                }}
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">Dataset Type</label>
              <Select value={importType} onChange={(e) => setImportType(e.target.value)}>
                <option value="customers">Customers</option>
                <option value="transactions">Transactions</option>
              </Select>
            </div>
            <Button onClick={handlePreview} disabled={!file || busy}>
              <UploadCloud className="h-4 w-4" /> {busy ? "Parsing..." : "Preview & Detect Columns"}
            </Button>
          </div>

          {preview && (
            <div className="space-y-4 border-t border-slate-100 pt-5">
              <div className="flex items-center justify-between">
                <div className="text-sm font-semibold text-slate-900">
                  Detected {preview.total_rows} rows • Map source columns to InsightCRM fields
                </div>
                <Button onClick={handleImport} disabled={busy}>
                  Confirm & Execute Import
                </Button>
              </div>

              <div className="grid gap-3 sm:grid-cols-3">
                {Object.keys(preview.suggested_mapping).map((field) => (
                  <div key={field} className="rounded-lg border border-slate-200 p-2.5">
                    <div className="mb-1 text-[11px] font-semibold uppercase text-slate-500">{field}</div>
                    <Select
                      className="w-full text-xs"
                      value={mapping[field] || ""}
                      onChange={(e) => setMapping({ ...mapping, [field]: e.target.value })}
                    >
                      <option value="">-- Skip --</option>
                      {preview.detected_columns.map((col: string) => (
                        <option key={col} value={col}>{col}</option>
                      ))}
                    </Select>
                  </div>
                ))}
              </div>
            </div>
          )}

          {result && (
            <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 text-xs">
              <div className="flex items-center justify-between">
                <span className="font-semibold text-slate-900">
                  Import Summary: {result.successful_records} succeeded, {result.failed_records} failed (Total {result.total_records})
                </span>
                {result.failed_records > 0 && (
                  <Button variant="outline" size="sm" onClick={() => downloadErrors(result.import_id)}>
                    <Download className="h-3.5 w-3.5" /> Download Error Report
                  </Button>
                )}
              </div>
              {result.errors?.length > 0 && (
                <ul className="mt-2 list-disc space-y-1 pl-4 text-rose-700">
                  {result.errors.slice(0, 5).map((e: any, idx: number) => (
                    <li key={idx}>Row {e.row}: {e.error}</li>
                  ))}
                </ul>
              )}
            </div>
          )}
        </Card>
      )}

      {/* Import History */}
      <Card className="overflow-hidden">
        <CardHeader title="Import History" />
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-200 bg-slate-50 uppercase text-slate-500">
              <tr>
                <th className="px-5 py-3">Filename</th>
                <th className="px-5 py-3">Type</th>
                <th className="px-5 py-3">Total</th>
                <th className="px-5 py-3">Succeeded</th>
                <th className="px-5 py-3">Failed</th>
                <th className="px-5 py-3">Status</th>
                <th className="px-5 py-3">Date</th>
                <th className="px-5 py-3 text-right">Errors</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {history.map((h) => (
                <tr key={h.id}>
                  <td className="px-5 py-3 font-medium text-slate-900">{h.filename}</td>
                  <td className="px-5 py-3">{h.import_type}</td>
                  <td className="px-5 py-3">{h.total_records}</td>
                  <td className="px-5 py-3 text-emerald-700 font-semibold">{h.successful_records}</td>
                  <td className="px-5 py-3 text-rose-600 font-semibold">{h.failed_records}</td>
                  <td className="px-5 py-3">
                    <Badge tone={h.status === "completed" ? "green" : h.status === "partial" ? "amber" : "red"}>
                      {h.status}
                    </Badge>
                  </td>
                  <td className="px-5 py-3 text-slate-500">{formatDate(h.created_at)}</td>
                  <td className="px-5 py-3 text-right">
                    {h.failed_records > 0 && (
                      <Button variant="ghost" size="sm" onClick={() => downloadErrors(h.id)}>
                        <Download className="h-3.5 w-3.5" />
                      </Button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      {/* API Keys & Webhooks (Admin only) */}
      {isAdmin && (
        <div className="grid gap-6 lg:grid-cols-2">
          <Card>
            <CardHeader title="REST API Keys" subtitle="Authenticate POST /api/v1/external/customers via X-API-Key" />
            <div className="space-y-4 p-6">
              <form onSubmit={createKey} className="flex gap-2">
                <Input
                  required
                  placeholder="Key label (e.g. Stripe Sync)"
                  value={newKeyName}
                  onChange={(e) => setNewKeyName(e.target.value)}
                />
                <Button type="submit"><Key className="h-4 w-4" /> Generate</Button>
              </form>
              {createdSecret && (
                <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-3 font-mono text-xs text-emerald-900">
                  Copy secret now (shown once): <strong>{createdSecret}</strong>
                </div>
              )}
              <div className="divide-y divide-slate-100 text-xs">
                {apiKeys.map((k) => (
                  <div key={k.id} className="flex items-center justify-between py-2.5">
                    <div>
                      <div className="font-semibold text-slate-800">{k.name}</div>
                      <div className="font-mono text-[11px] text-slate-400">{k.key_prefix}••••••••</div>
                    </div>
                    <div className="flex items-center gap-2">
                      <Badge tone={k.is_active ? "green" : "slate"}>{k.is_active ? "Active" : "Revoked"}</Badge>
                      {k.is_active && (
                        <button
                          onClick={async () => {
                            await api.delete(`/integrations/api-keys/${k.id}`);
                            loadAll();
                          }}
                          className="text-slate-400 hover:text-rose-600"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </Card>

          <Card>
            <CardHeader title="Webhooks" subtitle="Subscribe external services to customer and transaction events" />
            <div className="space-y-4 p-6">
              <form onSubmit={createHook} className="grid gap-2 sm:grid-cols-3">
                <Input
                  required
                  placeholder="Webhook name"
                  value={hookForm.name}
                  onChange={(e) => setHookForm({ ...hookForm, name: e.target.value })}
                />
                <Input
                  required
                  type="url"
                  placeholder="https://example.com/hook"
                  value={hookForm.url}
                  onChange={(e) => setHookForm({ ...hookForm, url: e.target.value })}
                />
                <Button type="submit"><Plus className="h-4 w-4" /> Add Hook</Button>
              </form>
              <div className="divide-y divide-slate-100 text-xs">
                {webhooks.map((w) => (
                  <div key={w.id} className="flex items-center justify-between py-2.5">
                    <div>
                      <div className="flex items-center gap-1.5 font-semibold text-slate-800">
                        <Webhook className="h-3.5 w-3.5 text-brand-600" /> {w.name}
                      </div>
                      <div className="text-[11px] text-slate-400">{w.url}</div>
                    </div>
                    <button
                      onClick={async () => {
                        await api.delete(`/integrations/webhooks/${w.id}`);
                        loadAll();
                      }}
                      className="text-slate-400 hover:text-rose-600"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                ))}
              </div>
            </div>
          </Card>
        </div>
      )}
    </div>
  );
};
