import { ArrowUpRight, X } from "lucide-react";
import { formatBytes } from "../lib/format";

interface TransferBarProps {
  label: string;
  sublabel: string;
  bytesLoaded: number;
  onOpenQueue: () => void;
  onCancel: () => void;
}

export function TransferBar({
  label,
  sublabel,
  bytesLoaded,
  onOpenQueue,
  onCancel,
}: TransferBarProps) {
  return (
    <div className="fixed inset-x-0 bottom-4 z-40 px-4">
      <div className="surface-highlight mx-auto flex max-w-[560px] items-center justify-between gap-4 rounded-[12px] border border-[var(--border-strong)] bg-[#19191b]/95 px-4 py-2.5 backdrop-blur-md">
        <button
          type="button"
          onClick={onOpenQueue}
          className="flex min-w-0 flex-1 items-center gap-3 text-left cursor-pointer"
        >
          <span className="flex shrink-0 items-end gap-[2px]" aria-hidden="true">
            <span className="eq-bar" />
            <span className="eq-bar" />
            <span className="eq-bar" />
          </span>
          <div className="min-w-0">
            <p className="truncate text-[13px] font-medium text-[#ededed]">{label}</p>
            <p className="truncate text-[12px] text-[#a1a1a6]">{sublabel}</p>
          </div>
        </button>

        <div className="flex shrink-0 items-center gap-2">
          <span className="font-mono-tabular text-[12px] text-[#4cc38a]">
            {formatBytes(bytesLoaded)}
          </span>
          <button
            type="button"
            onClick={onOpenQueue}
            aria-label="Open transfer queue"
            className="flex h-7 w-7 items-center justify-center rounded-[6px] text-[#a1a1a6] transition-colors duration-150 hover:bg-[#232325] hover:text-[#ededed] cursor-pointer"
          >
            <ArrowUpRight className="h-4 w-4" strokeWidth={1.5} />
          </button>
          <button
            type="button"
            onClick={onCancel}
            aria-label="Cancel active transfer"
            className="flex h-7 w-7 items-center justify-center rounded-[6px] text-[#a1a1a6] transition-colors duration-150 hover:bg-[#232325] hover:text-[#e5484d] cursor-pointer"
          >
            <X className="h-4 w-4" strokeWidth={1.5} />
          </button>
        </div>
      </div>
    </div>
  );
}
