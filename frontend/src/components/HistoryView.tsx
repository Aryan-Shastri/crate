import { Disc3, Trash2 } from "lucide-react";
import type { HistoryEntry } from "../types";
import { formatRelativeTime, sourceLabel } from "../lib/format";

interface HistoryViewProps {
  entries: HistoryEntry[];
  onClear: () => void;
}

export function HistoryView({ entries, onClear }: HistoryViewProps) {
  return (
    <section className="mx-auto max-w-[920px] pt-10 pb-24">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-[28px] font-medium tracking-[-0.02em] text-[#ededed]">
            Local history
          </h1>
          <p className="mt-1 text-[14px] text-[#a1a1a6]">
            Stored only in this browser. Nothing is logged or saved on the server.
          </p>
        </div>

        {entries.length > 0 && (
          <button
            type="button"
            onClick={onClear}
            className="inline-flex h-8 items-center gap-1.5 rounded-[8px] border border-[var(--border-hairline)] bg-[#19191b] px-3 text-[13px] text-[#a1a1a6] transition-colors duration-150 hover:bg-[#232325] hover:text-[#ededed] cursor-pointer"
          >
            <Trash2 className="h-3.5 w-3.5" strokeWidth={1.5} />
            <span>Clear history</span>
          </button>
        )}
      </div>

      {entries.length === 0 ? (
        <div className="mt-8 rounded-[16px] border border-[var(--border-hairline)] bg-[#19191b] px-6 py-16 text-center">
          <p className="text-[14px] text-[#a1a1a6]">No downloads recorded yet</p>
          <p className="mt-1 text-[13px] text-[#85858b]">
            Completed tracks and playlists appear here in your browser only.
          </p>
        </div>
      ) : (
        <ul className="mt-6 divide-y divide-[var(--border-hairline)] overflow-hidden rounded-[16px] border border-[var(--border-hairline)] bg-[#19191b]">
          {entries.map((entry) => (
            <li key={entry.id} className="flex items-center justify-between gap-4 px-4 py-3.5">
              <div className="flex min-w-0 items-center gap-3.5">
                <div className="h-10 w-10 shrink-0 overflow-hidden rounded-[6px] border border-[var(--border-hairline)] bg-[#232325]">
                  {entry.cover_url ? (
                    <img
                      src={entry.cover_url}
                      alt={entry.title}
                      className="h-full w-full object-cover"
                    />
                  ) : (
                    <div className="flex h-full w-full items-center justify-center text-[#85858b]">
                      <Disc3 className="h-4 w-4" strokeWidth={1.5} />
                    </div>
                  )}
                </div>
                <div className="min-w-0">
                  <p className="truncate text-[14px] font-medium text-[#ededed]">{entry.title}</p>
                  <p className="truncate font-mono-tabular text-[12px] text-[#a1a1a6]">
                    {sourceLabel(entry.source)} · {entry.track_count}{" "}
                    {entry.track_count === 1 ? "track" : "tracks"} · {entry.format.toUpperCase()}
                    {entry.format !== "flac" ? ` ${entry.bitrate}k` : ""}
                  </p>
                </div>
              </div>

              <span className="shrink-0 font-mono-tabular text-[12px] text-[#85858b]">
                {formatRelativeTime(entry.timestamp)}
              </span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
