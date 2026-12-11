import type { ReactNode } from "react";
import type { QuoteSource, RedFlag, ReviewItem, SpamSignal } from "../types";

interface HighlightedTextProps {
  text: string;
  source: QuoteSource;
  items: ReviewItem[];
  redFlags?: RedFlag[];
  spamSignals?: SpamSignal[];
  activeItemId: string | null;
  hoveredItemId?: string | null;
  flashedItemId?: string | null;
  onSelectItem: (itemId: string) => void;
  onHoverItem?: (itemId: string | null) => void;
}

interface Segment {
  start: number;
  end: number;
  item?: ReviewItem;
  redFlag?: RedFlag;
  spamSignal?: SpamSignal;
  overlapsRedFlag?: boolean;
}

export function HighlightedText({
  text,
  source,
  items,
  redFlags = [],
  spamSignals = [],
  activeItemId,
  hoveredItemId,
  flashedItemId,
  onSelectItem,
  onHoverItem,
}: HighlightedTextProps) {
  const srcFlags = redFlags.filter(
    (rf) =>
      rf.quote_span.source === source &&
      rf.quote_span.start >= 0 &&
      rf.quote_span.end <= text.length &&
      rf.quote_span.start < rf.quote_span.end
  );
  const srcSpam = spamSignals.filter(
    (sp) =>
      sp.quote_span.source === source &&
      sp.quote_span.start >= 0 &&
      sp.quote_span.end <= text.length &&
      sp.quote_span.start < sp.quote_span.end
  );

  const spans: Segment[] = [];

  for (const item of items) {
    if (
      item.status !== "missing" &&
      item.status !== "assumption" &&
      item.quote_verified !== false &&
      item.quote_span &&
      item.quote_span.source === source &&
      item.quote_span.start >= 0 &&
      item.quote_span.end <= text.length &&
      item.quote_span.start < item.quote_span.end
    ) {
      const overlapsRf = srcFlags.some(
        (rf) => !(rf.quote_span.end <= item.quote_span!.start || item.quote_span!.end <= rf.quote_span.start)
      );
      spans.push({
        start: item.quote_span.start,
        end: item.quote_span.end,
        item,
        overlapsRedFlag: overlapsRf,
      });
    }
  }

  for (const rf of srcFlags) {
    const alreadyCovered = spans.some(
      (seg) => !(rf.quote_span.end <= seg.start || seg.end <= rf.quote_span.start)
    );
    if (!alreadyCovered) {
      spans.push({
        start: rf.quote_span.start,
        end: rf.quote_span.end,
        redFlag: rf,
      });
    }
  }

  for (const sp of srcSpam) {
    const alreadyCovered = spans.some(
      (seg) => !(sp.quote_span.end <= seg.start || seg.end <= sp.quote_span.start)
    );
    if (!alreadyCovered) {
      spans.push({
        start: sp.quote_span.start,
        end: sp.quote_span.end,
        spamSignal: sp,
      });
    }
  }

  spans.sort((a, b) => a.start - b.start || b.end - a.end);

  const nonOverlapping: Segment[] = [];
  let cursor = 0;
  for (const seg of spans) {
    if (seg.start >= cursor) {
      nonOverlapping.push(seg);
      cursor = seg.end;
    }
  }

  const nodes: ReactNode[] = [];
  let pos = 0;

  nonOverlapping.forEach((seg, idx) => {
    if (seg.start > pos) {
      nodes.push(<span key={`plain-${idx}-${pos}`}>{text.slice(pos, seg.start)}</span>);
    }

    if (seg.spamSignal && !seg.item && !seg.redFlag) {
      nodes.push(
        <button
          key={`hl-sp-${seg.start}-${idx}`}
          type="button"
          className="quote-hl hl-red_flag"
          title={`Spam / scam risk (${seg.spamSignal.severity}): ${seg.spamSignal.reason}`}
          onClick={() => onSelectItem(`sp-${seg.start}`)}
          aria-label={`Spam or scam indicator (${seg.spamSignal.severity}): ${text.slice(seg.start, seg.end)}`}
        >
          <mark>{text.slice(seg.start, seg.end)}</mark>
        </button>
      );
      pos = seg.end;
      return;
    }

    if (seg.redFlag && !seg.item) {
      const targetId = seg.redFlag.related_question_id || `rf-${seg.start}`;
      nodes.push(
        <button
          key={`hl-rf-${seg.start}-${idx}`}
          type="button"
          className="quote-hl hl-red_flag"
          title={`Red flag (${seg.redFlag.severity || "warning"}): ${seg.redFlag.reason}`}
          onClick={() => onSelectItem(`rf-${seg.start}`)}
          aria-label={`Red flag (${seg.redFlag.severity || "warning"}): ${text.slice(seg.start, seg.end)}`}
          data-rf-question={targetId}
        >
          <mark>{text.slice(seg.start, seg.end)}</mark>
        </button>
      );
      pos = seg.end;
      return;
    }

    const item = seg.item!;
    const isActive = activeItemId === item.id;
    const isHovered = hoveredItemId === item.id;
    const isFlashed = flashedItemId === item.id;

    let statusClass = "hl-unclear";
    let statusLabel: string = item.status;
    if (item.resolved_by_reply || item.display_status === "resolved_by_reply") {
      statusClass = "hl-resolved_by_reply";
      statusLabel = "resolved by reply";
    } else if (item.superseded_by || item.display_status === "superseded") {
      statusClass = "hl-superseded";
      statusLabel = "superseded";
    } else if (item.is_context || item.category === "context") {
      statusClass = "hl-context";
      statusLabel = "context";
    } else if (item.display_status === "needs_check") {
      statusClass = "hl-needs_check";
      statusLabel = "needs check";
    } else if (item.status === "confirmed") {
      statusClass = "hl-confirmed";
      statusLabel = "confirmed";
    }

    const changedClass =
      item.change_type && item.change_type !== "unchanged" ? "hl-changed" : "";
    const rfOverlayClass = seg.overlapsRedFlag ? "hl-has-red-flag" : "";

    nodes.push(
      <button
        key={`hl-${item.id}-${seg.start}`}
        id={`hl-quote-${item.id}`}
        type="button"
        className={`quote-hl ${statusClass} ${changedClass} ${rfOverlayClass} ${isActive ? "is-active" : ""} ${isHovered ? "is-hovered" : ""} ${isFlashed ? "is-flashed" : ""}`.trim()}
        onClick={() => onSelectItem(item.id)}
        onMouseEnter={() => onHoverItem?.(item.id)}
        onMouseLeave={() => onHoverItem?.(null)}
        onFocus={() => onHoverItem?.(item.id)}
        onBlur={() => onHoverItem?.(null)}
        aria-label={`${item.field_label} (${statusLabel}): ${text.slice(seg.start, seg.end)}`}
      >
        <mark>{text.slice(seg.start, seg.end)}</mark>
      </button>
    );
    pos = seg.end;
  });

  if (pos < text.length) {
    nodes.push(<span key={`tail-${pos}`}>{text.slice(pos)}</span>);
  }

  return (
    <div className="highlighted-prose" aria-label={`Highlighted ${source} text`}>
      {nodes}
    </div>
  );
}
