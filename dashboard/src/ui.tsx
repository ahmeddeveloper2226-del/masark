import { useEffect, useRef } from "react";
import type { ApiError, Status } from "./api";
import type { T } from "./i18n";
import { Avatar, levelOf } from "./visual";

export const Loading = ({ t }: { t: T }) => <div className="loading" role="status"><span className="sr">{t("loading")}</span></div>;

export function ErrorBox({ t, error, retry }: { t: T; error: ApiError; retry: () => void }) {
  return (
    <div className="empty" role="alert">
      <p>{t(error.status === 0 ? "err_net" : "err_any")}</p>
      <button className="btn" onClick={retry}>{t("retry")}</button>
    </div>
  );
}

/** A quantity from 0 to 1. The number is always written next to it; the bar only helps comparing. `rate`: a result, so its colour says how good. */
export const Meter = ({ value, label, rate }: { value: number; label: string; rate?: boolean }) => (
  <span className="meter" data-level={rate ? levelOf(value) : undefined} role="img" aria-label={`${label} ${Math.round(value * 100)}%`}>
    <i style={{ inlineSize: `${Math.max(0, Math.min(1, value)) * 100}%` }} />
  </span>
);

const MARK: Record<Status, string> = { recurring: "↻", weak: "↓", improving: "↑", ok: "•", resolved: "✓", strong: "★" };

/** Status = sign + word, never colour alone. */
export const StatusTag = ({ status, t }: { status: Status; t: T }) => (
  <span className={`tag st-${status}`}><span aria-hidden>{MARK[status]}</span> {t(`st_${status}`)}</span>
);

// ---------------------------------------------------------------- the parts every page is made of
const PATHS = {
  overview: "M4 20V11M10 20V4M16 20v-6M21 20H3", students: "M9 11a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7ZM2.5 20c0-3.6 2.9-6 6.5-6s6.5 2.4 6.5 6M16 4.5a3.5 3.5 0 0 1 0 6.3M18 14.4c2.1.7 3.5 2.7 3.5 5.6",
  work: "M7 3h10a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2ZM9 8h6M9 12h6M9 16h3", exam: "M7 3h10a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2ZM8.5 12.5l2.5 2.5 4.5-5.5",
  sessions: "M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9ZM19 16v5M16.5 18.5h5", period: "M4 6h16v14H4zM4 10.5h16M8.5 3v4M15.5 3v4",
  community: "M4 5h11v8H9l-3 3v-3H4zM15 9h5v8h-2v3l-3-3h-4v-2", messages: "M3.5 6h17v12h-17zM4 6.5l8 6.5 8-6.5", settings: "M4 7h9M17 7h3M4 17h3M11 17h9M15 9.5a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5ZM9 19.5a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5Z",
  train: "M2.5 9 12 4.5 21.5 9 12 13.5ZM6.5 11v5c1.5 1.6 3.5 2.3 5.5 2.3s4-.7 5.5-2.3v-5M21.5 9v6", classes: "M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z", school: "M3 21h18M5 21V9l7-5 7 5v12M10 21v-5h4v5M9 11.5h.01M15 11.5h.01",
  plus: "M12 5v14M5 12h14", code: "M4 7V4h3M17 4h3v3M20 17v3h-3M7 20H4v-3M8 9v6M11 9v6M14 9v6M16.5 9v6", bell: "M6 17V11a6 6 0 0 1 12 0v6l1.5 2h-15ZM10 21h4", photo: "M4 7h4l1.5-2.5h5L16 7h4v12H4zM12 16a3.2 3.2 0 1 0 0-6.4 3.2 3.2 0 0 0 0 6.4Z",
  pen: "M4 20l1-4.5L16 4.5l3.5 3.5L8.5 19ZM14 6.5l3.5 3.5", key: "M8 16a4 4 0 1 0 0-8 4 4 0 0 0 0 8ZM12 12h9M18 12v3.5", file: "M6 3h8l4 4v14H6zM14 3v4h4", send: "M21 4 3 11l7 3 3 7ZM21 4 10 14", home: "M4 11l8-7 8 7v9h-5v-6H9v6H4z",
};
export type IconName = keyof typeof PATHS;
export const Icon = ({ name }: { name: IconName }) => <svg className="icon" viewBox="0 0 24 24" aria-hidden><path d={PATHS[name]} /></svg>;

type Fact = [label: string, value: React.ReactNode] | false | null | undefined | "" | 0;
/** Facts with their label above them, side by side: never one line of text to take apart. */
export const Facts = ({ items }: { items: Fact[] }) => (
  <span className="fx">{items.map((x) => x && <span key={x[0]}><small>{x[0]}</small><span>{x[1]}</span></span>)}</span>
);
/** A few short words about something, each standing by itself. */
export const Meta = ({ items, className = "" }: { items: React.ReactNode[]; className?: string }) => (
  <span className={`meta ${className}`}>{items.map((x, i) => (x || x === 0) && <span key={i}>{x}</span>)}</span>
);

/** The dark band on top of every page: where am I, and what belongs to the whole page. */
export function Band({ title, sub, back, mark, children }: { mark?: React.ReactNode; title: React.ReactNode; sub?: React.ReactNode; back?: { href?: string; onClick?: () => void; text: string }; children?: React.ReactNode }) {
  const label = back && <><span className="chev flip" aria-hidden />{back.text}</>;
  return (
    <header className="band">
      {back && (back.href ? <a className="band-back" href={back.href}>{label}</a> : <button type="button" className="band-back" onClick={back.onClick}>{label}</button>)}
      <div className="band-main">{mark}<div className="grow"><h1>{title}</h1>{sub}</div>{children}</div>
      <div id="band-slot" />
    </header>
  );
}

/** One subject, one box: its title and its buttons on top, a line, its content. `flush`: a list or a table that reaches the edges. */
export function Box({ title, note, actions, children, flush, icon, className = "" }: { title?: React.ReactNode; note?: React.ReactNode; actions?: React.ReactNode; children?: React.ReactNode; flush?: boolean; icon?: IconName; className?: string }) {
  return (
    <section className={`box ${className}`}>
      {title && <header className="box-head">{icon && <span className="head-icon"><Icon name={icon} /></span>}<div className="grow"><h2>{title}</h2>{note && <p>{note}</p>}</div>{actions && <div className="box-acts">{actions}</div>}</header>}
      {children && <div className={flush ? "box-body flush" : "box-body"}>{children}</div>}
    </section>
  );
}

/** A line of a list: what it is, its facts in columns that stay under each other, its state. */
export function Line({ href, icon, name, face, sub, facts, end }: { face?: string; href?: string; icon: IconName; name: React.ReactNode; sub?: React.ReactNode; facts: Fact[]; end?: React.ReactNode }) {
  const inside = <>{face ? <Avatar name={face} /> : <span className="line-icon"><Icon name={icon} /></span>}<span className="line-name"><b><bdi>{name}</bdi></b>{sub && <small>{sub}</small>}</span><Facts items={facts} /><span className="line-end">{end}{href && <span className="chev" aria-hidden />}</span></>;
  return <li>{href ? <a className="line-row" href={href}>{inside}</a> : <div className="line-row">{inside}</div>}</li>;
}

export interface NavItem { id: string; href: string; icon: IconName; text: string; count?: number }
/** The sections of a page: at its side on a computer, one row on a phone. */
export function WithNav({ items, on, label, children }: { items: NavItem[]; on: string; label: string; children: React.ReactNode }) {
  const row = useRef<HTMLElement>(null);
  useEffect(() => {
    const nav = row.current!, a = nav.querySelector<HTMLElement>("[aria-current]");
    if (a) nav.scrollLeft = a.offsetLeft - (nav.clientWidth - a.offsetWidth) / 2;
  }, [on]);
  return (
    <div className="with-nav">
      <nav ref={row} className="side-nav no-print" aria-label={label}>{items.map((x) => (
        <a key={x.id} href={x.href} aria-current={x.id === on ? "page" : undefined}><Icon name={x.icon} /><span>{x.text}</span>{!!x.count && <span className="dot">{x.count}</span>}</a>
      ))}</nav>
      <div className="content">{children}</div>
    </div>
  );
}
