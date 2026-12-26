export interface PaginationProps {
  page: number;
  count: number;
  pageSize?: number;
  loading?: boolean;
  onChange: (page: number) => void;
  label?: string;
}

export default function Pagination({ page, count, pageSize = PAGINATION_PAGE_SIZE, loading = false, onChange, label = "Records" }: PaginationProps) {
  const pages = Math.max(1, Math.ceil(count / pageSize));
  if (pages === 1) return null;
  const numbers = Array.from({ length: pages }, (_, index) => index + 1).filter(value => value === 1 || value === pages || Math.abs(value - page) <= 1);
  return <nav className="pm-pagination" aria-label={`${label} pagination`}>
    <span aria-live="polite">Showing {(page - 1) * pageSize + 1}–{Math.min(page * pageSize, count)} of {count}</span>
    <div className="pm-pagination-pages">
      <button type="button" aria-label="Previous page" disabled={loading || page <= 1} onClick={() => onChange(page - 1)}>‹</button>
      {numbers.map((value, index) => <span key={value}>{index > 0 && value - numbers[index - 1] > 1 && <b>…</b>}<button type="button" aria-current={value === page ? "page" : undefined} className={value === page ? "is-current" : undefined} disabled={loading} onClick={() => onChange(value)}>{value}</button></span>)}
      <button type="button" aria-label="Next page" disabled={loading || page >= pages} onClick={() => onChange(page + 1)}>›</button>
    </div>
  </nav>;
}
import { PAGINATION_PAGE_SIZE } from "../config/pagination";

