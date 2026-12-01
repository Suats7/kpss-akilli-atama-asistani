import {
  Activity,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  FileSpreadsheet,
  Globe,
  RefreshCw,
  ShieldCheck,
} from 'lucide-react';
import { type FormEvent, useId, useState } from 'react';
import { apiClient } from '../lib/api';
import { getSafeOfficialHref } from '../lib/security';
import { formatTrDateTime } from '../lib/time';
import type {
  CollectorRunItem,
  OfficialSource,
  SystemMetrics,
  SystemReadiness,
  User,
} from '../types/kpss';

interface SourcesStatusBarProps {
  sources: OfficialSource[];
  user: User | null;
  syncing: boolean;
  syncMessage: string | null;
  onSync: () => void;
  onSyncPrimary: () => void;
  runs?: CollectorRunItem[];
  loadingRuns?: boolean;
  onRefreshRuns?: () => void;
  readiness?: SystemReadiness | null;
  metrics?: SystemMetrics | null;
  onImportedGuide?: () => void;
}

const PRIMARY_ORDER = ['kariyer_kapisi', 'resmi_gazete', 'osym'];

export function SourcesStatusBar({
  sources,
  user,
  syncing,
  syncMessage,
  onSync,
  onSyncPrimary,
  runs = [],
  loadingRuns = false,
  onRefreshRuns,
  readiness = null,
  metrics = null,
  onImportedGuide,
}: SourcesStatusBarProps) {
  const isAdmin = user?.role === 'ADMIN';
  const [runsOpen, setRunsOpen] = useState(false);
  const [guideTitle, setGuideTitle] = useState('ÖSYM KPSS Merkezi Yerleştirme Kılavuzu');
  const [guidePeriod, setGuidePeriod] = useState('KPSS 2026/1');
  const [guideUrl, setGuideUrl] = useState('https://www.osym.gov.tr/TR,8797/duyurular.html');
  const [appStart, setAppStart] = useState('2026-12-01T09:00');
  const [appEnd, setAppEnd] = useState('2026-12-20T23:59');
  const [guideTableText, setGuideTableText] = useState('');
  const [importingGuide, setImportingGuide] = useState(false);
  const [importFeedback, setImportFeedback] = useState<string | null>(null);
  const [importError, setImportError] = useState<string | null>(null);
  const runsCaptionId = useId();

  const primarySources = PRIMARY_ORDER.map((code) => sources.find((s) => s.code === code)).filter(
    (s): s is OfficialSource => Boolean(s),
  );
  const secondarySources = sources.filter((s) => !PRIMARY_ORDER.includes(s.code));

  const handleToggleRuns = () => {
    const next = !runsOpen;
    setRunsOpen(next);
    if (next && onRefreshRuns) {
      onRefreshRuns();
    }
  };

  const handleImportSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setImportingGuide(true);
    setImportFeedback(null);
    setImportError(null);
    try {
      const startIso = new Date(appStart).toISOString();
      const endIso = new Date(appEnd).toISOString();
      const res = await apiClient.importOsymGuideOfficial({
        guide_title: guideTitle.trim(),
        guide_period: guidePeriod.trim(),
        official_source_url: guideUrl.trim(),
        application_start: startIso,
        application_end: endIso,
        table_text: guideTableText,
      });
      setImportFeedback(
        res.already_exists
          ? 'Bu ÖSYM kılavuzu zaten sistemde doğrulanmış olarak kayıtlı.'
          : `${res.imported_positions} resmî ÖSYM kadrosu başarıyla içe aktarıldı.`,
      );
      if (onImportedGuide) {
        onImportedGuide();
      }
    } catch (err) {
      setImportError(err instanceof Error ? err.message : 'ÖSYM kılavuzu içe aktarılamadı.');
    } finally {
      setImportingGuide(false);
    }
  };

  return (
    <section
      aria-labelledby="sources-status-heading"
      className="glass-surface mt-8 rounded-2xl border border-slate-700/80 p-5 shadow-xl shadow-slate-950/50"
    >
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 pb-4">
        <div>
          <h2 id="sources-status-heading" className="flex items-center gap-2 text-sm font-bold text-slate-50">
            <Globe className="h-4 w-4 text-indigo-400" aria-hidden="true" />
            <span>3 Ana Resmî Merkez &amp; Kamu Kaynak Takibi ({sources.length})</span>
          </h2>
          <p className="mt-0.5 text-xs text-slate-300">
            SBB Kamu İlan, Resmî Gazete ve ÖSYM üzerinden canlı veri ve PDF şartları çekilir;
            ulaşılamayan kaynaklar için sahte ilan üretilmez.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            disabled={syncing}
            onClick={onSyncPrimary}
            className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-2 text-xs font-semibold text-white shadow-sm shadow-indigo-950/60 hover:bg-indigo-500 disabled:opacity-60"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${syncing ? 'animate-spin' : ''}`} aria-hidden="true" />
            <span>{syncing ? '3 Merkez Taranıyor...' : '3 Ana Merkezi Canlı Tara'}</span>
          </button>

          {isAdmin && (
            <button
              type="button"
              disabled={syncing}
              onClick={onSync}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-600 bg-slate-900 px-3 py-2 text-xs font-semibold text-slate-100 hover:bg-slate-800 disabled:opacity-60"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${syncing ? 'animate-spin' : ''}`} aria-hidden="true" />
              <span>Tüm Kaynakları Tara</span>
            </button>
          )}

          {onRefreshRuns && (
            <button
              type="button"
              aria-expanded={runsOpen}
              onClick={handleToggleRuns}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-600 bg-slate-900 px-3 py-2 text-xs font-semibold text-slate-200 hover:bg-slate-800"
            >
              <Activity className="h-3.5 w-3.5 text-emerald-400" aria-hidden="true" />
              <span>Tarama Telemetrisi</span>
              {runsOpen ? (
                <ChevronUp className="h-3.5 w-3.5" aria-hidden="true" />
              ) : (
                <ChevronDown className="h-3.5 w-3.5" aria-hidden="true" />
              )}
            </button>
          )}
        </div>
      </div>

      {syncMessage && (
        <p
          role="status"
          className="mt-3 rounded-lg border border-indigo-500/35 bg-indigo-950/50 px-3 py-2 text-xs font-medium text-indigo-100"
        >
          {syncMessage}
        </p>
      )}

      {/* 3 Ana Merkez */}
      <div className="mt-4 grid grid-cols-1 gap-3 md:grid-cols-3">
        {primarySources.map((src) => (
          <div
            key={src.code}
            className="rounded-xl border border-indigo-500/35 bg-indigo-950/35 p-3.5 text-xs"
          >
            <div className="flex items-start justify-between gap-2">
              <div className="flex items-center gap-1.5">
                <ShieldCheck className="h-4 w-4 shrink-0 text-emerald-400" aria-hidden="true" />
                <a
                  href={getSafeOfficialHref(src.base_url)}
                  target="_blank"
                  rel="noopener noreferrer nofollow"
                  className="font-bold text-slate-50 hover:text-indigo-300 hover:underline"
                >
                  {src.name}
                </a>
              </div>
              <span
                className={`inline-flex shrink-0 items-center gap-1 rounded px-2 py-0.5 text-[10px] font-bold ${
                  src.last_status === 'SUCCESS'
                    ? 'bg-emerald-500/20 text-emerald-200 ring-1 ring-emerald-500/40'
                    : src.last_status === 'FAILED'
                      ? 'bg-rose-500/20 text-rose-200 ring-1 ring-rose-500/40'
                      : 'bg-slate-800 text-slate-300 ring-1 ring-slate-700'
                }`}
              >
                {src.last_status === 'SUCCESS' && (
                  <CheckCircle2 className="h-3 w-3 text-emerald-400" aria-hidden="true" />
                )}
                {src.last_status}
              </span>
            </div>
            <p className="mt-1.5 text-[11px] text-slate-300">
              Son kontrol: {formatTrDateTime(src.last_checked_at)}
            </p>
            {src.last_error && (
              <p className="mt-1 line-clamp-2 text-[11px] text-rose-300" title={src.last_error}>
                Not: {src.last_error}
              </p>
            )}
          </div>
        ))}
      </div>

      {/* İkincil Kaynaklar */}
      {secondarySources.length > 0 && (
        <div className="mt-4 grid grid-cols-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-4">
          {secondarySources.map((src) => (
            <div
              key={src.code}
              className="rounded-xl border border-slate-800 bg-slate-950/60 p-3 text-xs"
            >
              <div className="flex items-center justify-between gap-2">
                <a
                  href={getSafeOfficialHref(src.base_url)}
                  target="_blank"
                  rel="noopener noreferrer nofollow"
                  className="font-semibold text-slate-200 hover:text-indigo-300 hover:underline"
                >
                  {src.name}
                </a>
                <span
                  className={`shrink-0 rounded px-1.5 py-0.5 text-[10px] font-bold ${
                    src.last_status === 'SUCCESS'
                      ? 'bg-emerald-500/20 text-emerald-200 ring-1 ring-emerald-500/40'
                      : src.last_status === 'FAILED'
                        ? 'bg-rose-500/20 text-rose-200 ring-1 ring-rose-500/40'
                        : 'bg-slate-800 text-slate-300 ring-1 ring-slate-700'
                  }`}
                >
                  {src.last_status}
                </span>
              </div>
              <p className="mt-1 text-[11px] text-slate-400">
                Son kontrol: {formatTrDateTime(src.last_checked_at)}
              </p>
            </div>
          ))}
        </div>
      )}

      {/* Tarama Telemetrisi & Canlı Sistem Durumu */}
      {runsOpen && (
        <div className="mt-4 space-y-4 border-t border-slate-800 pt-4">
          {(readiness || metrics) && (
            <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-3.5 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-bold text-slate-100">Canlı Sistem Hazırlık &amp; Altyapı Durumu</span>
                {metrics && (
                  <span className="text-[11px] text-slate-300">
                    Doğrulanmış: <strong>{metrics.verified_announcements}</strong> · Demo:{' '}
                    <strong>{metrics.demo_announcements}</strong> · Kadro:{' '}
                    <strong>{metrics.total_positions}</strong> · Takip:{' '}
                    <strong>{metrics.tracked_applications}</strong>
                  </span>
                )}
              </div>
              {readiness && (
                <div className="mt-2.5 flex flex-wrap gap-2 text-[11px]">
                  <span
                    className={`rounded-md px-2 py-0.5 font-semibold ring-1 ${
                      readiness.db_ok
                        ? 'bg-emerald-500/15 text-emerald-200 ring-emerald-500/40'
                        : 'bg-rose-500/15 text-rose-200 ring-rose-500/40'
                    }`}
                  >
                    {readiness.db_ok ? 'DB: Hazır' : 'DB: Hata'}
                  </span>
                  <span
                    className={`rounded-md px-2 py-0.5 font-semibold ring-1 ${
                      readiness.schema_ready
                        ? 'bg-emerald-500/15 text-emerald-200 ring-emerald-500/40'
                        : 'bg-amber-500/15 text-amber-200 ring-amber-500/40'
                    }`}
                  >
                    {readiness.schema_ready ? 'Şema: Hazır' : 'Şema: Eksik'}
                  </span>
                  <span className="rounded-md bg-slate-800 px-2 py-0.5 font-semibold text-slate-200 ring-1 ring-slate-700">
                    {readiness.redis_configured ? 'Redis: Aktif' : 'Rate Limit: Bellek İçi'}
                  </span>
                  <span className="rounded-md bg-slate-800 px-2 py-0.5 font-semibold text-slate-200 ring-1 ring-slate-700">
                    {readiness.smtp_configured ? 'SMTP: Hazır' : 'SMTP: Pasif'}
                  </span>
                  <span className="rounded-md bg-slate-800 px-2 py-0.5 font-semibold text-slate-200 ring-1 ring-slate-700">
                    {readiness.telegram_configured ? 'Telegram: Hazır' : 'Telegram: Pasif'}
                  </span>
                  <span className="rounded-md bg-slate-800 px-2 py-0.5 font-semibold text-slate-200 ring-1 ring-slate-700">
                    {readiness.gemini_configured ? 'Gemini 4: Aktif' : 'AI: Deterministik Yedek'}
                  </span>
                </div>
              )}
            </div>
          )}

          {isAdmin && (
            <details className="rounded-xl border border-indigo-500/35 bg-indigo-950/25 p-3.5 text-xs">
              <summary className="flex cursor-pointer items-center gap-2 font-bold text-indigo-200">
                <FileSpreadsheet className="h-4 w-4 text-emerald-400" aria-hidden="true" />
                <span>Yönetici: Resmî ÖSYM Kılavuzu İçe Aktar</span>
              </summary>
              <form onSubmit={handleImportSubmit} className="mt-3 space-y-3">
                <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-3">
                  <div>
                    <label htmlFor="admin-guide-title" className="mb-1 block font-semibold text-slate-300">
                      Kılavuz Başlığı
                    </label>
                    <input
                      id="admin-guide-title"
                      type="text"
                      required
                      value={guideTitle}
                      onChange={(e) => setGuideTitle(e.target.value)}
                      className="w-full rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-slate-100"
                    />
                  </div>
                  <div>
                    <label htmlFor="admin-guide-period" className="mb-1 block font-semibold text-slate-300">
                      Dönem
                    </label>
                    <input
                      id="admin-guide-period"
                      type="text"
                      required
                      value={guidePeriod}
                      onChange={(e) => setGuidePeriod(e.target.value)}
                      className="w-full rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-slate-100"
                    />
                  </div>
                  <div>
                    <label htmlFor="admin-guide-url" className="mb-1 block font-semibold text-slate-300">
                      Resmî ÖSYM URL (.gov.tr HTTPS)
                    </label>
                    <input
                      id="admin-guide-url"
                      type="url"
                      required
                      value={guideUrl}
                      onChange={(e) => setGuideUrl(e.target.value)}
                      className="w-full rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-slate-100"
                    />
                  </div>
                </div>

                <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
                  <div>
                    <label htmlFor="admin-guide-start" className="mb-1 block font-semibold text-slate-300">
                      Başvuru Başlangıcı
                    </label>
                    <input
                      id="admin-guide-start"
                      type="datetime-local"
                      required
                      value={appStart}
                      onChange={(e) => setAppStart(e.target.value)}
                      className="w-full rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-slate-100"
                    />
                  </div>
                  <div>
                    <label htmlFor="admin-guide-end" className="mb-1 block font-semibold text-slate-300">
                      Başvuru Bitişi
                    </label>
                    <input
                      id="admin-guide-end"
                      type="datetime-local"
                      required
                      value={appEnd}
                      onChange={(e) => setAppEnd(e.target.value)}
                      className="w-full rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-slate-100"
                    />
                  </div>
                </div>

                <div>
                  <label htmlFor="admin-guide-text" className="mb-1 block font-semibold text-slate-300">
                    Kılavuz CSV / TSV İçeriği
                  </label>
                  <textarea
                    id="admin-guide-text"
                    rows={4}
                    required
                    value={guideTableText}
                    onChange={(e) => setGuideTableText(e.target.value)}
                    placeholder="Kadro Kodu;Kurum Adı;Kadro Unvanı;Şehir;Kontenjan;Öğrenim Düzeyi;Puan Türü;Nitelik Kodları;Taban Puan"
                    className="w-full rounded-lg border border-slate-700 bg-slate-900 p-2.5 font-mono text-xs text-slate-100"
                  />
                </div>

                <button
                  type="submit"
                  disabled={importingGuide}
                  className="rounded-lg bg-emerald-600 px-4 py-2 font-semibold text-white hover:bg-emerald-500 disabled:opacity-60"
                >
                  {importingGuide ? 'İçe Aktarılıyor...' : 'Resmî Kılavuzu Yayınla'}
                </button>
                {importFeedback && (
                  <p role="status" className="text-emerald-300">{importFeedback}</p>
                )}
                {importError && (
                  <p role="alert" className="text-rose-300">{importError}</p>
                )}
              </form>
            </details>
          )}

          <div>
            <div className="mb-2 flex items-center justify-between">
              <h3 className="text-xs font-bold text-slate-200">
                Son Toplayıcı Çalıştırma Kayıtları ({runs.length})
              </h3>
              {onRefreshRuns && (
                <button
                  type="button"
                  disabled={loadingRuns}
                  onClick={onRefreshRuns}
                  className="min-h-8 rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1 text-[11px] font-semibold text-slate-200 hover:bg-slate-800 disabled:opacity-50"
                >
                  {loadingRuns ? 'Yükleniyor...' : 'Geçmişi Yenile'}
                </button>
              )}
            </div>

            {loadingRuns && runs.length === 0 ? (
              <p className="py-4 text-center text-xs text-slate-400">Tarama geçmişi yükleniyor...</p>
            ) : runs.length === 0 ? (
              <p className="py-4 text-center text-xs text-slate-400">
                Henüz kayıtlı tarama çalıştırması bulunmuyor.
              </p>
            ) : (
              <div
                tabIndex={0}
                role="region"
                aria-labelledby={runsCaptionId}
                className="table-wrapper rounded-xl border border-slate-800 bg-slate-950/60"
              >
                <table className="responsive-table text-left text-xs text-slate-200">
                  <caption id={runsCaptionId} className="visually-hidden">
                    Resmî kaynak toplayıcılarının son çalışma süreleri ve bulguları
                  </caption>
                  <thead>
                    <tr className="border-b border-slate-800 text-slate-300">
                      <th scope="col" className="px-3 py-2 font-semibold">Kaynak</th>
                      <th scope="col" className="px-3 py-2 font-semibold">Başlangıç</th>
                      <th scope="col" className="px-3 py-2 font-semibold">Süre</th>
                      <th scope="col" className="px-3 py-2 font-semibold">Durum</th>
                      <th scope="col" className="px-3 py-2 font-semibold">Çekilen / Yeni / Güncel</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800">
                    {runs.map((run) => (
                      <tr key={run.id}>
                        <th scope="row" className="px-3 py-2 font-semibold text-slate-100">
                          {run.source_name}
                        </th>
                        <td data-label="Başlangıç" className="px-3 py-2 text-slate-300">
                          {formatTrDateTime(run.started_at)}
                        </td>
                        <td data-label="Süre" className="px-3 py-2 text-slate-300">
                          {run.duration_ms !== null ? `${run.duration_ms} ms` : '—'}
                        </td>
                        <td data-label="Durum" className="px-3 py-2">
                          <span
                            className={`rounded px-2 py-0.5 text-[10px] font-bold ${
                              run.status === 'SUCCESS'
                                ? 'bg-emerald-500/20 text-emerald-200'
                                : run.status === 'FAILED'
                                  ? 'bg-rose-500/20 text-rose-200'
                                  : 'bg-slate-800 text-slate-300'
                            }`}
                          >
                            {run.status}
                          </span>
                        </td>
                        <td data-label="Sayılar" className="px-3 py-2 text-slate-300">
                          {run.fetched_count} / +{run.new_count} / {run.updated_count}
                          {run.error_message && (
                            <span className="ml-2 text-rose-300">({run.error_message})</span>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      )}
    </section>
  );
}
