import { Children, isValidElement, useState, type ReactElement, type ReactNode } from "react";
import Pagination from "./Pagination";
import { PAGINATION_PAGE_SIZE } from "../config/pagination";

export default function PaginatedRows({ children }: { children: ReactElement<{ children?: ReactNode }> }) {
  const rows = Children.toArray(children.props.children);
  const signature = rows.filter(isValidElement).map(row => row.key).join("|");
  const [state, setState] = useState({ signature, page: 1 });
  const page = state.signature === signature ? state.page : 1;
  const linked = rows.findIndex(row => isValidElement<{ className?: string }>(row) && row.props.className === "linked-row");
  const initialPage = linked >= 0 ? Math.floor(linked / PAGINATION_PAGE_SIZE) + 1 : 1;
  const current = state.signature === signature ? page : initialPage;
  const visible = rows.slice((current - 1) * PAGINATION_PAGE_SIZE, current * PAGINATION_PAGE_SIZE);
  return <><tbody>{visible}</tbody>{rows.length > PAGINATION_PAGE_SIZE && <tfoot><tr><td colSpan={100}>
    <Pagination page={current} count={rows.length} onChange={next => setState({ signature, page: next })} />
  </td></tr></tfoot>}</>;
}
