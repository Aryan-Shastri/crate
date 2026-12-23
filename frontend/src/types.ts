export type SourceType = "spotify" | "youtube_music" | "youtube";
export type CollectionType = "track" | "album" | "playlist";
export type AudioFormat = "mp3" | "m4a" | "opus" | "flac";
export type OutputFormat = AudioFormat | "mp4";
export type BitrateOption = "320" | "192" | "128";
export type VideoQuality = "1080" | "720" | "480" | "360";
export type SaveMode = "folder" | "zip" | "browser";

export interface TrackMeta {
  id: string;
  index: number;
  title: string;
  artist: string;
  album?: string | null;
  duration_ms?: number | null;
  cover_url?: string | null;
  source: SourceType;
  source_url?: string | null;
  search_query?: string | null;
  needs_search_match: boolean;
  year?: string | null;
}

export interface CollectionMeta {
  id: string;
  source: SourceType;
  collection_type: CollectionType;
  title: string;
  creator?: string | null;
  cover_url?: string | null;
  source_url: string;
  track_count: number;
  total_duration_ms: number;
  truncated: boolean;
  tracks: TrackMeta[];
}

export interface HealthResponse {
  status: string;
  app: string;
  zero_storage: boolean;
  ffmpeg: boolean;
  ytdlp: boolean;
  cookies_configured: boolean;
  spotify_server_keys: boolean;
  active_streams?: number;
  max_concurrent_streams: number;
  max_playlist_tracks: number;
}

export type QueueStatus = "queued" | "streaming" | "done" | "failed" | "cancelled";

export interface QueueItem {
  id: string;
  track: TrackMeta;
  format: OutputFormat;
  bitrate: BitrateOption;
  videoQuality?: VideoQuality;
  status: QueueStatus;
  bytesLoaded: number;
  error?: string;
}

export interface HistoryEntry {
  id: string;
  title: string;
  creator?: string | null;
  source: SourceType;
  collection_type: CollectionType;
  format: OutputFormat;
  bitrate: BitrateOption;
  track_count: number;
  mode: SaveMode;
  cover_url?: string | null;
  timestamp: number;
}

export interface UserSettings {
  defaultFormat: AudioFormat;
  defaultBitrate: BitrateOption;
}
