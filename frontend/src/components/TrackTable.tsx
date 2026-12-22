import { useMemo, useState } from "react";
import { Check, Download, Search, X } from "lucide-react";
import type { QueueStatus, TrackMeta } from "../types";
import { formatDuration } from "../lib/format";

interface TrackTableProps {
  tracks: TrackMeta[];
  selectedIds: Set<string>;
  onToggleTrack: (id: string) => void;
  onToggleAll: () => void;
  onDownloadOne: (track: TrackMeta) => void;
  trackStatuses: Record<string, QueueStatus | undefined>;
}

export function TrackTable({
  tracks,
  selectedIds,
  onToggleTrack,
  onToggleAll,
  onDownloadOne,
  trackStatuses,
}: TrackTableProps) {
  const [filter, setFilter] = useState("");
  const allSelected = tracks.length > 0 && selectedIds.size === tracks.length;

  const visibleTracks = useMemo(() => {
    const q = filter.trim().toLowerCase();
    if (!q) return tracks;
    return tracks.filter(
      (t) => t.title.toLowerCase().includes(q) || t.artist.toLowerCase().includes(q)
    );
  }, [tracks, filter]);

  return (
    <div className="enter-deck delay-1 mt-4 overflow-hidden rounded-[16px] border border-[var(--border-hairline)] bg-[#19191b]">
      {/* Compact filter bar for larger playlists */}
      {tracks.length > 5 && (
        <div className="flex items-center gap-2 border-b border-[var(--border-hairline)] px-4 py-2.5">
          <Search className="h-3.5 w-3.5 shrink-0 text-[#85858b]" strokeWidth={1.5} />
          <input
            type="text"
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
            placeholder={`Filter ${tracks.length} tracks`}
            aria-label="Filter tracks"
            className="min-w-0 flex-1 bg-transparent text-[13px] text-[#ededed] placeholder:text-[#85858b] focus:outline-none focus-visible:outline-none"
          />
          {filter && (
            <button
              type="button"
              onClick={() => setFilter("")}
              aria-label="Clear filter"
              className="flex h-6 w-6 items-center justify-center rounded-[6px] text-[#85858b] hover:bg-[#232325] hover:text-[#ededed] cursor-pointer"
            >
              <X className="h-3.5 w-3.5" strokeWidth={1.5} />
            </button>
          )}
        </div>
      )}

      {/* Table header */}
      <div className="grid h-10 grid-cols-[40px_40px_1fr_72px_48px] items-center border-b border-[var(--border-hairline)] px-3 text-[12px] text-[#85858b]">
        <div className="flex justify-center">
          <button
            type="button"
            onClick={onToggleAll}
            role="checkbox"
            aria-checked={allSelected}
            aria-label={allSelected ? "Deselect all tracks" : "Select all tracks"}
            className={`flex h-4 w-4 items-center justify-center rounded-[4px] border transition-colors duration-150 cursor-pointer ${
              allSelected
                ? "border-[#4cc38a] bg-[#4cc38a] text-[#0f0f10]"
                : "border-[rgba(237,237,237,0.2)] bg-transparent hover:border-[rgba(237,237,237,0.4)]"
            }`}
          >
            {allSelected && <Check className="h-3 w-3" strokeWidth={2.5} />}
          </button>
        </div>
        <span className="pr-3 text-right font-mono-tabular">#</span>
        <span>Title</span>
        <span className="pr-2 text-right">Time</span>
        <span className="sr-only">Action</span>
      </div>

      {/* Rows */}
      <ul className="divide-y divide-[var(--border-hairline)]">
        {visibleTracks.length === 0 ? (
          <li className="px-4 py-8 text-center text-[13px] text-[#85858b]">
            No tracks match "{filter}"
          </li>
        ) : (
          visibleTracks.map((track) => {
          const checked = selectedIds.has(track.id);
          const status = trackStatuses[track.id];
          const isStreaming = status === "streaming";
          const isDone = status === "done";

          return (
            <li
              key={track.id}
              className={`group grid h-14 grid-cols-[40px_40px_1fr_72px_48px] items-center px-3 transition-colors duration-150 ${
                checked ? "bg-[#232325]/55" : "hover:bg-[#232325]/40"
              }`}
            >
              <div className="flex justify-center">
                <button
                  type="button"
                  onClick={() => onToggleTrack(track.id)}
                  role="checkbox"
                  aria-checked={checked}
                  aria-label={`Select ${track.title}`}
                  className={`flex h-4 w-4 items-center justify-center rounded-[4px] border transition-colors duration-150 cursor-pointer ${
                    checked
                      ? "border-[#4cc38a] bg-[#4cc38a] text-[#0f0f10]"
                      : "border-[rgba(237,237,237,0.2)] bg-transparent group-hover:border-[rgba(237,237,237,0.4)]"
                  }`}
                >
                  {checked && <Check className="h-3 w-3" strokeWidth={2.5} />}
                </button>
              </div>

              <div className="flex justify-end pr-3">
                {isStreaming ? (
                  <span className="flex items-end gap-[2px]" aria-label="Streaming">
                    <span className="eq-bar" />
                    <span className="eq-bar" />
                    <span className="eq-bar" />
                  </span>
                ) : (
                  <span className="font-mono-tabular text-[12px] text-[#85858b]">
                    {String(track.index).padStart(2, "0")}
                  </span>
                )}
              </div>

              <div className="flex min-w-0 items-center gap-3 pr-3">
                <div className="min-w-0">
                  <p className="truncate text-[14px] font-medium text-[#ededed]">
                    {track.title}
                  </p>
                  <p className="truncate text-[12px] text-[#a1a1a6]">{track.artist}</p>
                </div>
                {isDone && (
                  <span
                    className="h-1.5 w-1.5 shrink-0 rounded-full bg-[#4cc38a]"
                    title="Saved to device"
                  />
                )}
              </div>

              <span className="pr-2 text-right font-mono-tabular text-[12px] text-[#85858b]">
                {formatDuration(track.duration_ms)}
              </span>

              <div className="flex justify-center">
                <button
                  type="button"
                  onClick={() => onDownloadOne(track)}
                  disabled={isStreaming}
                  aria-label={`Download ${track.title}`}
                  className="flex h-8 w-8 items-center justify-center rounded-[8px] text-[#85858b] transition-colors duration-150 hover:bg-[#232325] hover:text-[#ededed] disabled:opacity-30 cursor-pointer"
                >
                  <Download className="h-4 w-4" strokeWidth={1.5} />
                </button>
              </div>
            </li>
          );
        })
        )}
      </ul>
    </div>
  );
}
