import { BookOpenCheck, Check, Plus, Search } from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import { apiClient } from '../lib/api';
import type { QualificationCodeItem } from '../types/kpss';

interface QualificationGuideViewProps {
  initialQuery?: string;
  candidateCodes: string[];
  onAddCodeToProfile: (code: string) => void;
}

const LEVEL_LABELS: Record<string, string> = {
  ORTAOGRETIM: 'Ortaöğretim',
  ONLISANS: 'Ön Lisans',
  LISANS: 'Lisans',
  TUMU: 'Ortak / Özel',
};

export function QualificationGuideView({
  initialQuery = '',
  candidateCodes,
  onAddCodeToProfile,
}: QualificationGuideViewProps) {
  const [query, setQuery] = useState(initialQuery);
  const [educationLevel, setEducationLevel] = useState('');
  const [category, setCategory] = useState('');
  const [items, setItems] = useState<QualificationCodeItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (initialQuery) {
      setQuery(initialQuery);
    }
  }, [initialQuery]);

  const fetchCodes = useCallback(async (qText: string, lvl: string, cat: string) => {
    setLoading(true);
    setError(null);
    try {
      const res = await apiClient.getQualificationCodes({
        q: qText.trim() || undefined,
        education_level: lvl || undefined,
        category: cat || undefined,
      });
      setItems(res.items);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Nitelik kodları yüklenemedi.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void fetchCodes(query, educationLevel, category);
  }, [category, educationLevel, fetchCodes, query]);

  return (
    <section
      aria-labelledby="qual-guide-heading"
      className="space-y-4"
    >
      <div className="glass-surface rounded-2xl border border-slate-700/80 p-5 shadow-xl shadow-slate-950/50">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 pb-4">
          <div>
            <h2 id="qual-guide-heading" className="flex items-center gap-2 text-base font-bold text-slate-50 sm:text-lg">
              <BookOpenCheck className="h-5 w-5 text-indigo-400" aria-hidden="true" />
              <span>ÖSYM Nitelik Kodu Sözlüğü &amp; Aktif İlan Kullanımı</span>
            </h2>
            <p className="mt-1 text-xs text-slate-300">
              Mezuniyet ve özel sertifika/ehliyet nitelik kodlarını arayın, sistemdeki aktif kadrolarda
              kaç kez istendiğini görün ve profilinize tek tıkla ekleyin.
            </p>
          </div>
          <span className="rounded-full border border-indigo-500/40 bg-indigo-500/15 px-3 py-1 text-xs font-semibold text-indigo-200">
            {items.length} Nitelik Kodu Listeleniyor
          </span>
        </div>

        <div className="mt-4 grid grid-cols-1 gap-3 md:grid-cols-4">
          <div className="md:col-span-2">
            <label htmlFor="qual-code-search" className="mb-1 block text-xs font-semibold text-slate-300">
              Kod, Bölüm veya Açıklama Ara
            </label>
            <div className="relative">
              <Search className="pointer-events-none absolute top-3.5 left-3 h-4 w-4 text-slate-400" aria-hidden="true" />
              <input
                id="qual-code-search"
                type="search"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Örn: 4611, 6225, Elektrik, Bilgisayar..."
                className="w-full rounded-xl border border-slate-700 bg-slate-950/80 py-2 pr-3 pl-9 text-sm text-slate-100 placeholder:text-slate-500"
              />
            </div>
          </div>

          <div>
            <label htmlFor="qual-level-filter" className="mb-1 block text-xs font-semibold text-slate-300">
              Öğrenim Düzeyi
            </label>
            <select
              id="qual-level-filter"
              value={educationLevel}
              onChange={(e) => setEducationLevel(e.target.value)}
              className="w-full rounded-xl border border-slate-700 bg-slate-950/80 px-3 py-2 text-sm text-slate-100"
            >
              <option value="">Tümü</option>
              <option value="LISANS">Lisans</option>
              <option value="ONLISANS">Ön Lisans</option>
              <option value="ORTAOGRETIM">Ortaöğretim</option>
            </select>
          </div>

          <div>
            <label htmlFor="qual-category-filter" className="mb-1 block text-xs font-semibold text-slate-300">
              Kategori
            </label>
            <select
              id="qual-category-filter"
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              className="w-full rounded-xl border border-slate-700 bg-slate-950/80 px-3 py-2 text-sm text-slate-100"
            >
              <option value="">Tümü</option>
              <option value="MEZUNIYET">Mezuniyet Kodu</option>
              <option value="OZEL">Özel Şart / Sertifika</option>
            </select>
          </div>
        </div>
      </div>

      {error && (
        <div role="alert" className="rounded-xl border border-rose-500/40 bg-rose-950/55 px-4 py-3 text-sm text-rose-100">
          {error}
        </div>
      )}

      {loading ? (
        <div className="glass-surface rounded-2xl border border-slate-700/80 p-8 text-center text-sm text-slate-300">
          ÖSYM nitelik kodları yükleniyor...
        </div>
      ) : items.length === 0 ? (
        <div className="glass-surface rounded-2xl border border-slate-700/80 p-8 text-center text-sm text-slate-300">
          Arama kriterlerinize uygun nitelik kodu bulunamadı.
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
          {items.map((item) => {
            const hasCode = candidateCodes.includes(item.code);
            return (
              <article
                key={item.code}
                className="glass-surface flex flex-col justify-between rounded-2xl border border-slate-700/80 p-4 shadow-md shadow-slate-950/40"
              >
                <div>
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="rounded-lg bg-indigo-500/20 px-2.5 py-1 text-sm font-extrabold text-indigo-200 ring-1 ring-indigo-500/40">
                      {item.code}
                    </span>
                    <div className="flex items-center gap-1.5">
                      <span className="rounded-md border border-slate-700 bg-slate-950/80 px-2 py-0.5 text-[11px] font-medium text-slate-300">
                        {LEVEL_LABELS[item.education_level] || item.education_level}
                      </span>
                      <span
                        className={`rounded-md px-2 py-0.5 text-[11px] font-bold ring-1 ${
                          item.active_position_count > 0
                            ? 'bg-emerald-500/15 text-emerald-200 ring-emerald-500/40'
                            : 'bg-slate-800 text-slate-400 ring-slate-700'
                        }`}
                      >
                        {item.active_position_count} aktif kadro
                      </span>
                    </div>
                  </div>

                  <h3 className="mt-2.5 text-sm font-bold text-slate-50">{item.title}</h3>
                  <p className="mt-1 text-xs leading-relaxed text-slate-300">{item.description}</p>

                  {item.matched_departments.length > 0 && (
                    <div className="mt-2.5 flex flex-wrap gap-1">
                      {item.matched_departments.map((dept) => (
                        <span
                          key={dept}
                          className="rounded bg-slate-950/80 px-2 py-0.5 text-[11px] text-slate-300 ring-1 ring-slate-800"
                        >
                          {dept}
                        </span>
                      ))}
                    </div>
                  )}
                </div>

                <div className="mt-4 border-t border-slate-800 pt-3">
                  {hasCode ? (
                    <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-emerald-300">
                      <Check className="h-4 w-4" aria-hidden="true" />
                      <span>Profilinizde Mevcut</span>
                    </span>
                  ) : (
                    <button
                      type="button"
                      onClick={() => onAddCodeToProfile(item.code)}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-500/40 bg-indigo-500/15 px-3 py-1.5 text-xs font-semibold text-indigo-100 hover:bg-indigo-500/30"
                    >
                      <Plus className="h-3.5 w-3.5" aria-hidden="true" />
                      <span>Profilime Ekle</span>
                    </button>
                  )}
                </div>
              </article>
            );
          })}
        </div>
      )}
    </section>
  );
}
