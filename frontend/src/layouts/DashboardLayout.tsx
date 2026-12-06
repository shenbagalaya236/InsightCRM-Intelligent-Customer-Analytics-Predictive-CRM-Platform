import React, { useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  Activity,
  BarChart3,
  BrainCircuit,
  DollarSign,
  FileSpreadsheet,
  LayoutDashboard,
  LogOut,
  Menu,
  PieChart,
  Settings,
  ShieldCheck,
  Sparkles,
  TrendingUp,
  UploadCloud,
  Users,
  X,
} from "lucide-react";
import { useAuthStore } from "@/store/authStore";
import { ROLE_DISPLAY, cn } from "@/utils/format";

const NAV_ITEMS = [
  { to: "/dashboard", label: "Overview", icon: LayoutDashboard },
  { to: "/customers", label: "Customers", icon: Users },
  { to: "/segmentation", label: "Segmentation", icon: PieChart },
  { to: "/revenue", label: "Revenue & Sales", icon: DollarSign },
  { to: "/retention-churn", label: "Retention & Churn", icon: Activity },
  { to: "/clv", label: "CLV Prediction", icon: TrendingUp },
  { to: "/insights", label: "AI Insights", icon: Sparkles },
  { to: "/reports", label: "Reports Center", icon: FileSpreadsheet },
  { to: "/import", label: "Data Import & API", icon: UploadCloud },
];

export const DashboardLayout: React.FC = () => {
  const { user, logout } = useAuthStore();
  const navigate = useNavigate();
  const [mobileOpen, setMobileOpen] = useState(false);

  const isAdmin = user?.role === "super_admin" || user?.role === "org_admin";

  const handleLogout = async () => {
    await logout();
    navigate("/login");
  };

  const sidebarContent = (
    <div className="flex h-full flex-col bg-navy-950 text-slate-300">
      <div className="flex items-center justify-between border-b border-slate-800/80 px-5 py-5">
        <div className="flex items-center gap-3">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-brand-600 text-white shadow-md">
            <BarChart3 className="h-5 w-5" />
          </div>
          <div>
            <div className="text-base font-bold tracking-tight text-white">InsightCRM</div>
            <div className="text-[11px] text-slate-400">Customer Intelligence</div>
          </div>
        </div>
        <button onClick={() => setMobileOpen(false)} className="rounded-lg p-1 text-slate-400 lg:hidden">
          <X className="h-5 w-5" />
        </button>
      </div>

      <nav className="scrollbar-thin flex-1 space-y-1 overflow-y-auto px-3 py-4">
        <div className="px-3 pb-1.5 text-[10px] font-semibold uppercase tracking-wider text-slate-500">
          Analytics & CRM
        </div>
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.to}
              to={item.to}
              onClick={() => setMobileOpen(false)}
              className={({ isActive }) =>
                cn(
                  "flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors",
                  isActive
                    ? "bg-brand-600/20 text-white ring-1 ring-brand-500/40"
                    : "text-slate-400 hover:bg-slate-800/60 hover:text-white"
                )
              }
            >
              <Icon className="h-4 w-4 shrink-0" />
              <span>{item.label}</span>
            </NavLink>
          );
        })}

        <div className="px-3 pb-1.5 pt-5 text-[10px] font-semibold uppercase tracking-wider text-slate-500">
          Administration
        </div>
        {isAdmin && (
          <NavLink
            to="/users"
            onClick={() => setMobileOpen(false)}
            className={({ isActive }) =>
              cn(
                "flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors",
                isActive
                  ? "bg-brand-600/20 text-white ring-1 ring-brand-500/40"
                  : "text-slate-400 hover:bg-slate-800/60 hover:text-white"
              )
            }
          >
            <ShieldCheck className="h-4 w-4 shrink-0" />
            <span>User Management</span>
          </NavLink>
        )}
        <NavLink
          to="/settings"
          onClick={() => setMobileOpen(false)}
          className={({ isActive }) =>
            cn(
              "flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors",
              isActive
                ? "bg-brand-600/20 text-white ring-1 ring-brand-500/40"
                : "text-slate-400 hover:bg-slate-800/60 hover:text-white"
            )
          }
        >
          <Settings className="h-4 w-4 shrink-0" />
          <span>Settings & Profile</span>
        </NavLink>
      </nav>

      <div className="border-t border-slate-800/80 p-4">
        <div className="mb-3 rounded-lg bg-slate-900/90 px-3 py-2.5">
          <div className="flex items-center gap-2 text-xs font-medium text-white">
            <BrainCircuit className="h-3.5 w-3.5 text-brand-500" />
            <span className="truncate">{user?.organization_name || "Organization"}</span>
          </div>
          <div className="mt-1 text-[11px] text-slate-400">
            Role: <span className="text-slate-200">{ROLE_DISPLAY[user?.role || "viewer"]}</span>
          </div>
        </div>
        <button
          onClick={handleLogout}
          className="flex w-full items-center justify-center gap-2 rounded-lg border border-slate-700/80 px-3 py-2 text-xs font-medium text-slate-300 transition hover:bg-slate-800 hover:text-white"
        >
          <LogOut className="h-3.5 w-3.5" />
          Sign Out
        </button>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-slate-50">
      {/* Desktop Sidebar */}
      <aside className="hidden w-64 shrink-0 lg:block">{sidebarContent}</aside>

      {/* Mobile Sidebar Overlay */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="fixed inset-0 bg-slate-900/60" onClick={() => setMobileOpen(false)} />
          <div className="relative z-10 w-64">{sidebarContent}</div>
        </div>
      )}

      {/* Main Content */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between border-b border-slate-200 bg-white/95 px-4 backdrop-blur-sm sm:px-6 lg:px-8">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setMobileOpen(true)}
              className="rounded-lg border border-slate-200 p-2 text-slate-600 lg:hidden"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="hidden text-xs font-medium text-slate-500 sm:block">
              Turn Customer Data Into Business Decisions.
            </div>
          </div>

          <div className="flex items-center gap-3">
            {user?.organization_name?.includes("Demo") && (
              <span className="hidden rounded-full border border-amber-200 bg-amber-50 px-2.5 py-0.5 text-[11px] font-medium text-amber-700 md:inline-flex">
                Synthetic Demo Dataset
              </span>
            )}
            <div className="flex items-center gap-2.5 rounded-full border border-slate-200 bg-slate-50 py-1 pl-1.5 pr-3">
              <div className="flex h-7 w-7 items-center justify-center rounded-full bg-navy-900 text-xs font-semibold text-white">
                {user?.full_name?.slice(0, 2).toUpperCase() || "IC"}
              </div>
              <div className="text-left leading-tight">
                <div className="text-xs font-semibold text-slate-800">{user?.full_name}</div>
                <div className="text-[10px] text-slate-500">{ROLE_DISPLAY[user?.role || "viewer"]}</div>
              </div>
            </div>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 lg:p-8">
          <Outlet />
        </main>
      </div>
    </div>
  );
};
