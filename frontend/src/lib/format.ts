export function formatDuration(ms?: number | null): string {
  if (!ms || ms <= 0) return "--:--";
  const totalSec = Math.floor(ms / 1000);
  const hours = Math.floor(totalSec / 3600);
  const minutes = Math.floor((totalSec % 3600) / 60);
  const seconds = totalSec % 60;
  if (hours > 0) {
    return `${hours}:${String(minutes).padStart(2, "0")}:${String(seconds).padStart(2, "0")}`;
  }
  return `${minutes}:${String(seconds).padStart(2, "0")}`;
}

export function formatBytes(bytes: number): string {
  if (bytes <= 0) return "0 B";
  const units = ["B", "KB", "MB", "GB"];
  const idx = Math.min(Math.floor(Math.log(bytes) / Math.log(1024)), units.length - 1);
  const val = bytes / Math.pow(1024, idx);
  return `${val >= 10 || idx === 0 ? val.toFixed(0) : val.toFixed(1)} ${units[idx]}`;
}

export function formatRelativeTime(timestamp: number): string {
  const diffSec = Math.max(0, Math.floor((Date.now() - timestamp) / 1000));
  if (diffSec < 60) return "Just now";
  const mins = Math.floor(diffSec / 60);
  if (mins < 60) return `${mins}m ago`;
  const hours = Math.floor(mins / 60);
  if (hours < 24) return `${hours}h ago`;
  const days = Math.floor(hours / 24);
  return `${days}d ago`;
}

export function detectSourceFromUrl(input: string): "spotify" | "youtube_music" | "youtube" | null {
  const trimmed = input.trim();
  if (!trimmed) return null;
  try {
    const parsed = new URL(trimmed.startsWith("http") ? trimmed : `https://${trimmed}`);
    const host = parsed.hostname.toLowerCase();
    if (host === "open.spotify.com" || host === "spotify.link") return "spotify";
    if (host === "music.youtube.com") return "youtube_music";
    if (host === "youtube.com" || host === "www.youtube.com" || host === "m.youtube.com" || host === "youtu.be") {
      return "youtube";
    }
    return null;
  } catch {
    return null;
  }
}

export function sourceLabel(source: "spotify" | "youtube_music" | "youtube"): string {
  if (source === "spotify") return "Spotify";
  if (source === "youtube_music") return "YouTube Music";
  return "YouTube";
}

export function sanitizeClientFilename(name: string, fallback = "track"): string {
  const cleaned = name
    .replace(/[<>:"/\\|?*\x00-\x1f]/g, " ")
    .replace(/\s+/g, " ")
    .trim()
    .replace(/^[. ]+|[. ]+$/g, "");
  return (cleaned || fallback).slice(0, 140);
}

export function estimateAudioBytes(
  durationMs: number | null | undefined,
  format: "mp3" | "m4a" | "opus" | "flac",
  bitrate: "320" | "192" | "128"
): number {
  if (!durationMs || durationMs <= 0) return 0;
  const seconds = durationMs / 1000;
  const kbps =
    format === "flac"
      ? 650
      : format === "opus"
      ? Math.min(Number(bitrate), 192)
      : Number(bitrate);
  return Math.round(seconds * ((kbps * 1000) / 8));
}
