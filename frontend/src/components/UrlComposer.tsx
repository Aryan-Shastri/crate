import { ArrowRight, ClipboardPaste, Disc3, Link2, Loader2, Radio } from "lucide-react";
import { detectSourceFromUrl, sourceLabel } from "../lib/format";

interface UrlComposerProps {
  url: string;
  onChange: (value: string) => void;
  onSubmit: () => void;
  loading: boolean;
  error: string | null;
  hasRelease: boolean;
}

export function UrlComposer({
  url,
  onChange,
  onSubmit,
  loading,
  error,
  hasRelease,
}: UrlComposerProps) {
  const detected = detectSourceFromUrl(url);

  async function handlePaste() {
    try {
      const text = await navigator.clipboard.readText();
      if (text) onChange(text.trim());
    } catch {
      // Clipboard permission denied; user can paste manually with Ctrl+V.
    }
  }

  return (
    <section className={`relative ${hasRelease ? "pt-10 pb-8" : "pt-20 pb-12 sm:pt-28"}`}>
      <div className="mx-auto max-w-[760px] text-center">
        <h1 className="enter-deck text-balance text-[36px] font-medium leading-[1.08] tracking-[-0.03em] text-[#ededed] sm:text-[52px]">
          Save any playlist,
          <br className="hidden sm:block" /> straight to disk
        </h1>

        <p className="enter-deck delay-1 mx-auto mt-4 max-w-[480px] text-[15px] leading-[1.55] text-[#a1a1a6]">
          Stream tracks and playlists from Spotify and YouTube Music directly to your device.
          Zero server storage. No account.
        </p>

        {/* Export Clips inspired single-bar URL composer */}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            onSubmit();
          }}
          className="enter-deck delay-2 mt-8"
        >
          <div className="surface-highlight flex items-center gap-2 rounded-[14px] border border-[var(--border-strong)] bg-[#19191b] p-1.5 transition-colors duration-150 focus-within:border-[rgba(237,237,237,0.3)]">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center text-[#85858b]">
              {detected === "spotify" ? (
                <Disc3 className="h-4 w-4 text-[#4cc38a]" strokeWidth={1.5} />
              ) : detected === "youtube_music" || detected === "youtube" ? (
                <Radio className="h-4 w-4 text-[#ededed]" strokeWidth={1.5} />
              ) : (
                <Link2 className="h-4 w-4" strokeWidth={1.5} />
              )}
            </div>

            <input
              type="text"
              value={url}
              onChange={(e) => onChange(e.target.value)}
              placeholder="Paste a Spotify/YT Music link or search a song"
              aria-label="Spotify URL, YouTube Music URL, or song search"
              className="h-10 min-w-0 flex-1 bg-transparent text-[14px] text-[#ededed] placeholder:text-[#85858b] focus:outline-none focus-visible:outline-none"
              autoComplete="off"
              spellCheck={false}
            />

            {detected && (
              <span className="hidden shrink-0 items-center rounded-[6px] border border-[var(--border-hairline)] bg-[#232325] px-2 py-1 font-mono-tabular text-[11px] text-[#a1a1a6] sm:inline-flex">
                {sourceLabel(detected)}
              </span>
            )}

            <button
              type="button"
              onClick={handlePaste}
              className="hidden h-9 shrink-0 items-center gap-1.5 rounded-[8px] border border-[var(--border-hairline)] bg-[#232325] px-3 text-[13px] font-medium text-[#a1a1a6] transition-colors duration-150 hover:text-[#ededed] sm:inline-flex cursor-pointer"
            >
              <ClipboardPaste className="h-3.5 w-3.5" strokeWidth={1.5} />
              <span>Paste</span>
            </button>

            <button
              type="submit"
              disabled={loading || !url.trim()}
              className="flex h-10 shrink-0 items-center gap-2 rounded-[9px] bg-[#ededed] px-4 text-[13px] font-medium text-[#141415] transition-[background-color,opacity,transform] duration-150 hover:bg-white active:scale-[0.98] disabled:opacity-40 cursor-pointer disabled:cursor-not-allowed"
            >
              {loading ? (
                <>
                  <Loader2 className="h-3.5 w-3.5 animate-spin" strokeWidth={1.75} />
                  <span>Fetching</span>
                </>
              ) : (
                <>
                  <span>Fetch</span>
                  <ArrowRight className="h-3.5 w-3.5" strokeWidth={1.75} />
                </>
              )}
            </button>
          </div>

          {error && (
            <p
              role="alert"
              className="mt-3 text-left text-[13px] text-[#e5484d] pl-2"
            >
              {error}
            </p>
          )}
        </form>

        {/* Quiet monochrome technical spec strip (Export Clips inspired) */}
        {!hasRelease && (
          <div className="enter-deck delay-3 mt-10 border-t border-[var(--border-hairline)] pt-5">
            <div className="flex flex-wrap items-center justify-center gap-x-6 gap-y-2 font-mono-tabular text-[12px] text-[#85858b]">
              <span>open.spotify.com/playlist</span>
              <span>open.spotify.com/track</span>
              <span>music.youtube.com/playlist</span>
              <span className="text-[#a1a1a6]">MP3 320k · M4A · Opus</span>
            </div>
            <p className="mt-4 text-[12px] text-[#85858b]">
              Press{" "}
              <kbd className="rounded-[4px] border border-[var(--border-hairline)] bg-[#19191b] px-1.5 py-0.5 font-mono-tabular text-[11px] text-[#a1a1a6]">
                Ctrl+V
              </kbd>{" "}
              to paste and{" "}
              <kbd className="rounded-[4px] border border-[var(--border-hairline)] bg-[#19191b] px-1.5 py-0.5 font-mono-tabular text-[11px] text-[#a1a1a6]">
                Enter
              </kbd>{" "}
              to inspect
            </p>
          </div>
        )}
      </div>
    </section>
  );
}
