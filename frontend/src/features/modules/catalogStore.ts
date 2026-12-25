import type { AvailableModule } from "./types";

export function createCatalogStore(fetchModules: () => Promise<AvailableModule[]>) {
  type Snapshot = { modules: AvailableModule[]; loading: boolean; error: boolean };
  let snapshot: Snapshot = { modules: [], loading: true, error: false };
  let pending: Promise<void> | undefined;
  const listeners = new Set<() => void>();
  function publish(next: Snapshot) {
    snapshot = next;
    for (const listen of listeners) listen();
  }
  function load(force = false): Promise<void> {
    if (pending && (!force || snapshot.loading)) return pending;
    if (!force && !snapshot.loading && !snapshot.error) return Promise.resolve();
    const request = fetchModules().then((modules) => {
      if (pending === request) publish({ modules, loading: false, error: false });
    }).catch((error: unknown) => {
      if (pending === request) publish({ modules: [], loading: false, error: true });
      throw error;
    }).finally(() => {
      if (pending === request) pending = undefined;
    });
    pending = request;
    if (!snapshot.loading) publish({ modules: [], loading: true, error: false });
    return request;
  }
  return {
    load,
    getSnapshot: () => snapshot,
    subscribe(listener: () => void) {
      listeners.add(listener);
      return () => { listeners.delete(listener); };
    },
  };
}
