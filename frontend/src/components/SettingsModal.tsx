import { useEffect } from "react";
import { X } from "lucide-react";
import type { AudioFormat, BitrateOption, HealthResponse, UserSettings } from "../types";

interface SettingsModalProps {
  open: boolean;
  onClose: () => void;
  settings: UserSettings;
  onUpdate: (next: UserSettings) => void;
  health: HealthResponse | null;
}

export function SettingsModal({ open, onClose, settings, onUpdate, health }: SettingsModalProps) {
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm"
      role="dialog"
      aria-modal="true"
      aria-label="Settings"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div className="surface-highlight w-full max-w-[460px] rounded-[16px] border border-[var(--border-strong)] bg-[#19191b] p-6">
        <div className="flex items-center justify-between">
          <h2 className="text-[18px] font-medium tracking-[-0.01em] text-[#ededed]">Settings</h2>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close settings"
            className="flex h-8 w-8 items-center justify-center rounded-[8px] text-[#85858b] transition-colors duration-150 hover:bg-[#232325] hover:text-[#ededed] cursor-pointer"
          >
            <X className="h-4 w-4" strokeWidth={1.5} />
          </button>
        </div>

        <div className="mt-5 space-y-5">
          {/* Default output */}
          <div>
            <label className="block text-[13px] font-medium text-[#ededed]">
              Default output
            </label>
            <div className="mt-2 grid grid-cols-2 gap-2">
              <select
                value={settings.defaultFormat}
                onChange={(e) =>
                  onUpdate({ ...settings, defaultFormat: e.target.value as AudioFormat })
                }
                aria-label="Default audio format"
                className="h-9 rounded-[8px] border border-[var(--border-hairline)] bg-[#0f0f10] px-3 font-mono-tabular text-[13px] text-[#ededed]"
              >
                <option value="mp3">MP3</option>
                <option value="m4a">M4A</option>
                <option value="opus">Opus</option>
                <option value="flac">FLAC</option>
              </select>

              <select
                value={settings.defaultBitrate}
                disabled={settings.defaultFormat === "flac"}
                onChange={(e) =>
                  onUpdate({ ...settings, defaultBitrate: e.target.value as BitrateOption })
                }
                aria-label="Default bitrate"
                className="h-9 rounded-[8px] border border-[var(--border-hairline)] bg-[#0f0f10] px-3 font-mono-tabular text-[13px] text-[#ededed] disabled:opacity-40"
              >
                <option value="320">320 kbps</option>
                <option value="192">192 kbps</option>
                <option value="128">128 kbps</option>
              </select>
            </div>
          </div>

          {/* Server status ledger */}
          <div className="border-t border-[var(--border-hairline)] pt-5">
            <p className="text-[13px] font-medium text-[#ededed]">Server status</p>
            <dl className="mt-2.5 space-y-2 font-mono-tabular text-[12px]">
              <StatusRow label="Storage mode" value="Zero persistence" good />
              <StatusRow label="FFmpeg" value={health?.ffmpeg ? "Ready" : "Unavailable"} good={health?.ffmpeg} />
              <StatusRow label="yt-dlp" value={health?.ytdlp ? "Ready" : "Unavailable"} good={health?.ytdlp} />
              <StatusRow
                label="YouTube cookies"
                value={health?.cookies_configured ? "Configured" : "Not set"}
                good={health?.cookies_configured}
              />
              <StatusRow
                label="Max playlist cap"
                value={health ? `${health.max_playlist_tracks} tracks` : "--"}
              />
            </dl>
          </div>
        </div>

        <div className="mt-6 flex items-center justify-between border-t border-[var(--border-hairline)] pt-4">
          <span className="text-[12px] text-[#85858b]">
            Press{" "}
            <kbd className="rounded-[4px] border border-[var(--border-hairline)] bg-[#0f0f10] px-1.5 py-0.5 font-mono-tabular text-[11px] text-[#a1a1a6]">
              Esc
            </kbd>{" "}
            to close
          </span>
          <button
            type="button"
            onClick={onClose}
            className="h-8 rounded-[8px] bg-[#ededed] px-4 text-[13px] font-medium text-[#141415] transition-colors duration-150 hover:bg-white cursor-pointer"
          >
            Done
          </button>
        </div>
      </div>
    </div>
  );
}

function StatusRow({ label, value, good }: { label: string; value: string; good?: boolean }) {
  return (
    <div className="flex items-center justify-between">
      <dt className="text-[#85858b]">{label}</dt>
      <dd className={good === true ? "text-[#4cc38a]" : good === false ? "text-[#a1a1a6]" : "text-[#ededed]"}>
        {value}
      </dd>
    </div>
  );
}
