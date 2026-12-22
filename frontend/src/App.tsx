import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type {
  BitrateOption,
  CollectionMeta,
  HealthResponse,
  HistoryEntry,
  OutputFormat,
  QueueItem,
  QueueStatus,
  SaveMode,
  TrackMeta,
  UserSettings,
  VideoQuality,
} from "./types";
import {
  fetchHealth,
  inspectMediaUrl,
  searchTracksByName,
  streamPlaylistZipToUser,
  streamTrackToUser,
  streamVideoToUser,
} from "./lib/api";
import { estimateAudioBytes } from "./lib/format";
import { pickDownloadDirectory, supportsDirectoryPicker } from "./lib/fs";
import { clearHistory, loadHistory, loadSettings, pushHistory, saveSettings } from "./lib/storage";
import { Header, type NavTab } from "./components/Header";
import { UrlComposer } from "./components/UrlComposer";
import { ReleasePreview } from "./components/ReleasePreview";
import { TrackTable } from "./components/TrackTable";
import { QueueView, type ZipProgressState } from "./components/QueueView";
import { HistoryView } from "./components/HistoryView";
import { TransferBar } from "./components/TransferBar";
import { SettingsModal } from "./components/SettingsModal";

export default function App() {
  const [activeTab, setActiveTab] = useState<NavTab>("inspect");
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [settings, setSettings] = useState<UserSettings>(() => loadSettings());
  const [health, setHealth] = useState<HealthResponse | null>(null);

  const [url, setUrl] = useState("");
  const [inspectLoading, setInspectLoading] = useState(false);
  const [inspectError, setInspectError] = useState<string | null>(null);
  const [collection, setCollection] = useState<CollectionMeta | null>(null);
  const [selectedIds, setSelectedIds] = useState<Set<string>>(new Set());

  const [format, setFormat] = useState<OutputFormat>(() => loadSettings().defaultFormat);
  const [bitrate, setBitrate] = useState<BitrateOption>(() => loadSettings().defaultBitrate);
  const [videoQuality, setVideoQuality] = useState<VideoQuality>("1080");
  const [saveMode, setSaveMode] = useState<SaveMode>(() => (supportsDirectoryPicker() ? "folder" : "zip"));

  const [queue, setQueue] = useState<QueueItem[]>([]);
  const [zipActive, setZipActive] = useState<ZipProgressState | null>(null);
  const [zipError, setZipError] = useState<string | null>(null);
  const [history, setHistory] = useState<HistoryEntry[]>(() => loadHistory());

  const abortRef = useRef<AbortController | null>(null);

  useEffect(() => {
    fetchHealth()
      .then(setHealth)
      .catch(() => setHealth(null));
  }, []);

  const updateSettings = useCallback((next: UserSettings) => {
    setSettings(next);
    saveSettings(next);
    setFormat(next.defaultFormat);
    setBitrate(next.defaultBitrate);
  }, []);

  const handleInspect = useCallback(async () => {
    const trimmed = url.trim();
    if (!trimmed) return;
    setInspectLoading(true);
    setInspectError(null);
    try {
      const looksLikeUrl = /^https?:\/\//i.test(trimmed);
      const data = looksLikeUrl
        ? await inspectMediaUrl(trimmed)
        : await searchTracksByName(trimmed);
      setCollection(data);
      setSelectedIds(new Set(looksLikeUrl ? data.tracks.map((t) => t.id) : []));
      if (data.source === "spotify" && format === "mp4") {
        setFormat(settings.defaultFormat);
      }
    } catch (err) {
      setInspectError(err instanceof Error ? err.message : "Could not inspect link.");
    } finally {
      setInspectLoading(false);
    }
  }, [url, format, settings.defaultFormat]);

  const toggleTrack = useCallback((id: string) => {
    setSelectedIds((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }, []);

  const toggleAll = useCallback(() => {
    if (!collection) return;
    setSelectedIds((prev) =>
      prev.size === collection.tracks.length ? new Set() : new Set(collection.tracks.map((t) => t.id))
    );
  }, [collection]);

  const recordHistory = useCallback(
    (col: CollectionMeta, count: number, mode: SaveMode) => {
      const next = pushHistory({
        id: `${col.id}:${Date.now()}`,
        title: col.title,
        creator: col.creator,
        source: col.source,
        collection_type: col.collection_type,
        format,
        bitrate,
        track_count: count,
        mode,
        cover_url: col.cover_url,
        timestamp: Date.now(),
      });
      setHistory(next);
    },
    [format, bitrate]
  );

  const runTrackBatch = useCallback(
    async (tracks: TrackMeta[], mode: SaveMode, colContext?: CollectionMeta | null) => {
      if (tracks.length === 0) return;

      const controller = new AbortController();
      abortRef.current?.abort();
      abortRef.current = controller;

      if (mode === "zip" && tracks.length > 1 && format !== "mp4") {
        const title = colContext?.title || "crate-playlist";
        const estimatedBytes = tracks.reduce(
          (sum, t) => sum + estimateAudioBytes(t.duration_ms, format, bitrate),
          0
        );
        setZipError(null);
        setZipActive({ title, trackCount: tracks.length, bytesLoaded: 0, estimatedBytes });
        setActiveTab("queue");
        try {
          await streamPlaylistZipToUser({
            title,
            tracks,
            format,
            bitrate,
            signal: controller.signal,
            onProgress: (bytes) =>
              setZipActive({ title, trackCount: tracks.length, bytesLoaded: bytes, estimatedBytes }),
          });
          if (colContext) recordHistory(colContext, tracks.length, "zip");
        } catch (err) {
          if (!(err instanceof DOMException && err.name === "AbortError")) {
            setZipError(err instanceof Error ? err.message : "ZIP stream failed.");
          }
        } finally {
          setZipActive(null);
        }
        return;
      }

      let dirHandle = null;
      if (mode === "folder" && tracks.length > 1) {
        dirHandle = await pickDownloadDirectory();
        if (!dirHandle) return;
      }

      const newItems: QueueItem[] = tracks.map((track) => ({
        id: `${track.id}-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
        track,
        format,
        bitrate,
        videoQuality,
        status: "queued",
        bytesLoaded: 0,
      }));
      setQueue((prev) => [...newItems, ...prev]);

      let savedCount = 0;
      for (let i = 0; i < newItems.length; i++) {
        const item = newItems[i];
        if (controller.signal.aborted) {
          setQueue((prev) =>
            prev.map((q) => (q.id === item.id ? { ...q, status: "cancelled" } : q))
          );
          continue;
        }
        setQueue((prev) =>
          prev.map((q) => (q.id === item.id ? { ...q, status: "streaming", error: undefined } : q))
        );
        try {
          const totalBytes =
            item.format === "mp4"
              ? await streamVideoToUser({
                  track: item.track,
                  quality: item.videoQuality || "720",
                  signal: controller.signal,
                  dirHandle,
                  indexPrefix: tracks.length > 1 ? i + 1 : undefined,
                  onProgress: (bytes) => {
                    setQueue((prev) =>
                      prev.map((q) => (q.id === item.id ? { ...q, bytesLoaded: bytes } : q))
                    );
                  },
                })
              : await streamTrackToUser({
                  track: item.track,
                  format: item.format,
                  bitrate: item.bitrate,
                  signal: controller.signal,
                  dirHandle,
                  indexPrefix: tracks.length > 1 ? i + 1 : undefined,
                  onProgress: (bytes) => {
                    setQueue((prev) =>
                      prev.map((q) => (q.id === item.id ? { ...q, bytesLoaded: bytes } : q))
                    );
                  },
                });
          savedCount += 1;
          setQueue((prev) =>
            prev.map((q) =>
              q.id === item.id ? { ...q, status: "done", bytesLoaded: totalBytes } : q
            )
          );
        } catch (err) {
          const aborted = err instanceof DOMException && err.name === "AbortError";
          setQueue((prev) =>
            prev.map((q) =>
              q.id === item.id
                ? {
                    ...q,
                    status: aborted ? "cancelled" : "failed",
                    error: aborted ? undefined : err instanceof Error ? err.message : "Failed",
                  }
                : q
            )
          );
        }
      }

      if (savedCount > 0 && colContext) {
        recordHistory(colContext, savedCount, dirHandle ? "folder" : "browser");
      }
    },
    [format, bitrate, videoQuality, recordHistory]
  );

  const handleDownloadSelected = useCallback(() => {
    if (!collection) return;
    const picked = collection.tracks.filter((t) => selectedIds.has(t.id));
    if (picked.length === 0) return;
    const effectiveMode: SaveMode = picked.length === 1 ? "browser" : saveMode;
    void runTrackBatch(picked, effectiveMode, collection);
  }, [collection, selectedIds, saveMode, runTrackBatch]);

  const handleCancelAll = useCallback(() => {
    abortRef.current?.abort();
    setZipActive(null);
    setQueue((prev) =>
      prev.map((q) =>
        q.status === "queued" || q.status === "streaming" ? { ...q, status: "cancelled" } : q
      )
    );
  }, []);

  const handleRetryItem = useCallback(
    (item: QueueItem) => {
      setQueue((prev) => prev.filter((q) => q.id !== item.id));
      void runTrackBatch([item.track], "browser", collection);
    },
    [runTrackBatch, collection]
  );

  const activeItems = useMemo(
    () => queue.filter((i) => i.status === "streaming" || i.status === "queued"),
    [queue]
  );
  const streamingItem = queue.find((i) => i.status === "streaming");

  const trackStatuses = useMemo(() => {
    const map: Record<string, QueueStatus | undefined> = {};
    for (const item of queue) {
      if (!map[item.track.id] || item.status === "streaming") {
        map[item.track.id] = item.status;
      }
    }
    return map;
  }, [queue]);

  return (
    <div className="relative min-h-screen bg-[#141415] text-[#ededed]">
      <div aria-hidden="true" className="studio-grain" />
      <div aria-hidden="true" className="corner-dots pointer-events-none fixed inset-0 z-0" />

      <div className="relative z-10 flex min-h-screen flex-col">
        <Header
          activeTab={activeTab}
          onTabChange={setActiveTab}
          activeCount={activeItems.length + (zipActive ? 1 : 0)}
          historyCount={history.length}
          onOpenSettings={() => setSettingsOpen(true)}
        />

        <main className="mx-auto w-full max-w-[1160px] flex-1 px-4 sm:px-6">
          {activeTab === "inspect" && (
            <div className="pb-24">
              <UrlComposer
                url={url}
                onChange={setUrl}
                onSubmit={() => void handleInspect()}
                loading={inspectLoading}
                error={inspectError}
                hasRelease={Boolean(collection)}
              />

              {collection && (
                <div className="mx-auto max-w-[920px]">
                  <ReleasePreview
                    collection={collection}
                    selectedCount={selectedIds.size}
                    format={format}
                    bitrate={bitrate}
                    videoQuality={videoQuality}
                    saveMode={saveMode}
                    onFormatChange={setFormat}
                    onBitrateChange={setBitrate}
                    onVideoQualityChange={setVideoQuality}
                    onSaveModeChange={setSaveMode}
                    onDownloadSelected={handleDownloadSelected}
                    busy={Boolean(zipActive)}
                  />
                  <TrackTable
                    tracks={collection.tracks}
                    selectedIds={selectedIds}
                    onToggleTrack={toggleTrack}
                    onToggleAll={toggleAll}
                    onDownloadOne={(track) => void runTrackBatch([track], "browser", collection)}
                    trackStatuses={trackStatuses}
                  />
                </div>
              )}
            </div>
          )}

          {activeTab === "queue" && (
            <QueueView
              items={queue}
              zipActive={zipActive}
              zipError={zipError}
              onCancelAll={handleCancelAll}
              onRetryItem={handleRetryItem}
              onClearFinished={() =>
                setQueue((prev) =>
                  prev.filter((i) => i.status === "queued" || i.status === "streaming")
                )
              }
            />
          )}

          {activeTab === "history" && (
            <HistoryView
              entries={history}
              onClear={() => {
                clearHistory();
                setHistory([]);
              }}
            />
          )}
        </main>

        <footer className="border-t border-[var(--border-hairline)] py-6">
          <div className="mx-auto flex max-w-[1160px] flex-col items-center justify-between gap-2 px-4 text-[12px] text-[#85858b] sm:flex-row sm:px-6">
            <span>Crate · Zero-storage streaming utility · Not affiliated with Spotify or YouTube</span>
            <span>Download only content you have permission to save</span>
          </div>
        </footer>
      </div>

      {activeTab !== "queue" && (streamingItem || zipActive) && (
        <TransferBar
          label={zipActive ? `${zipActive.title}.zip` : streamingItem!.track.title}
          sublabel={
            zipActive
              ? "Streaming playlist archive to your device"
              : `${streamingItem!.track.artist} · ${activeItems.length} remaining`
          }
          bytesLoaded={zipActive ? zipActive.bytesLoaded : streamingItem!.bytesLoaded}
          onOpenQueue={() => setActiveTab("queue")}
          onCancel={handleCancelAll}
        />
      )}

      <SettingsModal
        open={settingsOpen}
        onClose={() => setSettingsOpen(false)}
        settings={settings}
        onUpdate={updateSettings}
        health={health}
      />
    </div>
  );
}
