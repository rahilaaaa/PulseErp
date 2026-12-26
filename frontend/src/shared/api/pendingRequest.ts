/** Concurrent callers share a request. Settled results and failures are never retained. */
export function sharePending<T>(requests: Map<string, Promise<T>>, key: string, start: () => Promise<T>): Promise<T> {
  const existing = requests.get(key);
  if (existing) return existing;
  const request = start().finally(() => {
    if (requests.get(key) === request) requests.delete(key);
  });
  requests.set(key, request);
  return request;
}
