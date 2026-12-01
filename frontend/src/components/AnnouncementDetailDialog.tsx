import { CheckCircle2, ExternalLink, Info, Sparkles, X, XCircle } from 'lucide-react';
import { useEffect, useId, useRef, useState } from 'react';
import { apiClient, type CandidateProfilePayload } from '../lib/api';
import { attachDialogLightDismissFallback, getSafeOfficialHref } from '../lib/security';
import { formatTrDateTime } from '../lib/time';
import type { ExplanationResult, MatchedPositionCard } from '../types/kpss';

interface AnnouncementDetailDialogProps {
  item: MatchedPositionCard | null;
  profilePayload: CandidateProfilePayload;
  onClose: () => void;
}

export function AnnouncementDetailDialog({
  item,
  profilePayload,
  onClose,
}: AnnouncementDetailDialogProps) {
  const dialogRef = useRef<HTMLDialogElement | null>(null);
  const titleId = useId();
  const [explanation, setExplanation] = useState<ExplanationResult | null>(null);
  const [loadingAi, setLoadingAi] = useState(false);
  const [aiError, setAiError] = useState<string | null>(null);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;

    const cleanupFallback = attachDialogLightDismissFallback(dialog);
    const onDialogClose = () => {
      dialog.returnValue = '';
      onClose();
    };
    dialog.addEventListener('close', onDialogClose);

    if (item && !dialog.open) {
      setExplanation(null);
      setAiError(null);
      dialog.showModal();
    } else if (!item && dialog.open) {
      dialog.close();
    }

    return () => {
      cleanupFallback();
      dialog.removeEventListener('close', onDialogClose);
    };
  }, [item, onClose]);

  const handleRequestExplanation = async () => {
    if (!item) return;
    setLoadingAi(true);
    setAiError(null);
    try {
      const result = await apiClient.explainAnnouncement(item.announcement.id, {
        position_id: item.position.id,
        profile: profilePayload,
        use_ai: true,
      });
      setExplanation(result);
    } catch (err) {
      setAiError(err instanceof Error ? err.message : 'Açıklama oluşturulurken hata oluştu.');
    } finally {
      setLoadingAi(false);
    }
  };

  return (
    <dialog
      ref={dialogRef}
      {...({ closedby: 'any' } as Record<string, string>)}
      aria-labelledby={titleId}
      className="w-full rounded-2xl shadow-2xl"
    >
      {item && (
        <div className="glass-surface max-h-[88dvh] overflow-y-auto rounded-2xl border border-slate-700/80 p-5 text-slate-100 sm:p-6">
          <div className="flex items-start justify-between gap-4 border-b border-slate-800 pb-4">
            <div>
              <p className="text-xs font-bold uppercase tracking-wide text-indigo-300">
                {item.announcement.institution_name}
              </p>
              <h1 id={titleId} className="mt-1 text-xl font-bold text-slate-50">
                {item.position.position_title}
              </h1>
              <p className="mt-1 text-xs text-slate-300">
                Son resmî kontrol: {formatTrDateTime(item.announcement.last_checked_at)} ·{' '}
                {item.announcement.is_demo ? 'DEMO ÖRNEK İLAN' : 'Doğrulanmış Resmî Kayıt'}
              </p>
            </div>
            <button
              type="button"
              onClick={() => dialogRef.current?.close()}
              aria-label="Detay penceresini kapat"
              className="inline-flex h-10 w-10 items-center justify-center rounded-lg border border-slate-700 bg-slate-900 text-slate-300 hover:bg-slate-800 hover:text-white"
            >
              <X className="h-5 w-5" aria-hidden="true" />
            </button>
          </div>

          {/* 8 Kriterlik Karşılaştırma Tablosu */}
          <section className="mt-5">
            <h2 className="mb-3 text-sm font-bold text-slate-100">
              8 Kriterli Başvuru Şartı Karşılaştırması
            </h2>
            <div className="overflow-x-auto rounded-xl border border-slate-700/80 bg-slate-950/60">
              <table className="w-full border-collapse text-left text-xs sm:text-sm">
                <thead className="bg-slate-900/90 text-xs font-semibold uppercase text-slate-300">
                  <tr>
                    <th className="px-3 py-2.5">Kriter</th>
                    <th className="px-3 py-2.5">Profiliniz</th>
                    <th className="px-3 py-2.5">İlan Şartı</th>
                    <th className="px-3 py-2.5">Sonuç</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800">
                  {item.criteria.map((c) => (
                    <tr key={c.key} className="align-top">
                      <td className="px-3 py-2.5 font-semibold text-slate-100">{c.label}</td>
                      <td className="px-3 py-2.5 text-slate-200">{c.candidate_value}</td>
                      <td className="px-3 py-2.5 text-slate-200">{c.required_value}</td>
                      <td className="px-3 py-2.5">
                        <div className="flex items-start gap-1.5">
                          {c.status === 'PASS' ? (
                            <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-400" aria-hidden="true" />
                          ) : c.status === 'FAIL' ? (
                            <XCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-400" aria-hidden="true" />
                          ) : (
                            <Info className="mt-0.5 h-4 w-4 shrink-0 text-amber-300" aria-hidden="true" />
                          )}
                          <span className="text-xs text-slate-200">{c.explanation}</span>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          {/* Orijinal Resmî İlan Metni */}
          <section className="mt-5 rounded-xl border border-slate-700/80 bg-slate-950/60 p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-sm font-bold text-slate-100">Orijinal İlan Şartları Özeti</h2>
              <a
                href={getSafeOfficialHref(item.announcement.source_url)}
                target="_blank"
                rel="noopener noreferrer nofollow"
                className="inline-flex items-center gap-1 text-xs font-semibold text-indigo-300 hover:text-indigo-200 hover:underline"
              >
                <span>Resmî Sayfada Doğrula</span>
                <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
              </a>
            </div>
            <p className="mt-2 max-h-60 overflow-y-auto whitespace-pre-line rounded-lg border border-slate-800 bg-slate-900/80 p-3 text-xs leading-relaxed text-slate-200 sm:text-sm">
              {item.announcement.official_conditions_text}
            </p>
          </section>

          {/* AI / Deterministik Doğal Dil Açıklaması */}
          <section className="mt-5 rounded-xl border border-indigo-500/35 bg-indigo-950/40 p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="flex items-center gap-1.5 text-sm font-bold text-indigo-100">
                <Sparkles className="h-4 w-4 text-indigo-300" aria-hidden="true" />
                <span>Akıllı Şart Açıklaması &amp; Kontrol Listesi</span>
              </h2>
              <button
                type="button"
                disabled={loadingAi}
                onClick={handleRequestExplanation}
                className="rounded-lg bg-indigo-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-indigo-500 disabled:opacity-60"
              >
                {loadingAi ? 'Hazırlanıyor...' : 'Şartları Sadeleştir & Açıkla'}
              </button>
            </div>

            {aiError && <p className="mt-2 text-xs font-medium text-rose-300">{aiError}</p>}

            {explanation && (
              <div className="mt-3 space-y-3 text-xs text-slate-200 sm:text-sm">
                <p className="font-medium text-slate-50">{explanation.summary_tr}</p>
                <p className="rounded-lg border border-indigo-500/30 bg-slate-950/70 p-3 text-slate-100">
                  {explanation.eligibility_summary_tr}
                </p>
                <div>
                  <p className="font-semibold text-slate-100">Başvuru Öncesi Kontrol Listesi:</p>
                  <ul className="mt-1 list-disc space-y-1 pl-5">
                    {explanation.checklist_highlights.map((h) => (
                      <li key={h}>{h}</li>
                    ))}
                  </ul>
                </div>
                {explanation.warning_notes.length > 0 && (
                  <div className="rounded-lg border border-amber-500/35 bg-amber-950/45 p-3 text-xs text-amber-100">
                    <p className="font-semibold text-amber-200">Uyarılar:</p>
                    <ul className="mt-1 list-disc space-y-0.5 pl-4">
                      {explanation.warning_notes.map((w) => (
                        <li key={w}>{w}</li>
                      ))}
                    </ul>
                  </div>
                )}
                <p className="text-[11px] text-slate-400">
                  Motor: {explanation.provider} · {explanation.disclaimer}
                </p>
              </div>
            )}
          </section>
        </div>
      )}
    </dialog>
  );
}
