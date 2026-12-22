import { Archive, Disc3, Download, FolderDown } from "lucide-react";
import type { BitrateOption, CollectionMeta, OutputFormat, SaveMode, VideoQuality } from "../types";
import { formatDuration, sourceLabel } from "../lib/format";
import { supportsDirectoryPicker } from "../lib/fs";

interface ReleasePreviewProps {
  collection: CollectionMeta;
  selectedCount: number;
  format: OutputFormat;
  bitrate: BitrateOption;
  videoQuality: VideoQuality;
  saveMode: SaveMode;
  onFormatChange: (f: OutputFormat) => void;
  onBitrateChange: (b: BitrateOption) => void;
  onVideoQualityChange: (q: VideoQuality) => void;
  onSaveModeChange: (m: SaveMode) => void;
  onDownloadSelected: () => void;
  busy: boolean;
}

const AUDIO_FORMATS: { id: OutputFormat; label: string }[] = [
  { id: "mp3", label: "MP3" },
  { id: "m4a", label: "M4A" },
  { id: "opus", label: "Opus" },
  { id: "flac", label: "FLAC" },
];

const BITRATES: BitrateOption[] = ["320", "192", "128"];
const VIDEO_QUALITIES: { id: VideoQuality; label: string }[] = [
  { id: "1080", label: "1080p" },
  { id: "720", label: "720p" },
  { id: "480", label: "480p" },
  { id: "360", label: "360p" },
];

export function ReleasePreview({
  collection,
  selectedCount,
  format,
  bitrate,
  videoQuality,
  saveMode,
  onFormatChange,
  onBitrateChange,
  onVideoQualityChange,
  onSaveModeChange,
  onDownloadSelected,
  busy,
}: ReleasePreviewProps) {
  const canFolder = supportsDirectoryPicker();
  const isPlaylist = collection.track_count > 1;
  const supportsVideo = collection.source === "youtube" || collection.source === "youtube_music";
  const formatOptions = supportsVideo
    ? [...AUDIO_FORMATS, { id: "mp4" as OutputFormat, label: "MP4" }]
    : AUDIO_FORMATS;
  const chipText =
    format === "mp4"
      ? `${selectedCount} · MP4 ${videoQuality}p`
      : format === "flac"
      ? `${selectedCount} · FLAC`
      : `${selectedCount} · ${format.toUpperCase()} ${bitrate}k`;

  return (
    <div className="enter-deck relative overflow-hidden rounded-[16px] border border-[var(--border-hairline)] bg-[#19191b] p-5 sm:p-6">
      {/* Subtle cover-matched ambient halo only inside preview (<= 8% visual weight) */}
      {collection.cover_url && (
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -left-16 -top-16 h-64 w-64 rounded-full opacity-[0.08] blur-[64px]"
          style={{
            backgroundImage: `url(${collection.cover_url})`,
            backgroundSize: "cover",
            backgroundPosition: "center",
          }}
        />
      )}

      <div className="relative flex flex-col gap-6 sm:flex-row sm:items-end sm:justify-between">
        {/* Left: BESSINSKI-inspired bold album sleeve framing */}
        <div className="flex flex-col gap-5 sm:flex-row sm:items-center">
          <div className="h-28 w-28 shrink-0 overflow-hidden rounded-[10px] border border-[var(--border-strong)] bg-[#232325] sm:h-32 sm:w-32">
            {collection.cover_url ? (
              <img
                src={collection.cover_url}
                alt={collection.title}
                className="h-full w-full object-cover"
              />
            ) : (
              <div className="flex h-full w-full items-center justify-center text-[#85858b]">
                <Disc3 className="h-8 w-8" strokeWidth={1.25} />
              </div>
            )}
          </div>

          <div className="min-w-0">
            <div className="flex items-center gap-2 font-mono-tabular text-[12px] text-[#a1a1a6]">
              <span>{sourceLabel(collection.source)}</span>
              <span aria-hidden="true" className="text-[rgba(237,237,237,0.2)]">·</span>
              <span className="capitalize">{collection.collection_type}</span>
              <span aria-hidden="true" className="text-[rgba(237,237,237,0.2)]">·</span>
              <span>
                {collection.track_count} {collection.track_count === 1 ? "track" : "tracks"}
              </span>
              {collection.total_duration_ms > 0 && (
                <>
                  <span aria-hidden="true" className="text-[rgba(237,237,237,0.2)]">·</span>
                  <span>{formatDuration(collection.total_duration_ms)}</span>
                </>
              )}
            </div>

            <h2 className="mt-2 max-w-[520px] text-[24px] font-medium leading-[1.2] tracking-[-0.02em] text-[#ededed] sm:text-[28px]">
              {collection.title}
            </h2>

            {collection.creator && (
              <p className="mt-1 text-[14px] text-[#a1a1a6]">{collection.creator}</p>
            )}

            {collection.truncated && (
              <p className="mt-2 text-[12px] text-[#85858b]">
                Showing first {collection.track_count} tracks (server cap).
              </p>
            )}
          </div>
        </div>

        {/* Right: Muto-inspired tactile nested-chip primary CTA */}
        <button
          type="button"
          disabled={selectedCount === 0 || busy}
          onClick={onDownloadSelected}
          className="surface-highlight inline-flex h-11 shrink-0 items-center justify-between gap-3 rounded-[10px] bg-[#ededed] pl-4 pr-1.5 text-[14px] font-medium text-[#141415] transition-[background-color,opacity,transform] duration-150 hover:bg-white active:scale-[0.98] disabled:opacity-40 cursor-pointer disabled:cursor-not-allowed"
        >
          <span className="inline-flex items-center gap-2">
            <Download className="h-4 w-4" strokeWidth={1.75} />
            <span>{isPlaylist && saveMode === "zip" ? "Download ZIP" : "Download selected"}</span>
          </span>
          <span className="rounded-[6px] bg-[#141415] px-2.5 py-1 font-mono-tabular text-[11px] font-medium text-[#ededed]">
            {chipText}
          </span>
        </button>
      </div>

      {/* Format, bitrate, and direct-to-device save mode bar */}
      <div className="relative mt-6 flex flex-wrap items-center justify-between gap-3 border-t border-[var(--border-hairline)] pt-4">
        <div className="flex flex-wrap items-center gap-2">
          <div className="flex rounded-[8px] border border-[var(--border-hairline)] bg-[#0f0f10] p-0.5">
            {formatOptions.map((item) => (
              <button
                key={item.id}
                type="button"
                onClick={() => onFormatChange(item.id)}
                className={`h-7 rounded-[6px] px-2.5 font-mono-tabular text-[12px] transition-colors duration-150 cursor-pointer ${
                  format === item.id
                    ? "bg-[#232325] text-[#ededed]"
                    : "text-[#85858b] hover:text-[#ededed]"
                }`}
              >
                {item.label}
              </button>
            ))}
          </div>

          {format === "mp4" ? (
            <div className="flex rounded-[8px] border border-[var(--border-hairline)] bg-[#0f0f10] p-0.5">
              {VIDEO_QUALITIES.map((q) => (
                <button
                  key={q.id}
                  type="button"
                  onClick={() => onVideoQualityChange(q.id)}
                  className={`h-7 rounded-[6px] px-2 font-mono-tabular text-[12px] transition-colors duration-150 cursor-pointer ${
                    videoQuality === q.id
                      ? "bg-[#232325] text-[#ededed]"
                      : "text-[#85858b] hover:text-[#ededed]"
                  }`}
                >
                  {q.label}
                </button>
              ))}
            </div>
          ) : (
            format !== "flac" && (
              <div className="flex rounded-[8px] border border-[var(--border-hairline)] bg-[#0f0f10] p-0.5">
                {BITRATES.map((rate) => (
                  <button
                    key={rate}
                    type="button"
                    onClick={() => onBitrateChange(rate)}
                    className={`h-7 rounded-[6px] px-2 font-mono-tabular text-[12px] transition-colors duration-150 cursor-pointer ${
                      bitrate === rate
                        ? "bg-[#232325] text-[#ededed]"
                        : "text-[#85858b] hover:text-[#ededed]"
                    }`}
                  >
                    {rate}k
                  </button>
                ))}
              </div>
            )
          )}

          {format === "flac" && (
            <span className="text-[12px] text-[#85858b]">
              Lossless container; source stream is lossy
            </span>
          )}
          {format === "mp4" && (
            <span className="text-[12px] text-[#85858b]">
              Up to {videoQuality}p MP4 (auto-muxed video + audio)
            </span>
          )}
        </div>

        {isPlaylist && format !== "mp4" && (
          <div className="flex rounded-[8px] border border-[var(--border-hairline)] bg-[#0f0f10] p-0.5">
            {canFolder && (
              <button
                type="button"
                onClick={() => onSaveModeChange("folder")}
                className={`inline-flex h-7 items-center gap-1.5 rounded-[6px] px-2.5 text-[12px] transition-colors duration-150 cursor-pointer ${
                  saveMode === "folder"
                    ? "bg-[#232325] text-[#ededed]"
                    : "text-[#85858b] hover:text-[#ededed]"
                }`}
              >
                <FolderDown className="h-3.5 w-3.5" strokeWidth={1.5} />
                <span>Direct to folder</span>
              </button>
            )}
            <button
              type="button"
              onClick={() => onSaveModeChange("zip")}
              className={`inline-flex h-7 items-center gap-1.5 rounded-[6px] px-2.5 text-[12px] transition-colors duration-150 cursor-pointer ${
                saveMode === "zip"
                  ? "bg-[#232325] text-[#ededed]"
                  : "text-[#85858b] hover:text-[#ededed]"
              }`}
            >
              <Archive className="h-3.5 w-3.5" strokeWidth={1.5} />
              <span>Stream ZIP</span>
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
