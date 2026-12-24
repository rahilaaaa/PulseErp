
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";

import { getCompanyContext } from "../members/api/memberships";
import { useAuth } from "../auth/AuthContext";

interface PermissionContextType {
  permissions: string[];
  loading: boolean;
  error: string | null;
  hasPermission: (permission: string) => boolean;
  hasAnyPermission: (permissions: string[]) => boolean;
  hasAllPermissions: (permissions: string[]) => boolean;
  refreshPermissions: () => Promise<void>;
}

interface PermissionState {
  userId: number | null;
  companyId: number | null;
  permissions: string[];
  loading: boolean;
  error: string | null;
}

const PermissionContext =
  createContext<PermissionContextType | undefined>(undefined);

const initialState: PermissionState = {
  userId: null,
  companyId: null,
  permissions: [],
  loading: false,
  error: null,
};

export function PermissionProvider({
  children,
}: {
  children: ReactNode;
}) {
  const { user, activeCompany } = useAuth();

  const [state, setState] =
    useState<PermissionState>(initialState);
  const requestGeneration = useRef(0);

  const activeCompanyId = activeCompany?.id ?? null;
  const activeUserId = user?.id ?? null;
  const isAuthenticated = Boolean(user);

  const refreshPermissions = useCallback(async () => {
    const generation = ++requestGeneration.current;
    if (!isAuthenticated || activeCompanyId === null) {
      setState(initialState);
      return;
    }

    const requestedCompanyId = activeCompanyId;
    const requestedUserId = activeUserId;

    setState({
      userId: requestedUserId,
      companyId: requestedCompanyId,
      permissions: [],
      loading: true,
      error: null,
    });

    try {
      const response = await getCompanyContext();

      if (response.company.id !== requestedCompanyId) {
        throw new Error(
          "The returned company context does not match the active company.",
        );
      }

      setState((previous) => {
        // A later refresh or company change supersedes this response.
        if (generation !== requestGeneration.current || previous.companyId !== requestedCompanyId || previous.userId !== requestedUserId) {
          return previous;
        }

        return {
          userId: requestedUserId,
          companyId: requestedCompanyId,
          permissions: response.permissions,
          loading: false,
          error: null,
        };
      });
    } catch (error) {
      setState((previous) => {
        if (generation !== requestGeneration.current || previous.companyId !== requestedCompanyId || previous.userId !== requestedUserId) {
          return previous;
        }

        return {
          userId: requestedUserId,
          companyId: requestedCompanyId,
          permissions: [],
          loading: false,
          error: "Unable to load company permissions.",
        };
      });

      throw error;
    }
  }, [isAuthenticated, activeCompanyId, activeUserId]);

  // The notification socket announces role changes; reload so menus and
  // routes match the new roles without signing out.
  useEffect(() => {
    const onChanged = () => {
      refreshPermissions().catch((error) => {
        console.error("Failed to refresh permissions:", error);
      });
    };
    window.addEventListener("pulse:permissions-changed", onChanged);
    return () => window.removeEventListener("pulse:permissions-changed", onChanged);
  }, [refreshPermissions]);

  // Automatically load permissions when the user or company changes.
  useEffect(() => {
    let cancelled = false;
    const generation = ++requestGeneration.current;

    if (!isAuthenticated || activeCompanyId === null) {
      setState(initialState);
      return;
    }

    setState({
      userId: activeUserId,
      companyId: activeCompanyId,
      permissions: [],
      loading: true,
      error: null,
    });

    const loadPermissions = async () => {
      try {
        const response = await getCompanyContext();

        if (cancelled || generation !== requestGeneration.current) return;

        if (response.company.id !== activeCompanyId) {
          throw new Error(
            "The returned company context does not match the active company.",
          );
        }

        setState({
          userId: activeUserId,
          companyId: activeCompanyId,
          permissions: response.permissions,
          loading: false,
          error: null,
        });
      } catch {
        if (cancelled || generation !== requestGeneration.current) return;

        setState({
          userId: activeUserId,
          companyId: activeCompanyId,
          permissions: [],
          loading: false,
          error: "Unable to load company permissions.",
        });
      }
    };

    void loadPermissions();

    return () => {
      cancelled = true;
      if (generation === requestGeneration.current) requestGeneration.current += 1;
    };
  }, [isAuthenticated, activeCompanyId, activeUserId]);

  // Never expose permissions belonging to a previous company.
  const permissions =
    state.companyId === activeCompanyId && state.userId === activeUserId && isAuthenticated && !state.loading && !state.error
      ? state.permissions
      : [];

  const permissionSet = useMemo(
    () => new Set(permissions),
    [permissions],
  );

  const hasPermission = useCallback(
    (permission: string) => permissionSet.has(permission),
    [permissionSet],
  );

  const hasAnyPermission = useCallback(
    (requiredPermissions: string[]) =>
      requiredPermissions.some((permission) =>
        permissionSet.has(permission),
      ),
    [permissionSet],
  );

  const hasAllPermissions = useCallback(
    (requiredPermissions: string[]) =>
      requiredPermissions.every((permission) =>
        permissionSet.has(permission),
      ),
    [permissionSet],
  );

  const loading =
    isAuthenticated &&
    activeCompanyId !== null &&
    (state.companyId !== activeCompanyId || state.userId !== activeUserId || state.loading);

  const error =
    state.companyId === activeCompanyId && state.userId === activeUserId
      ? state.error
      : null;

  const value = useMemo(
    () => ({
      permissions,
      loading,
      error,
      hasPermission,
      hasAnyPermission,
      hasAllPermissions,
      refreshPermissions,
    }),
    [
      permissions,
      loading,
      error,
      hasPermission,
      hasAnyPermission,
      hasAllPermissions,
      refreshPermissions,
    ],
  );

  return (
    <PermissionContext.Provider value={value}>
      {children}
    </PermissionContext.Provider>
  );
}

export function usePermissions() {
  const context = useContext(PermissionContext);

  if (!context) {
    throw new Error(
      "usePermissions must be used inside PermissionProvider",
    );
  }

  return context;
}
