// Turns a DRF validation or error response into one readable line for HRMS forms.
export function messageFrom(caught: unknown, fallback: string) {
  const data = (caught as { response?: { data?: unknown } }).response?.data;
  if (!data || typeof data !== "object") return fallback;
  return Object.entries(data as Record<string, unknown>)
    .map(([field, value]) => `${field}: ${Array.isArray(value) ? value.join(", ") : String(value)}`)
    .join(" ") || fallback;
}
