import type {
  AudioFormat,
  BitrateOption,
  CollectionMeta,
  HealthResponse,
  TrackMeta,
  VideoQuality,
} from "../types";
import type { DirectoryHandleLike } from "./fs";
import { pickSaveZipFile, supportsSaveFilePicker, triggerBlobDownload } from "./fs";
import { sanitizeClientFilename } from "./format";

async function fetchWithBackoff(
  input: string,
  init: RequestInit,
  maxRetries = 2
): Promise<Response> {
  let attempt = 0;
  while (true) {
    const resp = await fetch(input, init);
    if ((resp.status === 503 || resp.status === 429) && attempt < maxRetries) {
      const retryAfter = Number(resp.headers.get("Retry-After") || 0);
      const jitterMs = Math.floor(Math.random() * 400);
      const waitMs = retryAfter > 0 ? retryAfter * 1000 + jitterMs : 1200 * (attempt + 1) + jitterMs;
      await new Promise<void>((resolve) => {
        const timer = setTimeout(resolve, Math.min(waitMs, 8000));
        init.signal?.addEventListener(
          "abort",
          () => {
            clearTimeout(timer);
            resolve();
          },
          { once: true }
        );
      });
      if (init.signal?.aborted) {
        throw new DOMException("Aborted", "AbortError");
      }
      attempt += 1;
      continue;
    }
    return resp;
  }
}

export async function fetchHealth(): Promise<HealthResponse> {
  const resp = await fetch("/api/health");
  if (!resp.ok) throw new Error("Server health check failed");
  return resp.json();
}

export async function inspectMediaUrl(url: string): Promise<CollectionMeta> {
  const resp = await fetch("/api/inspect", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ url }),
  });
  if (!resp.ok) {
    const err = await resp.json().catch(() => ({ detail: "Failed to inspect link." }));
    throw new Error(err.detail || "Failed to inspect link.");
  }
  return resp.json();
}

export async function searchTracksByName(query: string): Promise<CollectionMeta> {
  const resp = await fetch("/api/search", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ query }),
  });
  if (!resp.ok) {
    const err = await resp.json().catch(() => ({ detail: "Search failed." }));
    throw new Error(err.detail || "Search failed.");
  }
  return resp.json();
}

export async function streamTrackToUser(opts: {
  track: TrackMeta;
  format: AudioFormat;
  bitrate: BitrateOption;
  signal: AbortSignal;
  dirHandle?: DirectoryHandleLike | null;
  indexPrefix?: number;
  onProgress: (bytesLoaded: number) => void;
}): Promise<number> {
  const { track, format, bitrate, signal, dirHandle, indexPrefix, onProgress } = opts;
  const resp = await fetchWithBackoff("/api/stream/track", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ track, format, bitrate }),
    signal,
  });

  if (!resp.ok) {
    const err = await resp.json().catch(() => ({ detail: "Stream failed." }));
    throw new Error(err.detail || "Stream failed.");
  }

  const serverName = resp.headers.get("X-Track-Filename");
  const baseName = serverName
    ? decodeURIComponent(serverName)
    : `${sanitizeClientFilename(`${track.artist} - ${track.title}`)}.${format}`;
  const finalName = indexPrefix !== undefined ? `${String(indexPrefix).padStart(2, "0")} - ${baseName}` : baseName;

  if (!resp.body) {
    throw new Error("Streaming response body is unavailable in this browser.");
  }

  const reader = resp.body.getReader();
  let total = 0;

  if (dirHandle) {
    const fileHandle = await dirHandle.getFileHandle(sanitizeClientFilename(finalName), { create: true });
    const writable = await fileHandle.createWritable();
    try {
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        if (value) {
          await writable.write(value);
          total += value.byteLength;
          onProgress(total);
        }
      }
      await writable.close();
      return total;
    } catch (err) {
      await writable.abort().catch(() => undefined);
      throw err;
    }
  }

  // Fallback for single-track or non-Chromium browsers: assemble in browser RAM and save locally.
  const chunks: Uint8Array[] = [];
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    if (value) {
      chunks.push(value);
      total += value.byteLength;
      onProgress(total);
    }
  }
  const mime = resp.headers.get("Content-Type") || "application/octet-stream";
  triggerBlobDownload(new Blob(chunks as BlobPart[], { type: mime }), finalName);
  return total;
}

export async function streamVideoToUser(opts: {
  track: TrackMeta;
  quality: VideoQuality;
  signal: AbortSignal;
  dirHandle?: DirectoryHandleLike | null;
  indexPrefix?: number;
  onProgress: (bytesLoaded: number) => void;
}): Promise<number> {
  const { track, quality, signal, dirHandle, indexPrefix, onProgress } = opts;
  const resp = await fetchWithBackoff("/api/stream/video", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ track, quality }),
    signal,
  });

  if (!resp.ok) {
    const err = await resp.json().catch(() => ({ detail: "Video stream failed." }));
    throw new Error(err.detail || "Video stream failed.");
  }

  const serverName = resp.headers.get("X-Track-Filename");
  const baseName = serverName
    ? decodeURIComponent(serverName)
    : `${sanitizeClientFilename(`${track.artist} - ${track.title}`)}.mp4`;
  const finalName = indexPrefix !== undefined ? `${String(indexPrefix).padStart(2, "0")} - ${baseName}` : baseName;

  if (!resp.body) {
    throw new Error("Streaming response body is unavailable in this browser.");
  }

  const reader = resp.body.getReader();
  let total = 0;

  if (dirHandle) {
    const fileHandle = await dirHandle.getFileHandle(sanitizeClientFilename(finalName), { create: true });
    const writable = await fileHandle.createWritable();
    try {
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        if (value) {
          await writable.write(value);
          total += value.byteLength;
          onProgress(total);
        }
      }
      await writable.close();
      return total;
    } catch (err) {
      await writable.abort().catch(() => undefined);
      throw err;
    }
  }

  const chunks: Uint8Array[] = [];
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    if (value) {
      chunks.push(value);
      total += value.byteLength;
      onProgress(total);
    }
  }
  triggerBlobDownload(new Blob(chunks as BlobPart[], { type: "video/mp4" }), finalName);
  return total;
}

export async function streamPlaylistZipToUser(opts: {
  title: string;
  tracks: TrackMeta[];
  format: AudioFormat;
  bitrate: BitrateOption;
  signal: AbortSignal;
  onProgress: (bytesLoaded: number) => void;
}): Promise<number> {
  const { title, tracks, format, bitrate, signal, onProgress } = opts;
  const zipName = `${sanitizeClientFilename(title, "crate-playlist")}.zip`;

  // On Chromium browsers, open the save picker up front so large playlists stream
  // directly to disk without buffering the entire ZIP in browser RAM.
  const fileHandle = supportsSaveFilePicker() ? await pickSaveZipFile(zipName) : null;
  if (supportsSaveFilePicker() && !fileHandle) {
    throw new DOMException("Save dialog cancelled", "AbortError");
  }

  const resp = await fetchWithBackoff("/api/stream/zip", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ title, tracks, format, bitrate }),
    signal,
  });

  if (!resp.ok) {
    const err = await resp.json().catch(() => ({ detail: "ZIP stream failed." }));
    throw new Error(err.detail || "ZIP stream failed.");
  }

  if (!resp.body) {
    throw new Error("Streaming response body is unavailable.");
  }

  const reader = resp.body.getReader();
  let total = 0;

  if (fileHandle) {
    const writable = await fileHandle.createWritable();
    try {
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        if (value) {
          await writable.write(value);
          total += value.byteLength;
          onProgress(total);
        }
      }
      await writable.close();
      return total;
    } catch (err) {
      await writable.abort().catch(() => undefined);
      throw err;
    }
  }

  const chunks: Uint8Array[] = [];
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    if (value) {
      chunks.push(value);
      total += value.byteLength;
      onProgress(total);
    }
  }

  triggerBlobDownload(new Blob(chunks as BlobPart[], { type: "application/zip" }), zipName);
  return total;
}
