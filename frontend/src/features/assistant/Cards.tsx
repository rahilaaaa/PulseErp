import { Link } from "react-router-dom";
import { usePermissions } from "../authorization/usePermissions";
import { useCatalog } from "../modules/useCatalog";
import { pageLink, targetPath } from "./targets";
import type { Card } from "./types";

export default function CardView({ card, onOpen }: { card: Card; onOpen: () => void }) {
  const { hasPermission } = usePermissions();
  const { modules } = useCatalog();
  if (card.kind === "notice") return <p className="assistant-notice" data-tone={card.tone}>{card.text}</p>;

  const page = pageLink(card.page || undefined, hasPermission, modules);
  const footer = page && <Link className="assistant-page" to={page.path} onClick={onOpen}>Open {page.label}</Link>;

  if (card.kind === "stats") return <div>
    <dl className="assistant-stats">{card.items.map((item) => <div key={item.label}><dt>{item.label}</dt><dd>{item.value}</dd></div>)}</dl>
    {footer}
  </div>;

  if (card.kind === "steps") return <div className="assistant-steps">
    {card.steps.length > 0 && <><h3>{card.title}</h3><ol>{card.steps.map((step) => <li key={step}>{step}</li>)}</ol></>}
    {footer || (card.steps.length === 0 && <p className="assistant-notice">{card.title} isn’t available with your current access.</p>)}
  </div>;

  if (card.rows.length === 0) return footer || null;
  return <div>
    <ol className="assistant-rows">{card.rows.map((row, index) => {
      const path = targetPath(row.target, hasPermission, modules);
      const content = <><span className="assistant-row-title">{row.title}</span>
        {row.badge && <span className="assistant-badge">{row.badge}</span>}<small>{row.detail}</small></>;
      return <li key={row.target?.id ?? index}>{path ? <Link to={path} onClick={onOpen}>{content}</Link> : <div>{content}</div>}</li>;
    })}</ol>
    {card.total > card.rows.length && <p className="assistant-more">Showing {card.rows.length} of {card.total}.</p>}
    {footer}
  </div>;
}
