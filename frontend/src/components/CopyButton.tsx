import { useEffect, useRef, useState } from "react";
import { AlertCircle, Check, Copy } from "lucide-react";

interface CopyButtonProps {
  getText: () => string;
  label: string;
  ariaLabel?: string;
  variant?: "primary" | "secondary" | "ghost";
  size?: "sm" | "md";
  onCopied?: () => void;
  className?: string;
}

function selectFallbackText(text: string): boolean {
  const previousFocus = document.activeElement as HTMLElement | null;
  const field = document.createElement("textarea");
  field.value = text;
  field.setAttribute("readonly", "");
  field.style.cssText = "position:fixed;inset-block-start:0;opacity:0";
  document.body.append(field);
  field.select();
  try {
    return document.execCommand("copy");
  } catch {
    return false;
  } finally {
    field.remove();
    previousFocus?.focus({ preventScroll: true });
  }
}

export function CopyButton({
  getText,
  label,
  ariaLabel,
  variant = "secondary",
  size = "md",
  onCopied,
  className = "",
}: CopyButtonProps) {
  const [status, setStatus] = useState<"idle" | "copied" | "failed">("idle");
  const [announcement, setAnnouncement] = useState("");
  const [manualCopyText, setManualCopyText] = useState<string | null>(null);
  const timerRef = useRef<number | null>(null);
  const manualAreaRef = useRef<HTMLTextAreaElement | null>(null);
  const lastMsgRef = useRef("");

  useEffect(() => {
    return () => {
      if (timerRef.current !== null) window.clearTimeout(timerRef.current);
    };
  }, []);

  useEffect(() => {
    if (manualCopyText && manualAreaRef.current) {
      manualAreaRef.current.focus();
      manualAreaRef.current.select();
    }
  }, [manualCopyText]);

  async function handleCopy() {
    const text = getText().trim();
    if (!text) return;

    if (timerRef.current !== null) {
      window.clearTimeout(timerRef.current);
    }

    let ok = false;
    try {
      await navigator.clipboard.writeText(text);
      ok = true;
    } catch {
      ok = selectFallbackText(text);
    }

    if (!ok) {
      setManualCopyText(text);
    } else {
      setManualCopyText(null);
      onCopied?.();
    }

    const baseMsg = ok
      ? "Copied to clipboard"
      : "Clipboard blocked — text selected below, press Ctrl+C";
    const msg = lastMsgRef.current === baseMsg ? `${baseMsg}\u00A0` : baseMsg;
    lastMsgRef.current = msg;

    setStatus(ok ? "copied" : "failed");
    setAnnouncement("");
    requestAnimationFrame(() => setAnnouncement(msg));

    timerRef.current = window.setTimeout(() => {
      setStatus("idle");
      setAnnouncement("");
    }, 2400);
  }

  return (
    <span className="copy-wrap">
      <button
        type="button"
        className={`ui-btn ui-btn-${variant} ui-btn-${size} copy-btn ${className}`.trim()}
        aria-label={ariaLabel || (status === "copied" ? `${label} — Copied` : label)}
        data-copied={status === "copied" ? "" : undefined}
        data-failed={status === "failed" ? "" : undefined}
        onClick={handleCopy}
      >
        {status === "copied" ? (
          <Check size={15} aria-hidden="true" />
        ) : status === "failed" ? (
          <AlertCircle size={15} aria-hidden="true" />
        ) : (
          <Copy size={15} aria-hidden="true" />
        )}
        <span>
          {status === "copied"
            ? "Copied"
            : status === "failed"
              ? "Select and copy"
              : label}
        </span>
      </button>
      <span className="visually-hidden" role="status" aria-live="polite">
        {announcement}
      </span>
      {manualCopyText !== null && (
        <span className="manual-copy-popover">
          <textarea
            ref={manualAreaRef}
            readOnly
            rows={3}
            className="ui-textarea"
            aria-label="Press Ctrl+C or Cmd+C to copy"
            value={manualCopyText}
          />
          <button
            type="button"
            className="ui-btn ui-btn-ghost ui-btn-sm"
            onClick={() => setManualCopyText(null)}
          >
            Close
          </button>
        </span>
      )}
    </span>
  );
}
