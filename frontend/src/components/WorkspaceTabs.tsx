import {
  BarChart3,
  BookOpenCheck,
  BookmarkCheck,
  Compass,
  FileSearch2,
} from 'lucide-react';
import { type KeyboardEvent, useRef } from 'react';

export type WorkspaceTabKey =
  | 'DISCOVER'
  | 'TRACKER'
  | 'INSIGHTS'
  | 'ANALYZER'
  | 'CODES';

interface WorkspaceTabsProps {
  activeTab: WorkspaceTabKey;
  trackedCount: number;
  onChange: (tab: WorkspaceTabKey) => void;
}

const TAB_ITEMS: Array<{
  key: WorkspaceTabKey;
  label: string;
  icon: typeof Compass;
}> = [
  { key: 'DISCOVER', label: 'Keşfet & Eşleştir', icon: Compass },
  { key: 'TRACKER', label: 'Tercih & Takip Panosu', icon: BookmarkCheck },
  { key: 'INSIGHTS', label: 'Analitik & Senaryo', icon: BarChart3 },
  { key: 'ANALYZER', label: 'İlan / PDF Analizörü', icon: FileSearch2 },
  { key: 'CODES', label: 'Nitelik Kodu Rehberi', icon: BookOpenCheck },
];

export function WorkspaceTabs({ activeTab, trackedCount, onChange }: WorkspaceTabsProps) {
  const buttonRefs = useRef<Array<HTMLButtonElement | null>>([]);

  const selectTab = (index: number) => {
    const item = TAB_ITEMS[index];
    if (!item) return;
    onChange(item.key);
    const el = buttonRefs.current[index];
    if (el) {
      el.focus();
      el.scrollIntoView?.({ block: 'nearest', inline: 'nearest' });
    }
  };

  const handleKeyDown = (e: KeyboardEvent<HTMLButtonElement>, currentIndex: number) => {
    if (e.key === 'ArrowRight') {
      e.preventDefault();
      selectTab((currentIndex + 1) % TAB_ITEMS.length);
    } else if (e.key === 'ArrowLeft') {
      e.preventDefault();
      selectTab((currentIndex - 1 + TAB_ITEMS.length) % TAB_ITEMS.length);
    } else if (e.key === 'Home') {
      e.preventDefault();
      selectTab(0);
    } else if (e.key === 'End') {
      e.preventDefault();
      selectTab(TAB_ITEMS.length - 1);
    }
  };

  return (
    <nav aria-label="Platform çalışma alanları" className="mb-5">
      <div className="glass-surface rounded-2xl border border-slate-700/80 px-2 py-1.5 shadow-lg shadow-slate-950/50">
        <div
          className="workspace-tabs"
          role="tablist"
          aria-label="KPSS Asistanı çalışma modülleri"
          {...({ focusgroup: 'tablist nomemory' } as Record<string, string>)}
        >
          {TAB_ITEMS.map((item, idx) => {
            const Icon = item.icon;
            const selected = activeTab === item.key;
            return (
              <button
                key={item.key}
                ref={(el) => {
                  buttonRefs.current[idx] = el;
                }}
                type="button"
                role="tab"
                id={`workspace-tab-${item.key.toLowerCase()}`}
                aria-selected={selected}
                tabIndex={selected ? 0 : -1}
                {...(selected ? ({ focusgroupstart: '' } as Record<string, string>) : {})}
                onClick={() => {
                  onChange(item.key);
                  buttonRefs.current[idx]?.scrollIntoView?.({
                    block: 'nearest',
                    inline: 'nearest',
                  });
                }}
                onKeyDown={(e) => handleKeyDown(e, idx)}
                className={`workspace-tab-btn inline-flex items-center gap-2 rounded-xl px-3.5 py-2.5 text-xs font-semibold transition sm:text-sm ${
                  selected
                    ? 'bg-indigo-600/20 text-indigo-200'
                    : 'text-slate-300 hover:bg-slate-800/70 hover:text-slate-100'
                }`}
              >
                <Icon
                  className={`h-4 w-4 shrink-0 ${selected ? 'text-indigo-300' : 'text-slate-400'}`}
                  aria-hidden="true"
                />
                <span>{item.label}</span>
                {item.key === 'TRACKER' && trackedCount > 0 && (
                  <span className="inline-flex min-w-5 items-center justify-center rounded-full bg-emerald-500/20 px-1.5 py-0.5 text-[11px] font-bold text-emerald-200 ring-1 ring-emerald-500/40">
                    {trackedCount}
                  </span>
                )}
              </button>
            );
          })}
        </div>
      </div>
    </nav>
  );
}
