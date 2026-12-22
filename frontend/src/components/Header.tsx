import { Settings } from "lucide-react";

export type NavTab = "inspect" | "queue" | "history";

interface HeaderProps {
  activeTab: NavTab;
  onTabChange: (tab: NavTab) => void;
  activeCount: number;
  historyCount: number;
  onOpenSettings: () => void;
}

export function Header({
  activeTab,
  onTabChange,
  activeCount,
  historyCount,
  onOpenSettings,
}: HeaderProps) {
  return (
    <header className="sticky top-0 z-40 border-b border-[var(--border-hairline)] bg-[#0f0f10]/80 backdrop-blur-md">
      <div className="mx-auto flex h-14 max-w-[1160px] items-center justify-between px-4 sm:px-6">
        <button
          type="button"
          onClick={() => onTabChange("inspect")}
          className="flex items-center gap-2.5 text-[16px] font-semibold tracking-[-0.02em] text-[#ededed] transition-opacity duration-150 hover:opacity-85 cursor-pointer"
          aria-label="Crate home"
        >
          <span
            aria-hidden="true"
            className="flex h-5 w-5 items-center justify-center rounded-[5px] border border-[rgba(237,237,237,0.18)] bg-[#19191b]"
          >
            <span className="h-2 w-2 rounded-full bg-[#ededed]" />
          </span>
          <span>Crate</span>
        </button>

        <nav aria-label="Primary" className="flex items-center gap-1">
          <TabButton active={activeTab === "inspect"} onClick={() => onTabChange("inspect")}>
            Inspect
          </TabButton>
          <TabButton active={activeTab === "queue"} onClick={() => onTabChange("queue")}>
            Queue
            {activeCount > 0 && (
              <span className="ml-1.5 font-mono-tabular text-[11px] text-[#4cc38a]">
                {activeCount}
              </span>
            )}
          </TabButton>
          <TabButton active={activeTab === "history"} onClick={() => onTabChange("history")}>
            History
            {historyCount > 0 && (
              <span className="ml-1.5 font-mono-tabular text-[11px] text-[#85858b]">
                {historyCount}
              </span>
            )}
          </TabButton>
        </nav>

        <button
          type="button"
          onClick={onOpenSettings}
          className="flex h-8 w-8 items-center justify-center rounded-[8px] border border-transparent text-[#a1a1a6] transition-colors duration-150 hover:border-[var(--border-hairline)] hover:bg-[#19191b] hover:text-[#ededed] cursor-pointer"
          aria-label="Open settings"
        >
          <Settings className="h-4 w-4" strokeWidth={1.5} />
        </button>
      </div>
    </header>
  );
}

function TabButton({
  active,
  onClick,
  children,
}: {
  active: boolean;
  onClick: () => void;
  children: React.ReactNode;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={`flex h-8 items-center rounded-[8px] px-3 text-[13px] font-medium transition-colors duration-150 cursor-pointer ${
        active
          ? "bg-[#232325] text-[#ededed] surface-highlight"
          : "text-[#a1a1a6] hover:bg-[#19191b] hover:text-[#ededed]"
      }`}
    >
      {children}
    </button>
  );
}
