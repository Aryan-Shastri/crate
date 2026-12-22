// File System Access API helper for Direct-to-Folder saving (Chrome / Edge / Brave).

export interface WritableFileLike {
  createWritable(): Promise<{
    write(chunk: Uint8Array): Promise<void>;
    close(): Promise<void>;
    abort(): Promise<void>;
  }>;
}

export interface DirectoryHandleLike {
  getFileHandle(name: string, options?: { create?: boolean }): Promise<WritableFileLike>;
}

export function supportsDirectoryPicker(): boolean {
  return typeof window !== "undefined" && "showDirectoryPicker" in window;
}

export function supportsSaveFilePicker(): boolean {
  return typeof window !== "undefined" && "showSaveFilePicker" in window;
}

export async function pickSaveZipFile(suggestedName: string): Promise<WritableFileLike | null> {
  if (!supportsSaveFilePicker()) return null;
  try {
    const picker = (window as unknown as {
      showSaveFilePicker: (opts: {
        suggestedName: string;
        types: { description: string; accept: Record<string, string[]> }[];
      }) => Promise<WritableFileLike>;
    }).showSaveFilePicker;
    return await picker({
      suggestedName,
      types: [{ description: "ZIP Archive", accept: { "application/zip": [".zip"] } }],
    });
  } catch {
    return null;
  }
}

export async function pickDownloadDirectory(): Promise<DirectoryHandleLike | null> {
  if (!supportsDirectoryPicker()) return null;
  try {
    const picker = (window as unknown as {
      showDirectoryPicker: (opts?: { mode?: "readwrite" }) => Promise<DirectoryHandleLike>;
    }).showDirectoryPicker;
    return await picker({ mode: "readwrite" });
  } catch {
    // User cancelled picker
    return null;
  }
}

export function triggerBlobDownload(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  setTimeout(() => URL.revokeObjectURL(url), 10_000);
}
