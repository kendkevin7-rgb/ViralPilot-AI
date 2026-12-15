"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";

import { apiFetch, clearTokens, getAccessToken, getStoredOrgId, setStoredOrgId, setTokens } from "@/lib/api";
import type {
  AuthResponse,
  MeResponse,
  OrganizationMembership,
  User,
} from "@/types";

interface RegisterInput {
  full_name: string;
  email: string;
  password: string;
  organization_name: string;
  accept_terms: boolean;
}

interface AuthContextValue {
  user: User | null;
  organizations: OrganizationMembership[];
  selectedOrgId: string | null;
  selectedOrganization: OrganizationMembership | null;
  isReady: boolean;
  login: (email: string, password: string) => Promise<AuthResponse>;
  register: (input: RegisterInput) => Promise<AuthResponse>;
  logout: () => Promise<void>;
  refreshMe: () => Promise<MeResponse>;
  selectOrganization: (orgId: string) => void;
  updateUser: (user: User) => void;
  clearSession: () => void;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const [user, setUser] = useState<User | null>(null);
  const [organizations, setOrganizations] = useState<OrganizationMembership[]>([]);
  const [selectedOrgId, setSelectedOrgId] = useState<string | null>(null);
  const [isReady, setIsReady] = useState(false);

  const applyMemberships = useCallback((memberships: OrganizationMembership[]) => {
    setOrganizations(memberships);
    const stored = getStoredOrgId();
    const validStored = memberships.find((org) => org.id === stored);
    const fallback = memberships[0] ?? null;
    const next = validStored ?? fallback;
    setSelectedOrgId(next?.id ?? null);
    setStoredOrgId(next?.id ?? null);
  }, []);

  useEffect(() => {
    let cancelled = false;
    async function bootstrap() {
      if (!getAccessToken()) {
        setIsReady(true);
        return;
      }
      try {
        const me = await apiFetch<MeResponse>("/auth/me");
        if (cancelled) return;
        setUser(me.user);
        applyMemberships(me.organizations);
      } catch {
        if (cancelled) return;
        clearTokens();
        setUser(null);
        setOrganizations([]);
      } finally {
        if (!cancelled) setIsReady(true);
      }
    }
    bootstrap();
    return () => {
      cancelled = true;
    };
  }, [applyMemberships]);

  const login = useCallback(
    async (email: string, password: string) => {
      const response = await apiFetch<AuthResponse>("/auth/login", {
        method: "POST",
        body: { email, password },
        auth: false,
        retryOn401: false,
      });
      setTokens(response);
      setUser(response.user);
      applyMemberships(response.organizations);
      return response;
    },
    [applyMemberships],
  );

  const register = useCallback(
    async (input: RegisterInput) => {
      const response = await apiFetch<AuthResponse>("/auth/register", {
        method: "POST",
        body: input,
        auth: false,
        retryOn401: false,
      });
      setTokens(response);
      setUser(response.user);
      applyMemberships(response.organizations);
      return response;
    },
    [applyMemberships],
  );

  const clearSession = useCallback(() => {
    clearTokens();
    setUser(null);
    setOrganizations([]);
    setSelectedOrgId(null);
    setStoredOrgId(null);
  }, []);

  const logout = useCallback(async () => {
    try {
      const refresh = window.localStorage.getItem("vp_refresh_token");
      if (refresh) {
        await apiFetch("/auth/logout", {
          method: "POST",
          body: { refresh_token: refresh },
          retryOn401: false,
        });
      }
    } catch {
      // Signing out locally must always succeed.
    } finally {
      clearSession();
      router.replace("/login");
    }
  }, [clearSession, router]);

  const refreshMe = useCallback(async () => {
    const me = await apiFetch<MeResponse>("/auth/me");
    setUser(me.user);
    applyMemberships(me.organizations);
    return me;
  }, [applyMemberships]);

  const selectOrganization = useCallback((orgId: string) => {
    setSelectedOrgId(orgId);
    setStoredOrgId(orgId);
  }, []);

  const updateUser = useCallback((nextUser: User) => {
    setUser(nextUser);
  }, []);

  const selectedOrganization = useMemo(
    () => organizations.find((org) => org.id === selectedOrgId) ?? null,
    [organizations, selectedOrgId],
  );

  const value = useMemo(
    () => ({
      user,
      organizations,
      selectedOrgId,
      selectedOrganization,
      isReady,
      login,
      register,
      logout,
      refreshMe,
      selectOrganization,
      updateUser,
      clearSession,
    }),
    [
      user,
      organizations,
      selectedOrgId,
      selectedOrganization,
      isReady,
      login,
      register,
      logout,
      refreshMe,
      selectOrganization,
      updateUser,
      clearSession,
    ],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return context;
}
