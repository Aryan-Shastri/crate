import { RotateCcw, Trash2, X } from "lucide-react";
import type { QueueItem } from "../types";
import { estimateAudioBytes, formatBytes } from "../lib/format";

export interface ZipProgressState {
  title: string;
  trackCount: number;
  bytesLoaded: number;
  estimatedBytes: number;
}

interface QueueViewProps {
  items: QueueItem[];
  zipActive: ZipProgressState | null;
  zipError: string | null;
  onCancelAll: () => void;
  onRetryItem: (item: QueueItem) => void;
  onClearFinished: () => void;
}

const STATUS_DOT: Record<QueueItem["status"], string> = {
  queued: "bg-[#85858b]",
  streaming: "bg-[#4cc38a]",
  done: "bg-[#4cc38a]",
  failed: "bg-[#e5484d]",
  cancelled: "bg-[#85858b]",
};

const STATUS_LABEL: Record<QueueItem["status"], string> = {
  queued: "Queued",
  streaming: "Streaming",
  done: "Saved",
  failed: "Failed",
  cancelled: "Cancelled",
};

export function QueueView({
  items,
  zipActive,
  zipError,
  onCancelAll,
  onRetryItem,
  onClearFinished,
}: QueueViewProps) {
  const hasActive = items.some((i) => i.status === "streaming" || i.status === "queued") || Boolean(zipActive);
  const hasFinished = items.some((i) => i.status === "done" || i.status === "failed" || i.status === "cancelled");

  return (
    <section className="mx-auto max-w-[920px] pt-10 pb-24">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-[28px] font-medium tracking-[-0.02em] text-[#ededed]">
            Transfer queue
          </h1>
          <p className="mt-1 text-[14px] text-[#a1a1a6]">
            Streams run directly from source to your device without saving files on the server.
          </p>
        </div>

        <div className="flex items-center gap-2">
          {hasActive && (
            <button
              type="button"
              onClick={onCancelAll}
              className="inline-flex h-8 items-center gap-1.5 rounded-[8px] border border-[var(--border-hairline)] bg-[#19191b] px-3 text-[13px] text-[#e5484d] transition-colors duration-150 hover:bg-[#232325] cursor-pointer"
            >
              <X className="h-3.5 w-3.5" strokeWidth={1.75} />
              <span>Cancel</span>
            </button>
          )}
          {hasFinished && (
            <button
              type="button"
              onClick={onClearFinished}
              className="inline-flex h-8 items-center gap-1.5 rounded-[8px] border border-[var(--border-hairline)] bg-[#19191b] px-3 text-[13px] text-[#a1a1a6] transition-colors duration-150 hover:bg-[#232325] hover:text-[#ededed] cursor-pointer"
            >
              <Trash2 className="h-3.5 w-3.5" strokeWidth={1.5} />
              <span>Clear finished</span>
            </button>
          )}
        </div>
      </div>

      {zipError && !zipActive && (
        <div
          role="alert"
          className="mt-6 rounded-[12px] border border-[rgba(229,72,77,0.3)] bg-[#19191b] px-4 py-3 text-[13px] text-[#e5484d]"
        >
          {zipError}
        </div>
      )}

      {zipActive && (() => {
        const hasEstimate = zipActive.estimatedBytes > 0;
        const pct = hasEstimate
          ? Math.min(99, Math.max(0, (zipActive.bytesLoaded / zipActive.estimatedBytes) * 100))
          : 0;
        const isWaiting = zipActive.bytesLoaded === 0;
        return (
          <div className="mt-6 rounded-[14px] border border-[var(--border-strong)] bg-[#19191b] p-4">
            <div className="flex items-center justify-between gap-3">
              <div className="flex items-center gap-3 min-w-0">
                <span className="flex items-end gap-[2px]" aria-hidden="true">
                  <span className="eq-bar" />
                  <span className="eq-bar" />
                  <span className="eq-bar" />
                </span>
                <div className="min-w-0">
                  <p className="truncate text-[14px] font-medium text-[#ededed]">
                    {zipActive.title}.zip
                  </p>
                  <p className="text-[12px] text-[#a1a1a6]">
                    {isWaiting
                      ? `Matching first track (${zipActive.trackCount} selected)`
                      : `Streaming ${zipActive.trackCount} tracks`}
                  </p>
                </div>
              </div>
              <span className="shrink-0 font-mono-tabular text-[12px] text-[#4cc38a]">
                {isWaiting
                  ? "0 B"
                  : hasEstimate
                  ? `${formatBytes(zipActive.bytesLoaded)} / ~${formatBytes(zipActive.estimatedBytes)}`
                  : formatBytes(zipActive.bytesLoaded)}
              </span>
            </div>
            <div className="mt-3 h-[2px] w-full overflow-hidden rounded-full bg-[#232325]">
              <div
                className="h-full w-full rounded-full bg-[#4cc38a] transition-[transform] duration-200"
                style={{
                  transform: `scaleX(${pct / 100})`,
                  transformOrigin: "left",
                }}
              />
            </div>
          </div>
        );
      })()}

      {items.length === 0 && !zipActive ? (
        <div className="mt-8 rounded-[16px] border border-[var(--border-hairline)] bg-[#19191b] px-6 py-16 text-center">
          <p className="text-[14px] text-[#a1a1a6]">No active transfers</p>
          <p className="mt-1 text-[13px] text-[#85858b]">
            Inspect a Spotify or YouTube Music link and select tracks to start streaming.
          </p>
        </div>
      ) : (
        items.length > 0 && (
          <ul className="mt-6 divide-y divide-[var(--border-hairline)] overflow-hidden rounded-[16px] border border-[var(--border-hairline)] bg-[#19191b]">
            {items.map((item) => (
              <li key={item.id} className="px-4 py-3.5">
                <div className="flex items-center justify-between gap-4">
                  <div className="flex min-w-0 items-center gap-3">
                    <span
                      className={`h-1.5 w-1.5 shrink-0 rounded-full ${STATUS_DOT[item.status]}`}
                    />
                    <div className="min-w-0">
                      <p className="truncate text-[14px] font-medium text-[#ededed]">
                        {item.track.title}
                      </p>
                      <p className="truncate text-[12px] text-[#a1a1a6]">
                        {item.track.artist}
                        <span className="mx-1.5 text-[rgba(237,237,237,0.2)]">·</span>
                        <span className="font-mono-tabular uppercase">
                          {item.format}
                          {item.format === "mp4"
                            ? ` ${item.videoQuality || "1080"}p`
                            : item.format !== "flac"
                            ? ` ${item.bitrate}k`
                            : ""}
                        </span>
                      </p>
                    </div>
                  </div>

                  <div className="flex shrink-0 items-center gap-3">
                    <span
                      className={`font-mono-tabular text-[12px] ${
                        item.status === "failed"
                          ? "text-[#e5484d]"
                          : item.status === "streaming" || item.status === "done"
                          ? "text-[#4cc38a]"
                          : "text-[#85858b]"
                      }`}
                    >
                      {item.status === "streaming"
                        ? formatBytes(item.bytesLoaded)
                        : item.status === "done"
                        ? `${STATUS_LABEL.done} · ${formatBytes(item.bytesLoaded)}`
                        : STATUS_LABEL[item.status]}
                    </span>

                    {(item.status === "failed" || item.status === "cancelled") && (
                      <button
                        type="button"
                        onClick={() => onRetryItem(item)}
                        aria-label={`Retry ${item.track.title}`}
                        className="flex h-7 w-7 items-center justify-center rounded-[6px] border border-[var(--border-hairline)] bg-[#232325] text-[#a1a1a6] transition-colors duration-150 hover:text-[#ededed] cursor-pointer"
                      >
                        <RotateCcw className="h-3.5 w-3.5" strokeWidth={1.5} />
                      </button>
                    )}
                  </div>
                </div>

                {item.error && (
                  <p className="mt-1.5 pl-[18px] text-[12px] text-[#e5484d]">{item.error}</p>
                )}

                {item.status === "streaming" && (() => {
                  const est =
                    item.format === "mp4"
                      ? 0
                      : estimateAudioBytes(item.track.duration_ms, item.format, item.bitrate);
                  const ratio = est > 0 ? Math.min(0.99, item.bytesLoaded / est) : 0;
                  return (
                    <div className="mt-2.5 ml-[18px] h-[2px] overflow-hidden rounded-full bg-[#232325]">
                      <div
                        className="h-full w-full rounded-full bg-[#4cc38a] transition-[transform] duration-200"
                        style={{
                          transform: `scaleX(${ratio})`,
                          transformOrigin: "left",
                        }}
                      />
                    </div>
                  );
                })()}
              </li>
            ))}
          </ul>
        )
      )}
    </section>
  );
}
