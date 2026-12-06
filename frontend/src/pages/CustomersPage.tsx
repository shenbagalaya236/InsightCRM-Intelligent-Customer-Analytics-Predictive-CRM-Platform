import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Download, Edit2, Eye, Plus, Search, Trash2 } from "lucide-react";
import { api } from "@/services/api";
import { useAuthStore } from "@/store/authStore";
import type { Customer } from "@/types";
import { formatCurrency, formatDate } from "@/utils/format";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  ErrorBanner,
  Input,
  Modal,
  Select,
  Skeleton,
} from "@/components/ui/Primitives";

export const CustomersPage: React.FC = () => {
  const { user } = useAuthStore();
  const canWrite = user?.role !== "viewer";

  const [items, setItems] = useState<Customer[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [industryFilter, setIndustryFilter] = useState("");
  const [regionFilter, setRegionFilter] = useState("");
  const [sortBy, setSortBy] = useState("total_revenue");
  const [sortDir, setSortDir] = useState("desc");
  const [filterOpts, setFilterOpts] = useState<{ industries: string[]; regions: string[] }>({
    industries: [],
    regions: [],
  });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState<Customer | null>(null);
  const [form, setForm] = useState({
    first_name: "",
    last_name: "",
    email: "",
    phone: "",
    company_name: "",
    industry: "SaaS & Cloud",
    location: "New York, USA",
    region: "North America",
    status: "active",
    source: "Direct",
  });

  const loadOptions = async () => {
    try {
      const { data } = await api.get("/customers/filters/options");
      setFilterOpts(data);
    } catch {
      // ignore
    }
  };

  const loadCustomers = async () => {
    setLoading(true);
    setError("");
    try {
      const { data } = await api.get("/customers", {
        params: {
          search: search || undefined,
          status: statusFilter || undefined,
          industry: industryFilter || undefined,
          region: regionFilter || undefined,
          sort_by: sortBy,
          sort_dir: sortDir,
          page,
          page_size: 15,
        },
      });
      setItems(data.items);
      setTotal(data.total);
      setTotalPages(data.total_pages);
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to load customers");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadOptions();
  }, []);

  useEffect(() => {
    loadCustomers();
  }, [page, search, statusFilter, industryFilter, regionFilter, sortBy, sortDir]);

  const openCreate = () => {
    setEditing(null);
    setForm({
      first_name: "",
      last_name: "",
      email: "",
      phone: "",
      company_name: "",
      industry: "SaaS & Cloud",
      location: "New York, USA",
      region: "North America",
      status: "active",
      source: "Direct",
    });
    setModalOpen(true);
  };

  const openEdit = (c: Customer) => {
    setEditing(c);
    setForm({
      first_name: c.first_name,
      last_name: c.last_name,
      email: c.email,
      phone: c.phone || "",
      company_name: c.company_name || "",
      industry: c.industry || "SaaS & Cloud",
      location: c.location || "",
      region: c.region || "North America",
      status: c.status,
      source: c.source || "Direct",
    });
    setModalOpen(true);
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      if (editing) {
        await api.put(`/customers/${editing.id}`, form);
      } else {
        await api.post("/customers", form);
      }
      setModalOpen(false);
      loadCustomers();
    } catch (err: any) {
      alert(err.response?.data?.detail || "Save failed");
    }
  };

  const handleDelete = async (id: number) => {
    if (!confirm("Delete this customer record?")) return;
    try {
      await api.delete(`/customers/${id}`);
      loadCustomers();
    } catch (err: any) {
      alert(err.response?.data?.detail || "Delete failed");
    }
  };

  const exportCsv = async () => {
    const res = await api.get("/customers/export/csv", {
      params: { status: statusFilter || undefined, industry: industryFilter || undefined, region: regionFilter || undefined },
      responseType: "blob",
    });
    const url = URL.createObjectURL(res.data);
    const a = document.createElement("a");
    a.href = url;
    a.download = "insightcrm_customers.csv";
    a.click();
    URL.revokeObjectURL(url);
  };

  const statusTone = (s: string) =>
    s === "active" ? "green" : s === "at_risk" ? "amber" : "red";

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Customer Directory</h1>
          <p className="mt-1 text-sm text-slate-500">
            Manage {total.toLocaleString()} customer accounts with real-time revenue and lifecycle tracking.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="outline" onClick={exportCsv}>
            <Download className="h-4 w-4" /> Export CSV
          </Button>
          {canWrite && (
            <Button onClick={openCreate}>
              <Plus className="h-4 w-4" /> Add Customer
            </Button>
          )}
        </div>
      </div>

      {/* Filters */}
      <Card className="p-4">
        <div className="grid gap-3 md:grid-cols-5">
          <div className="relative md:col-span-2">
            <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
            <Input
              placeholder="Search name, email, company, city..."
              value={search}
              onChange={(e) => {
                setPage(1);
                setSearch(e.target.value);
              }}
              className="pl-9"
            />
          </div>
          <Select
            value={statusFilter}
            onChange={(e) => {
              setPage(1);
              setStatusFilter(e.target.value);
            }}
          >
            <option value="">All Lifecycle Filters</option>
            <option value="active">Active Customers</option>
            <option value="inactive">Inactive Customers</option>
            <option value="new">New Customers (30d)</option>
            <option value="high_value">High-Value ($2.5k+)</option>
            <option value="at_risk">At-Risk Customers</option>
          </Select>
          <Select
            value={industryFilter}
            onChange={(e) => {
              setPage(1);
              setIndustryFilter(e.target.value);
            }}
          >
            <option value="">All Industries</option>
            {filterOpts.industries.map((ind) => (
              <option key={ind} value={ind}>
                {ind}
              </option>
            ))}
          </Select>
          <Select
            value={regionFilter}
            onChange={(e) => {
              setPage(1);
              setRegionFilter(e.target.value);
            }}
          >
            <option value="">All Regions</option>
            {filterOpts.regions.map((r) => (
              <option key={r} value={r}>
                {r}
              </option>
            ))}
          </Select>
        </div>
      </Card>

      {error && <ErrorBanner message={error} onRetry={loadCustomers} />}

      <Card className="overflow-hidden">
        {loading ? (
          <div className="space-y-3 p-6">
            {Array.from({ length: 6 }).map((_, i) => (
              <Skeleton key={i} className="h-12" />
            ))}
          </div>
        ) : items.length === 0 ? (
          <div className="p-6">
            <EmptyState title="No customers match filters" description="Try clearing search or filter selections." />
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 bg-slate-50 text-xs font-semibold uppercase tracking-wider text-slate-500">
                <tr>
                  <th className="px-5 py-3.5">Customer</th>
                  <th className="px-5 py-3.5">Company & Industry</th>
                  <th className="px-5 py-3.5">Region</th>
                  <th className="px-5 py-3.5">Status</th>
                  <th
                    className="cursor-pointer px-5 py-3.5"
                    onClick={() => {
                      setSortBy("total_purchases");
                      setSortDir(sortDir === "desc" ? "asc" : "desc");
                    }}
                  >
                    Orders
                  </th>
                  <th
                    className="cursor-pointer px-5 py-3.5"
                    onClick={() => {
                      setSortBy("total_revenue");
                      setSortDir(sortDir === "desc" ? "asc" : "desc");
                    }}
                  >
                    Total Revenue
                  </th>
                  <th className="px-5 py-3.5">Last Purchase</th>
                  <th className="px-5 py-3.5 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {items.map((c) => (
                  <tr key={c.id} className="hover:bg-slate-50/80">
                    <td className="px-5 py-3.5">
                      <Link to={`/customers/${c.id}`} className="font-semibold text-brand-700 hover:underline">
                        {c.first_name} {c.last_name}
                      </Link>
                      <div className="text-xs text-slate-500">{c.email}</div>
                    </td>
                    <td className="px-5 py-3.5">
                      <div className="font-medium text-slate-800">{c.company_name || "—"}</div>
                      <div className="text-xs text-slate-500">{c.industry}</div>
                    </td>
                    <td className="px-5 py-3.5 text-slate-600">
                      <div>{c.region}</div>
                      <div className="text-xs text-slate-400">{c.location}</div>
                    </td>
                    <td className="px-5 py-3.5">
                      <Badge tone={statusTone(c.status)}>{c.status.replace("_", " ")}</Badge>
                    </td>
                    <td className="px-5 py-3.5 font-medium text-slate-700">{c.total_purchases}</td>
                    <td className="px-5 py-3.5 font-semibold text-slate-900">{formatCurrency(c.total_revenue)}</td>
                    <td className="px-5 py-3.5 text-xs text-slate-500">{formatDate(c.last_purchase_date)}</td>
                    <td className="px-5 py-3.5 text-right">
                      <div className="inline-flex items-center gap-1">
                        <Link
                          to={`/customers/${c.id}`}
                          className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 hover:text-brand-600"
                          title="View Profile"
                        >
                          <Eye className="h-4 w-4" />
                        </Link>
                        {canWrite && (
                          <>
                            <button
                              onClick={() => openEdit(c)}
                              className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 hover:text-slate-800"
                              title="Edit"
                            >
                              <Edit2 className="h-4 w-4" />
                            </button>
                            <button
                              onClick={() => handleDelete(c.id)}
                              className="rounded-lg p-1.5 text-slate-500 hover:bg-rose-50 hover:text-rose-600"
                              title="Delete"
                            >
                              <Trash2 className="h-4 w-4" />
                            </button>
                          </>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {/* Pagination */}
        <div className="flex items-center justify-between border-t border-slate-100 px-5 py-3 text-xs text-slate-500">
          <span>
            Page {page} of {totalPages} ({total} total)
          </span>
          <div className="flex gap-2">
            <Button variant="outline" size="sm" disabled={page <= 1} onClick={() => setPage(page - 1)}>
              Previous
            </Button>
            <Button variant="outline" size="sm" disabled={page >= totalPages} onClick={() => setPage(page + 1)}>
              Next
            </Button>
          </div>
        </div>
      </Card>

      <Modal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title={editing ? "Edit Customer" : "Add New Customer"}
      >
        <form onSubmit={handleSave} className="grid gap-4 sm:grid-cols-2">
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">First Name</label>
            <Input required value={form.first_name} onChange={(e) => setForm({ ...form, first_name: e.target.value })} />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">Last Name</label>
            <Input required value={form.last_name} onChange={(e) => setForm({ ...form, last_name: e.target.value })} />
          </div>
          <div className="sm:col-span-2">
            <label className="mb-1 block text-xs font-medium text-slate-700">Email</label>
            <Input type="email" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">Phone</label>
            <Input value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">Company</label>
            <Input value={form.company_name} onChange={(e) => setForm({ ...form, company_name: e.target.value })} />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">Industry</label>
            <Input value={form.industry} onChange={(e) => setForm({ ...form, industry: e.target.value })} />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">Region</label>
            <Input value={form.region} onChange={(e) => setForm({ ...form, region: e.target.value })} />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">Location</label>
            <Input value={form.location} onChange={(e) => setForm({ ...form, location: e.target.value })} />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700">Status</label>
            <Select className="w-full" value={form.status} onChange={(e) => setForm({ ...form, status: e.target.value })}>
              <option value="active">Active</option>
              <option value="at_risk">At Risk</option>
              <option value="inactive">Inactive</option>
            </Select>
          </div>
          <div className="flex justify-end gap-2 pt-2 sm:col-span-2">
            <Button type="button" variant="outline" onClick={() => setModalOpen(false)}>
              Cancel
            </Button>
            <Button type="submit">{editing ? "Save Changes" : "Create Customer"}</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
};
