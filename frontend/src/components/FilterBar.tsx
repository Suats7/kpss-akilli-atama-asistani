import { Search } from 'lucide-react';
import type { OfficialSource } from '../types/kpss';

export type EligibilityFilterTab = 'ALL' | 'ELIGIBLE' | 'CONDITIONAL_CHECK' | 'INELIGIBLE';
export type DataSourceMode = 'ALL' | 'OFFICIAL_ONLY' | 'DEMO_ONLY';

interface FilterBarProps {
  activeTab: EligibilityFilterTab;
  dataMode: DataSourceMode;
  query: string;
  city: string;
  sourceCode: string;
  includeExpired: boolean;
  availableCities: string[];
  sources: OfficialSource[];
  onTabChange: (tab: EligibilityFilterTab) => void;
  onDataModeChange: (mode: DataSourceMode) => void;
  onQueryChange: (q: string) => void;
  onCityChange: (city: string) => void;
  onSourceChange: (sourceCode: string) => void;
  onIncludeExpiredChange: (val: boolean) => void;
  onApplySearch: () => void;
}

export function FilterBar({
  activeTab,
  dataMode,
  query,
  city,
  sourceCode,
  includeExpired,
  availableCities,
  sources,
  onTabChange,
  onDataModeChange,
  onQueryChange,
  onCityChange,
  onSourceChange,
  onIncludeExpiredChange,
  onApplySearch,
}: FilterBarProps) {
  return (
    <section
      aria-label="İlan Filtreleme ve Arama"
      className="glass-surface mb-5 rounded-2xl border border-slate-700/80 p-4 shadow-lg shadow-slate-950/40"
    >
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap gap-2" role="tablist" aria-label="Uygunluk Filtresi">
          {(
            [
              ['ALL', 'Tümü'],
              ['ELIGIBLE', 'Başvurabilirim'],
              ['CONDITIONAL_CHECK', 'Ek Teyit Gerekli'],
              ['INELIGIBLE', 'Şartlar Eksik'],
            ] as const
          ).map(([tabKey, tabLabel]) => {
            const selected = activeTab === tabKey;
            return (
              <button
                key={tabKey}
                type="button"
                role="tab"
                aria-selected={selected}
                onClick={() => onTabChange(tabKey)}
                className={`rounded-lg px-3.5 py-2 text-xs font-semibold transition sm:text-sm ${
                  selected
                    ? 'bg-indigo-600 text-white shadow-sm shadow-indigo-950/60'
                    : 'border border-slate-700 bg-slate-900/75 text-slate-200 hover:border-slate-500 hover:bg-slate-800'
                }`}
              >
                {tabLabel}
              </button>
            );
          })}
        </div>

        {/* Canlı Resmî / Demo Mod Seçici */}
        <div
          className="flex flex-wrap gap-1 rounded-xl border border-slate-700/80 bg-slate-950/80 p-1"
          role="group"
          aria-label="Veri Kaynağı Modu"
        >
          {(
            [
              ['ALL', 'Resmî + Demo'],
              ['OFFICIAL_ONLY', 'Sadece Canlı Resmî'],
              ['DEMO_ONLY', 'Sadece Demo'],
            ] as const
          ).map(([modeKey, modeLabel]) => {
            const active = dataMode === modeKey;
            return (
              <button
                key={modeKey}
                type="button"
                aria-pressed={active}
                onClick={() => onDataModeChange(modeKey)}
                className={`min-h-0 rounded-lg px-2.5 py-1.5 text-xs font-semibold transition ${
                  active
                    ? modeKey === 'OFFICIAL_ONLY'
                      ? 'bg-emerald-600 text-white shadow-xs'
                      : 'bg-slate-800 text-slate-50 shadow-xs ring-1 ring-slate-600'
                    : 'text-slate-300 hover:text-white'
                }`}
              >
                {modeLabel}
              </button>
            );
          })}
        </div>
      </div>

      <search>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            onApplySearch();
          }}
          className="grid grid-cols-1 gap-3 md:grid-cols-12"
        >
          <div className="md:col-span-5">
            <label htmlFor="search-q" className="mb-1 block text-xs font-semibold text-slate-200">
              Kurum, Kadro veya Nitelik Ara
            </label>
            <div className="relative">
              <Search
                className="pointer-events-none absolute top-3.5 left-3 h-4 w-4 text-slate-400"
                aria-hidden="true"
              />
              <input
                id="search-q"
                name="q"
                type="search"
                autoCorrect="off"
                autoCapitalize="none"
                spellCheck={false}
                placeholder="Örn. Elektrik, Ankara, 4611, Bakanlık..."
                value={query}
                onChange={(e) => onQueryChange(e.target.value)}
                className="w-full rounded-lg border border-slate-600/90 bg-slate-950/85 pr-3 pl-9 text-sm text-slate-100 placeholder:text-slate-400"
              />
            </div>
          </div>

          <div className="md:col-span-3">
            <label htmlFor="filter-city" className="mb-1 block text-xs font-semibold text-slate-200">
              Şehir
            </label>
            <select
              id="filter-city"
              name="city"
              value={city}
              onChange={(e) => onCityChange(e.target.value)}
              className="w-full rounded-lg border border-slate-600/90 bg-slate-950/85 px-3 text-sm text-slate-100"
            >
              <option value="">Tüm Şehirler</option>
              {availableCities.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
          </div>

          <div className="md:col-span-3">
            <label htmlFor="filter-source" className="mb-1 block text-xs font-semibold text-slate-200">
              Resmî Kaynak
            </label>
            <select
              id="filter-source"
              name="source_code"
              value={sourceCode}
              onChange={(e) => onSourceChange(e.target.value)}
              className="w-full rounded-lg border border-slate-600/90 bg-slate-950/85 px-3 text-sm text-slate-100"
            >
              <option value="">Tüm Kaynaklar</option>
              {sources.map((s) => (
                <option key={s.code} value={s.code}>
                  {s.name}
                </option>
              ))}
            </select>
          </div>

          <div className="flex items-end md:col-span-1">
            <button
              type="submit"
              className="w-full rounded-lg bg-indigo-600 px-3 py-2 text-sm font-semibold text-white hover:bg-indigo-500"
            >
              Ara
            </button>
          </div>

          <fieldset className="flex flex-wrap items-center gap-5 pt-1 md:col-span-12">
            <legend className="visually-hidden">Takvim görünürlük seçeneği</legend>
            <label className="flex cursor-pointer items-center gap-2 text-xs font-medium text-slate-300">
              <input
                type="checkbox"
                name="include_expired"
                checked={includeExpired}
                onChange={(e) => onIncludeExpiredChange(e.target.checked)}
                className="h-4 w-4 accent-indigo-500"
              />
              <span>Başvuru süresi dolmuş arşiv ilanlarını da listele</span>
            </label>
          </fieldset>
        </form>
      </search>
    </section>
  );
}
