import { useEffect } from "react";
import { useSearchParams } from "react-router-dom";

/**
 * The record a notification link points at, e.g. /hrms/leave?request=12.
 * Once `ready`, the row rendered with id="linked-<id>" is scrolled into view.
 */
export function useLinkedRecord(
  param: "request" | "record",
  ready: boolean,
): number | null {
  const [params] = useSearchParams();
  const raw = params.get(param);
  const id = raw && /^\d+$/.test(raw) ? Number(raw) : null;

  useEffect(() => {
    if (id === null || !ready) return;
    document
      .getElementById(`linked-${id}`)
      ?.scrollIntoView({ behavior: "smooth", block: "center" });
  }, [id, ready]);

  return id;
}

export function linkedRowProps(id: number, linkedId: number | null) {
  return {
    id: `linked-${id}`,
    className: id === linkedId ? "linked-row" : undefined,
  };
}
