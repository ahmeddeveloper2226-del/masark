import type { ApiError, Status } from "./api";
import type { T } from "./i18n";

export const Loading = ({ t }: { t: T }) => <div className="loading" role="status"><span className="sr">{t("loading")}</span></div>;

export function ErrorBox({ t, error, retry }: { t: T; error: ApiError; retry: () => void }) {
  return (
    <div className="empty" role="alert">
      <p>{t(error.status === 0 ? "err_net" : "err_any")}</p>
      <button className="btn" onClick={retry}>{t("retry")}</button>
    </div>
  );
}

/** A quantity from 0 to 1. The number is always written next to it; the bar only helps comparing. */
export const Meter = ({ value, label }: { value: number; label: string }) => (
  <span className="meter" role="img" aria-label={`${label} ${Math.round(value * 100)}%`}>
    <i style={{ inlineSize: `${Math.max(0, Math.min(1, value)) * 100}%` }} />
  </span>
);

const MARK: Record<Status, string> = { recurring: "↻", weak: "↓", improving: "↑", ok: "•", resolved: "✓", strong: "★" };

/** Status = sign + word, never colour alone. */
export const StatusTag = ({ status, t }: { status: Status; t: T }) => (
  <span className={`tag st-${status}`}><span aria-hidden>{MARK[status]}</span> {t(`st_${status}`)}</span>
);
