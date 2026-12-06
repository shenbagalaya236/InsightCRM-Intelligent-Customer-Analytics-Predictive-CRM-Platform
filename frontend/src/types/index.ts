export type UserRole = "super_admin" | "org_admin" | "manager" | "analyst" | "viewer";

export interface User {
  id: number;
  full_name: string;
  email: string;
  organization_id: number;
  organization_name?: string;
  role: UserRole;
  status: string;
  created_at: string;
  last_login?: string | null;
}

export interface KPIItem {
  key: string;
  label: string;
  current_value: number;
  previous_value: number;
  percentage_change: number;
  trend: "up" | "down" | "neutral";
  is_positive: boolean;
  format: "number" | "currency" | "percent";
}

export interface DashboardData {
  range_label: string;
  kpis: KPIItem[];
  total_refunds: number;
  charts: {
    revenue_trends: { month: string; revenue: number; orders: number }[];
    customer_acquisition: { month: string; new_customers: number }[];
    customer_segmentation: { segment: string; count: number; revenue: number }[];
    customer_retention: { month: string; retention_rate: number }[];
    sales_performance: { category: string; revenue: number; units: number }[];
    customer_activity: { month: string; active_customers: number; orders: number }[];
    geographic_distribution: { region: string; customers: number; revenue: number }[];
  };
}

export interface Customer {
  id: number;
  organization_id: number;
  company_id?: number | null;
  first_name: string;
  last_name: string;
  email: string;
  phone?: string | null;
  company_name?: string | null;
  industry?: string | null;
  location?: string | null;
  region?: string | null;
  registration_date: string;
  status: string;
  source?: string | null;
  total_purchases: number;
  total_revenue: number;
  last_purchase_date?: string | null;
  last_interaction_date?: string | null;
  assigned_account_manager_id?: number | null;
  is_synthetic: boolean;
}
