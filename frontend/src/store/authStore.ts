import { create } from "zustand";
import { api } from "@/services/api";
import type { User } from "@/types";

interface AuthState {
  token: string | null;
  user: User | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (payload: {
    full_name: string;
    email: string;
    password: string;
    organization_name: string;
    industry: string;
  }) => Promise<void>;
  logout: () => Promise<void>;
  refreshMe: () => Promise<void>;
  setUser: (user: User) => void;
}

const storedToken = localStorage.getItem("insightcrm_token");
const storedUserRaw = localStorage.getItem("insightcrm_user");
let parsedUser: User | null = null;
try {
  parsedUser = storedUserRaw ? JSON.parse(storedUserRaw) : null;
} catch {
  parsedUser = null;
}

export const useAuthStore = create<AuthState>((set) => ({
  token: storedToken,
  user: parsedUser,
  loading: false,

  login: async (email, password) => {
    set({ loading: true });
    try {
      const { data } = await api.post("/auth/login", { email, password });
      localStorage.setItem("insightcrm_token", data.access_token);
      localStorage.setItem("insightcrm_user", JSON.stringify(data.user));
      set({ token: data.access_token, user: data.user, loading: false });
    } catch (err) {
      set({ loading: false });
      throw err;
    }
  },

  register: async (payload) => {
    set({ loading: true });
    try {
      const { data } = await api.post("/auth/register", payload);
      localStorage.setItem("insightcrm_token", data.access_token);
      localStorage.setItem("insightcrm_user", JSON.stringify(data.user));
      set({ token: data.access_token, user: data.user, loading: false });
    } catch (err) {
      set({ loading: false });
      throw err;
    }
  },

  logout: async () => {
    try {
      await api.post("/auth/logout");
    } catch {
      // ignore
    }
    localStorage.removeItem("insightcrm_token");
    localStorage.removeItem("insightcrm_user");
    set({ token: null, user: null });
  },

  refreshMe: async () => {
    try {
      const { data } = await api.get("/auth/me");
      localStorage.setItem("insightcrm_user", JSON.stringify(data));
      set({ user: data });
    } catch {
      localStorage.removeItem("insightcrm_token");
      localStorage.removeItem("insightcrm_user");
      set({ token: null, user: null });
    }
  },

  setUser: (user) => {
    localStorage.setItem("insightcrm_user", JSON.stringify(user));
    set({ user });
  },
}));
