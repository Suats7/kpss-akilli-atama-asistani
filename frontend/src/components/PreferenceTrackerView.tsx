import {
  ArrowDown,
  ArrowUp,
  BookmarkCheck,
  CalendarPlus,
  CloudUpload,
  ExternalLink,
  FileSpreadsheet,
  Save,
  Trash2,
} from 'lucide-react';
import { useState } from 'react';
import {
  buildIcsCalendar,
  buildPreferencesCsv,
  downloadTextFile,
} from '../lib/export';
import { getSafeOfficialHref } from '../lib/security';
import { calculateApplicationRemaining, formatTrDate } from '../lib/time';
import type {
  ChecklistState,
  MatchedPositionCard,
  TrackedApplicationItem,
  TrackedApplicationStatus,
} from '../types/kpss';

interface PreferenceTrackerViewProps {
  items: TrackedApplicationItem[];
  isAuthenticated: boolean;
  hasLocalGuestItems: boolean;
  syncingGuest: boolean;
  onUpdateItem: (
    id: string,
    patch: {
      status?: TrackedApplicationStatus;
      notes?: string;
      checklist_state?: Partial<ChecklistState>;
    },
  ) => void;
  onMoveRank: (id: string, direction: 'up' | 'down') => void;
  onRemoveItem: (id: string) => void;
  onInspectItem: (item: MatchedPositionCard) => void;
  onSyncGuestToAccount: () => void;
  onOpenAuth: () => void;
  onSwitchToDiscover: () => void;
}

const STATUS_OPTIONS: Array<{ value: TrackedApplicationStatus; label: string }> = [
  { value: 'PLANNED', label: 'Planlandı' },
  { value: 'PREPARING', label: 'Belge Hazırlanıyor' },
  { value: 'APPLIED', label: 'Başvuruldu' },
  { value: 'INTERVIEW', label: 'Mülakat / Sonuç Bekleniyor' },
  { value: 'RESULTED', label: 'Sonuçlandı' },
];

const CHECKLIST_LABELS: Array<{ key: keyof ChecklistState; label: string }> = [
  { key: 'kpss_sonuc', label: 'KPSS Puan Belgesi Hazır' },
  { key: 'diploma_mezuniyet', label: 'e-Devlet / Diploma Çıktısı' },
  { key: 'nitelik_sertifika', label: 'Sertifika / Ehliyet Teyidi' },
  { key: 'kimlik_beyan', label: 'Adli Sicil & Beyan Formu' },
  { key: 'resmi_portal_onay', label: 'Resmî Portal Başvuru Onayı' },
];

const STATUS_LABEL_MAP = Object.fromEntries(STATUS_OPTIONS.map((o) => [o.value, o.label]));

export function PreferenceTrackerView({
  items,
  isAuthenticated,
  hasLocalGuestItems,
  syncingGuest,
  onUpdateItem,
  onMoveRank,
  onRemoveItem,
  onInspectItem,
  onSyncGuestToAccount,
  onOpenAuth,
  onSwitchToDiscover,
}: PreferenceTrackerViewProps) {
  const [noteDrafts, setNoteDrafts] = useState<Record<string, string>>({});

  const handleExportIcs = () => {
    const ics = buildIcsCalendar(
      items.map((item) => ({
        id: item.id,
        priority_rank: item.priority_rank,
        position_title: item.position.position_title,
        institution_name: item.announcement.institution_name,
        city: item.position.city,
        score_type: item.position.score_type,
        status_label: STATUS_LABEL_MAP[item.status] ?? item.status,
        application_start: item.announcement.application_start,
        application_end: item.announcement.application_end,
        source_url: item.announcement.source_url,
      })),
    );
    downloadTextFile('kpss-tercih-takvimi.ics', ics, 'text/calendar;charset=utf-8');
  };

  const handleExportCsv = () => {
    const csv = buildPreferencesCsv(
      items.map((item) => {
        const done = CHECKLIST_LABELS.filter((c) => item.checklist_state[c.key]).length;
        return {
          priority_rank: item.priority_rank,
          status_label: STATUS_LABEL_MAP[item.status] ?? item.status,
          institution_name: item.announcement.institution_name,
          position_title: item.position.position_title,
          city: item.position.city,
          score_type: item.position.score_type,
          min_kpss_score: item.position.min_kpss_score,
          eligibility_label:
            item.eligibility_status === 'ELIGIBLE'
              ? 'Uygun'
              : item.eligibility_status === 'CONDITIONAL_CHECK'
                ? 'Teyit Gerekli'
                : 'Karşılanmıyor',
          application_start: formatTrDate(item.announcement.application_start),
          application_end: formatTrDate(item.announcement.application_end),
          checklist_done: done,
          checklist_total: CHECKLIST_LABELS.length,
          notes: item.notes,
          source_url: item.announcement.source_url,
        };
      }),
    );
    downloadTextFile('kpss-tercih-listem.csv', csv, 'text/csv;charset=utf-8');
  };

  return (
    <section aria-labelledby="tracker-heading" className="space-y-4">
      <div className="glass-surface rounded-2xl border border-slate-700/80 p-5 shadow-xl shadow-slate-950/50">
        <div className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-800 pb-4">
          <div>
            <h2 id="tracker-heading" className="flex items-center gap-2 text-base font-bold text-slate-50 sm:text-lg">
              <BookmarkCheck className="h-5 w-5 text-emerald-400" aria-hidden="true" />
              <span>Tercih &amp; Başvuru Takip Panosu</span>
            </h2>
            <p className="mt-1 text-xs text-slate-300">
              ÖSYM düzenine paralel en fazla 30 kadroyu öncelik sırasına dizin, evrak hazırlığını
              işaretleyin ve son başvuru tarihlerini takviminize aktarın.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <div className="rounded-xl border border-slate-700 bg-slate-950/70 px-3 py-2 text-xs">
              <div className="flex items-center justify-between gap-3">
                <span className="font-semibold text-slate-300">Tercih Kapasitesi</span>
                <span className="font-bold text-slate-50">{items.length} / 30</span>
              </div>
              <progress max={30} value={items.length} className="mt-1.5 h-2 w-36" />
            </div>

            {items.length > 0 && (
              <>
                <button
                  type="button"
                  onClick={handleExportIcs}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-indigo-500/40 bg-indigo-500/15 px-3 py-2 text-xs font-semibold text-indigo-100 hover:bg-indigo-500/30"
                >
                  <CalendarPlus className="h-4 w-4" aria-hidden="true" />
                  <span>Takvime Aktar (.ics)</span>
                </button>
                <button
                  type="button"
                  onClick={handleExportCsv}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-slate-600 bg-slate-900 px-3 py-2 text-xs font-semibold text-slate-100 hover:bg-slate-800"
                >
                  <FileSpreadsheet className="h-4 w-4 text-emerald-400" aria-hidden="true" />
                  <span>Rapor İndir (.csv)</span>
                </button>
              </>
            )}
          </div>
        </div>

        {!isAuthenticated ? (
          <div className="mt-3 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-amber-500/35 bg-amber-950/40 px-4 py-3 text-xs text-amber-100">
            <span>
              Şu anda tercih listeniz tarayıcınızda yerel olarak saklanıyor. Tüm cihazlardan
              erişmek ve otomatik hatırlatma bildirimleri almak için hesabınıza giriş yapın.
            </span>
            <button
              type="button"
              onClick={onOpenAuth}
              className="rounded-lg bg-indigo-600 px-3 py-1.5 font-semibold text-white hover:bg-indigo-500"
            >
              Giriş Yap / Kayıt Ol
            </button>
          </div>
        ) : (
          hasLocalGuestItems && (
            <div className="mt-3 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-emerald-500/40 bg-emerald-950/45 px-4 py-3 text-xs text-emerald-100">
              <span>
                Oturum öncesinde tarayıcıda eklediğiniz tercih kayıtları bulundu. Hesabınıza
                kalıcı olarak aktarabilirsiniz.
              </span>
              <button
                type="button"
                disabled={syncingGuest}
                onClick={onSyncGuestToAccount}
                className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3 py-1.5 font-semibold text-white hover:bg-emerald-500 disabled:opacity-60"
              >
                <CloudUpload className="h-3.5 w-3.5" aria-hidden="true" />
                <span>{syncingGuest ? 'Aktarılıyor...' : 'Yerel Tercihleri Hesaba Aktar'}</span>
              </button>
            </div>
          )
        )}
      </div>

      {items.length === 0 ? (
        <div className="glass-surface rounded-2xl border border-slate-700/80 p-10 text-center">
          <p className="text-sm font-semibold text-slate-100">
            Henüz tercih listenize eklediğiniz bir kadro bulunmuyor.
          </p>
          <p className="mt-1 text-xs text-slate-300">
            İlan kartlarındaki &ldquo;Tercih Listem&rdquo; düğmesine basarak takip etmek istediğiniz
            kadroları buraya ekleyebilirsiniz.
          </p>
          <button
            type="button"
            onClick={onSwitchToDiscover}
            className="mt-4 inline-flex items-center rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-500"
          >
            İlanları Keşfetmeye Dön
          </button>
        </div>
      ) : (
        <div className="space-y-4">
          {items.map((item, idx) => {
            const doneCount = CHECKLIST_LABELS.filter((c) => item.checklist_state[c.key]).length;
            const deadline = calculateApplicationRemaining(
              item.announcement.application_start,
              item.announcement.application_end,
            );
            const currentNote = noteDrafts[item.id] ?? item.notes;
            const noteDirty = currentNote !== item.notes;

            return (
              <article
                key={item.id}
                className="glass-surface rounded-2xl border border-slate-700/80 p-5 shadow-lg shadow-slate-950/40"
              >
                <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-800 pb-3">
                  <div className="flex items-start gap-3">
                    <div className="flex flex-col items-center gap-1 rounded-xl border border-indigo-500/40 bg-indigo-500/15 px-2.5 py-2 text-indigo-100">
                      <span className="text-[10px] font-bold uppercase text-indigo-300">Sıra</span>
                      <span className="text-base font-extrabold">#{item.priority_rank}</span>
                      <div className="flex gap-1">
                        <button
                          type="button"
                          disabled={idx === 0}
                          onClick={() => onMoveRank(item.id, 'up')}
                          aria-label={`${item.position.position_title} sırasını yukarı taşı`}
                          className="min-h-7 rounded border border-slate-700 bg-slate-900 p-1 text-slate-300 hover:bg-slate-800 disabled:opacity-40"
                        >
                          <ArrowUp className="h-3.5 w-3.5" aria-hidden="true" />
                        </button>
                        <button
                          type="button"
                          disabled={idx === items.length - 1}
                          onClick={() => onMoveRank(item.id, 'down')}
                          aria-label={`${item.position.position_title} sırasını aşağı taşı`}
                          className="min-h-7 rounded border border-slate-700 bg-slate-900 p-1 text-slate-300 hover:bg-slate-800 disabled:opacity-40"
                        >
                          <ArrowDown className="h-3.5 w-3.5" aria-hidden="true" />
                        </button>
                      </div>
                    </div>

                    <div>
                      <p className="text-xs font-semibold text-indigo-300">
                        {item.announcement.institution_name} · {item.position.city}
                      </p>
                      <h3 className="mt-0.5 text-base font-bold text-slate-50">
                        {item.position.position_title}
                      </h3>
                      <p className="mt-1 text-xs text-slate-300">
                        KPSS {item.position.score_type}{' '}
                        {item.position.min_kpss_score !== null
                          ? `(Min ${item.position.min_kpss_score})`
                          : ''}{' '}
                        · Son Tarih: {formatTrDate(item.announcement.application_end)} ({deadline.label})
                      </p>
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    <label htmlFor={`tracker-status-${item.id}`} className="visually-hidden">
                      Başvuru durumu
                    </label>
                    <select
                      id={`tracker-status-${item.id}`}
                      value={item.status}
                      onChange={(e) =>
                        onUpdateItem(item.id, {
                          status: e.target.value as TrackedApplicationStatus,
                        })
                      }
                      className="rounded-xl border border-slate-700 bg-slate-950/90 px-3 py-1.5 text-xs font-semibold text-slate-100"
                    >
                      {STATUS_OPTIONS.map((opt) => (
                        <option key={opt.value} value={opt.value}>
                          {opt.label}
                        </option>
                      ))}
                    </select>
                  </div>
                </div>

                {/* Belge Kontrol Listesi & Kişisel Not */}
                <div className="mt-4 grid grid-cols-1 gap-4 lg:grid-cols-2">
                  <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-3.5">
                    <div className="mb-2 flex items-center justify-between text-xs">
                      <span className="font-bold text-slate-200">Evrak &amp; Başvuru Kontrol Listesi</span>
                      <span className="font-semibold text-emerald-300">{doneCount} / 5 Hazır</span>
                    </div>
                    <progress max={5} value={doneCount} className="mb-3 h-2 w-full" />
                    <div className="space-y-1.5">
                      {CHECKLIST_LABELS.map((entry) => (
                        <label
                          key={entry.key}
                          className="flex cursor-pointer items-center gap-2.5 text-xs text-slate-200"
                        >
                          <input
                            type="checkbox"
                            checked={Boolean(item.checklist_state[entry.key])}
                            onChange={(e) =>
                              onUpdateItem(item.id, {
                                checklist_state: {
                                  ...item.checklist_state,
                                  [entry.key]: e.target.checked,
                                },
                              })
                            }
                            className="h-4 w-4 rounded border-slate-600 bg-slate-900"
                          />
                          <span>{entry.label}</span>
                        </label>
                      ))}
                    </div>
                  </div>

                  <div className="flex flex-col justify-between rounded-xl border border-slate-800 bg-slate-950/60 p-3.5">
                    <div>
                      <label
                        htmlFor={`tracker-notes-${item.id}`}
                        className="mb-1.5 block text-xs font-bold text-slate-200"
                      >
                        Kişisel Tercih Notları
                      </label>
                      <textarea
                        id={`tracker-notes-${item.id}`}
                        rows={4}
                        value={currentNote}
                        onChange={(e) =>
                          setNoteDrafts((prev) => ({ ...prev, [item.id]: e.target.value }))
                        }
                        placeholder="Lojman, mülakat tarihi, taban puan beklentisi gibi kişisel notlar..."
                        className="w-full rounded-xl border border-slate-700 bg-slate-900/90 p-2.5 text-xs text-slate-100 placeholder:text-slate-500"
                      />
                    </div>
                    <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2">
                      <button
                        type="button"
                        disabled={!noteDirty}
                        onClick={() => onUpdateItem(item.id, { notes: currentNote })}
                        className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-500/40 bg-indigo-500/15 px-3 py-1.5 text-xs font-semibold text-indigo-100 hover:bg-indigo-500/30 disabled:opacity-40"
                      >
                        <Save className="h-3.5 w-3.5" aria-hidden="true" />
                        <span>Notu Kaydet</span>
                      </button>

                      <div className="flex flex-wrap items-center gap-2">
                        <a
                          href={getSafeOfficialHref(item.announcement.source_url)}
                          target="_blank"
                          rel="noopener noreferrer nofollow"
                          className="inline-flex items-center gap-1 rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-xs font-semibold text-slate-200 hover:bg-slate-800"
                        >
                          <span>Resmî Sayfa</span>
                          <ExternalLink className="h-3 w-3" aria-hidden="true" />
                        </a>
                        <button
                          type="button"
                          onClick={() =>
                            onInspectItem({
                              announcement: item.announcement,
                              position: item.position,
                              lifecycle_status: item.announcement.lifecycle_status,
                              eligibility_status:
                                (item.eligibility_status as MatchedPositionCard['eligibility_status']) ||
                                'CONDITIONAL_CHECK',
                              is_eligible: item.eligibility_status !== 'INELIGIBLE',
                              match_score: item.match_score ?? 75,
                              criteria: [],
                              ineligibility_reasons: [],
                              warnings: [],
                              placement_reference: null,
                            })
                          }
                          className="rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-xs font-semibold text-slate-200 hover:bg-slate-800"
                        >
                          Detay &amp; Analiz
                        </button>
                        <button
                          type="button"
                          onClick={() => onRemoveItem(item.id)}
                          aria-label={`${item.position.position_title} kaydını listeden çıkar`}
                          className="inline-flex items-center gap-1 rounded-lg border border-rose-500/40 bg-rose-950/50 px-2.5 py-1.5 text-xs font-semibold text-rose-200 hover:bg-rose-900/60"
                        >
                          <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                          <span>Çıkar</span>
                        </button>
                      </div>
                    </div>
                  </div>
                </div>
              </article>
            );
          })}
        </div>
      )}
    </section>
  );
}
