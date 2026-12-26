import { useEffect, useState, type ReactNode } from "react";
import { useAuth } from "../auth/useAuth";
import { usePermissions } from "../authorization/usePermissions";
import { getAvailableModules } from "./api";
import { createCatalogStore } from "./catalogStore";
import { CatalogContext } from "./useCatalog";

export function CatalogProvider({ children }: { children: ReactNode }) {
  const { user, activeCompany } = useAuth();
  const { loading, error, permissions } = usePermissions();
  const enabled = Boolean(user && activeCompany && !loading && !error);
  const scope = JSON.stringify([user?.id, activeCompany?.id, enabled, permissions]);
  const [catalog, setCatalog] = useState(() => ({ scope, store: createCatalogStore(getAvailableModules) }));
  if (catalog.scope !== scope) {
    setCatalog({ scope, store: createCatalogStore(getAvailableModules) });
  }
  useEffect(() => {
    if (enabled) void catalog.store.load().catch(() => {});
  }, [enabled, catalog]);
  useEffect(() => {
    const refresh = () => { if (enabled) void catalog.store.load(true).catch(() => {}); };
    window.addEventListener("company-modules-updated", refresh);
    return () => window.removeEventListener("company-modules-updated", refresh);
  }, [enabled, catalog]);
  return <CatalogContext.Provider value={catalog.store}>{children}</CatalogContext.Provider>;
}
