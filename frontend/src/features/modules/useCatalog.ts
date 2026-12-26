import { createContext, useContext, useSyncExternalStore } from "react";
import type { createCatalogStore } from "./catalogStore";

export const CatalogContext = createContext<ReturnType<typeof createCatalogStore> | null>(null);

export function useCatalog() {
  const store = useContext(CatalogContext);
  if (!store) throw new Error("useCatalog requires a workspace catalog");
  const snapshot = useSyncExternalStore(store.subscribe, store.getSnapshot);
  return { ...snapshot, reload: () => store.load(true) };
}
