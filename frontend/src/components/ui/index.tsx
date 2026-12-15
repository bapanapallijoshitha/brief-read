import React, { useEffect, useRef } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  CircleSlash,
  HelpCircle,
  History,
  Info,
  X,
} from "lucide-react";

export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: "primary" | "secondary" | "ghost" | "danger";
  size?: "sm" | "md";
  loading?: boolean;
}

export function Button({
  variant = "secondary",
  size = "md",
  loading = false,
  disabled,
  className = "",
  children,
  type = "button",
  ...rest
}: ButtonProps) {
  return (
    <button
      type={type}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      className={`ui-btn ui-btn-${variant} ui-btn-${size} ${className}`.trim()}
      {...rest}
    >
      {loading && <span className="ui-spinner" aria-hidden="true" />}
      {children}
    </button>
  );
}

export function Badge({
  tone = "neutral",
  className = "",
  children,
}: {
  tone?: "neutral" | "brand" | "changed" | "superseded";
  className?: string;
  children: React.ReactNode;
}) {
  return <span className={`ui-badge ui-badge-${tone} ${className}`.trim()}>{children}</span>;
}

export type SemanticStatus =
  | "confirmed"
  | "assumption"
  | "unclear"
  | "missing"
  | "needs_check"
  | "superseded"
  | "resolved_by_reply"
  | "red_flag"
  | "context";

const STATUS_LABEL_MAP: Record<SemanticStatus, string> = {
  confirmed: "Confirmed",
  assumption: "Assumption",
  unclear: "Unclear",
  missing: "Missing",
  needs_check: "Needs check",
  superseded: "Superseded",
  resolved_by_reply: "Resolved by reply",
  red_flag: "Red flag",
  context: "Client context",
};

export function StatusBadge({
  status,
  className = "",
}: {
  status: SemanticStatus;
  className?: string;
}) {
  const icon =
    status === "confirmed" ? (
      <CheckCircle2 size={13} aria-hidden="true" />
    ) : status === "needs_check" || status === "red_flag" || status === "assumption" ? (
      <AlertTriangle size={13} aria-hidden="true" />
    ) : status === "unclear" ? (
      <HelpCircle size={13} aria-hidden="true" />
    ) : status === "superseded" || status === "resolved_by_reply" ? (
      <History size={13} aria-hidden="true" />
    ) : status === "context" ? (
      <Info size={13} aria-hidden="true" />
    ) : (
      <CircleSlash size={13} aria-hidden="true" />
    );

  return (
    <span className={`ui-status ui-status-${status} ${className}`.trim()} aria-label={`Status: ${STATUS_LABEL_MAP[status]}`}>
      {icon}
      <span>{STATUS_LABEL_MAP[status]}</span>
    </span>
  );
}

export function Card({
  className = "",
  children,
  ...rest
}: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div className={`ui-card ${className}`.trim()} {...rest}>
      {children}
    </div>
  );
}

export interface TabOption {
  id: string;
  label: string;
  count?: number;
}

export function Tabs({
  tabs,
  activeId,
  onChange,
  ariaLabel,
  className = "",
}: {
  tabs: TabOption[];
  activeId: string;
  onChange: (id: string) => void;
  ariaLabel: string;
  className?: string;
}) {
  const btnRefs = useRef<Record<string, HTMLButtonElement | null>>({});

  function handleKeyDown(e: React.KeyboardEvent, idx: number) {
    let next = -1;
    if (e.key === "ArrowRight") next = (idx + 1) % tabs.length;
    else if (e.key === "ArrowLeft") next = (idx - 1 + tabs.length) % tabs.length;
    else if (e.key === "Home") next = 0;
    else if (e.key === "End") next = tabs.length - 1;
    if (next >= 0) {
      e.preventDefault();
      const target = tabs[next];
      onChange(target.id);
      btnRefs.current[target.id]?.focus();
    }
  }

  return (
    <div role="tablist" aria-label={ariaLabel} className={`ui-tablist ${className}`.trim()}>
      {tabs.map((tab, idx) => {
        const selected = tab.id === activeId;
        return (
          <button
            key={tab.id}
            ref={(el) => {
              btnRefs.current[tab.id] = el;
            }}
            type="button"
            role="tab"
            id={`tab-${tab.id}`}
            aria-selected={selected}
            tabIndex={selected ? 0 : -1}
            className="ui-tab"
            onClick={() => onChange(tab.id)}
            onKeyDown={(e) => handleKeyDown(e, idx)}
          >
            <span>{tab.label}</span>
            {typeof tab.count === "number" && (
              <span className="ui-tab-count">{tab.count}</span>
            )}
          </button>
        );
      })}
    </div>
  );
}

export function Chip({
  active = false,
  onClick,
  children,
}: {
  active?: boolean;
  onClick: () => void;
  children: React.ReactNode;
}) {
  return (
    <button
      type="button"
      className={`ui-chip ${active ? "is-active" : ""}`.trim()}
      aria-pressed={active}
      onClick={onClick}
    >
      {children}
    </button>
  );
}

export function Disclosure({
  summary,
  defaultOpen = false,
  className = "",
  children,
}: {
  summary: React.ReactNode;
  defaultOpen?: boolean;
  className?: string;
  children: React.ReactNode;
}) {
  return (
    <details className={`ui-disclosure ${className}`.trim()} open={defaultOpen}>
      <summary className="ui-disclosure-summary">{summary}</summary>
      <div className="ui-disclosure-body">{children}</div>
    </details>
  );
}

export function Popover({
  trigger,
  align = "right",
  className = "",
  children,
}: {
  trigger: React.ReactNode;
  align?: "left" | "right";
  className?: string;
  children: React.ReactNode;
}) {
  return (
    <details className={`ui-popover ui-popover-${align} ${className}`.trim()}>
      <summary className="ui-popover-trigger">{trigger}</summary>
      <div className="ui-popover-panel" role="region">
        {children}
      </div>
    </details>
  );
}

export function Dialog({
  open,
  title,
  onClose,
  children,
}: {
  open: boolean;
  title: string;
  onClose: () => void;
  children: React.ReactNode;
}) {
  const closeRef = useRef<HTMLButtonElement | null>(null);
  const previousFocusRef = useRef<HTMLElement | null>(null);

  useEffect(() => {
    if (!open) return;
    previousFocusRef.current = document.activeElement as HTMLElement | null;
    closeRef.current?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener("keydown", onKey);
      previousFocusRef.current?.focus({ preventScroll: true });
      previousFocusRef.current = null;
    };
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div
      className="ui-dialog-backdrop"
      role="dialog"
      aria-modal="true"
      aria-labelledby="ui-dialog-title"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div className="ui-dialog-panel">
        <div className="ui-dialog-header">
          <h2 id="ui-dialog-title" className="ui-dialog-title">
            {title}
          </h2>
          <button
            ref={closeRef}
            type="button"
            className="ui-btn ui-btn-ghost ui-btn-sm"
            aria-label="Close dialog"
            onClick={onClose}
          >
            <X size={16} aria-hidden="true" />
          </button>
        </div>
        <div className="ui-dialog-body">{children}</div>
      </div>
    </div>
  );
}

export function Toast({
  message,
  undoLabel,
  onUndo,
  onDismiss,
}: {
  message: string | null;
  undoLabel?: string;
  onUndo?: () => void;
  onDismiss: () => void;
}) {
  useEffect(() => {
    if (!message) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onDismiss();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [message, onDismiss]);

  if (!message) return null;
  return (
    <div className="ui-toast no-print" role="status" aria-live="polite">
      <span>{message}</span>
      <div className="ui-toast-actions">
        {onUndo && (
          <button type="button" className="ui-toast-undo" onClick={onUndo}>
            {undoLabel || "Undo"}
          </button>
        )}
        <button
          type="button"
          className="ui-btn ui-btn-ghost ui-btn-sm"
          aria-label="Dismiss notification"
          onClick={onDismiss}
        >
          <X size={14} aria-hidden="true" />
        </button>
      </div>
    </div>
  );
}

export function EmptyState({
  icon,
  heading,
  description,
  children,
}: {
  icon: React.ReactNode;
  heading: string;
  description: string;
  children?: React.ReactNode;
}) {
  return (
    <div className="ui-empty-state">
      <div className="ui-empty-icon" aria-hidden="true">
        {icon}
      </div>
      <h3>{heading}</h3>
      <p>{description}</p>
      {children}
    </div>
  );
}

export function Skeleton() {
  return (
    <div className="ui-skeleton-stack" aria-busy="true" aria-label="Analysing client message">
      <div className="ui-skeleton-progress" />
      <div className="ui-skeleton-bar" style={{ width: "52%" }} />
      <div className="ui-skeleton-card" />
      <div className="ui-skeleton-card" />
      <div className="ui-skeleton-card" />
    </div>
  );
}
