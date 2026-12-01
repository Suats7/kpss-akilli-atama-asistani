import { ExternalLink, Scale, X } from 'lucide-react';
import { useEffect, useId, useRef } from 'react';
import { attachDialogLightDismissFallback, getSafeOfficialHref } from '../lib/security';
import { calculateApplicationRemaining, formatTrDate } from '../lib/time';
import type { MatchedPositionCard } from '../types/kpss';

interface ComparisonDialogProps {
  open: boolean;
  items: MatchedPositionCard[];
  onClose: () => void;
  onRemovePosition: (positionId: string) => void;
}

const ELIG_TEXT: Record<string, string> = {
  ELIGIBLE: 'Uygun',
  CONDITIONAL_CHECK: 'Teyit Gerekli',
  INELIGIBLE: 'Karşılanmıyor',
};

export function ComparisonDialog({
  open,
  items,
  onClose,
  onRemovePosition,
}: ComparisonDialogProps) {
  const dialogRef = useRef<HTMLDialogElement | null>(null);
  const titleId = useId();
  const captionId = useId();

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;

    const cleanupFallback = attachDialogLightDismissFallback(dialog);
    const onDialogClose = () => {
      dialog.returnValue = '';
      onClose();
    };
    dialog.addEventListener('close', onDialogClose);

    if (open && items.length >= 1 && !dialog.open) {
      dialog.showModal();
    } else if ((!open || items.length === 0) && dialog.open) {
      dialog.close();
    }

    return () => {
      cleanupFallback();
      dialog.removeEventListener('close', onDialogClose);
    };
  }, [open, items.length, onClose]);

  return (
    <dialog
      ref={dialogRef}
      {...({ closedby: 'any' } as Record<string, string>)}
      aria-labelledby={titleId}
      className="w-full rounded-2xl shadow-2xl"
    >
      {open && items.length > 0 && (
        <div className="glass-surface max-h-[88dvh] overflow-y-auto rounded-2xl border border-slate-700/80 p-5 text-slate-100 sm:p-6">
          <div className="mb-4 flex items-start justify-between gap-4 border-b border-slate-800 pb-4">
            <div>
              <h1 id={titleId} className="flex items-center gap-2 text-lg font-bold text-slate-50 sm:text-xl">
                <Scale className="h-5 w-5 text-indigo-400" aria-hidden="true" />
                <span>Yan Yana Kadro Karşılaştırma Matrisi ({items.length})</span>
              </h1>
              <p className="mt-1 text-xs text-slate-300">
                Seçtiğiniz kadroları şehir, kontenjan, taban puan, geçmiş referans ve 8 kriter üzerinden
                aynı anda inceleyin.
              </p>
            </div>
            <button
              type="button"
              onClick={() => dialogRef.current?.close()}
              aria-label="Kıyaslama penceresini kapat"
              className="rounded-lg border border-slate-700 bg-slate-900 p-2 text-slate-300 hover:bg-slate-800 hover:text-white"
            >
              <X className="h-5 w-5" aria-hidden="true" />
            </button>
          </div>

          <div
            tabIndex={0}
            role="region"
            aria-labelledby={captionId}
            className="table-wrapper rounded-xl border border-slate-700/80 bg-slate-950/60"
          >
            <table className="responsive-table text-left text-xs text-slate-200">
              <caption id={captionId} className="visually-hidden">
                Seçilen kamu personeli kadrolarının yan yana karşılaştırma tablosu
              </caption>
              <thead>
                <tr className="border-b border-slate-700 text-slate-200">
                  <th scope="col" className="min-w-36 border-b border-slate-700 px-3 py-3 font-bold text-slate-300">
                    Kriter
                  </th>
                  {items.map((card) => (
                    <th
                      key={card.position.id}
                      scope="col"
                      className="min-w-48 border-b border-slate-700 px-3 py-3 align-top"
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div>
                          <span className="block text-[11px] font-semibold text-indigo-300">
                            {card.announcement.institution_name}
                          </span>
                          <span className="mt-0.5 block font-bold text-slate-50">
                            {card.position.position_title}
                          </span>
                        </div>
                        <button
                          type="button"
                          onClick={() => onRemovePosition(card.position.id)}
                          aria-label={`${card.position.position_title} kadrosunu kıyaslamadan çıkar`}
                          className="min-h-7 rounded border border-slate-700 bg-slate-900 p-1 text-slate-300 hover:bg-slate-800"
                        >
                          <X className="h-3.5 w-3.5" aria-hidden="true" />
                        </button>
                      </div>
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800">
                <tr>
                  <th scope="row" className="px-3 py-2.5 font-semibold text-slate-300">
                    Doğrulama &amp; Durum
                  </th>
                  {items.map((card) => (
                    <td
                      key={card.position.id}
                      data-label={`${card.position.position_title} — Durum`}
                      className="px-3 py-2.5"
                    >
                      <span
                        className={`inline-block rounded-full px-2.5 py-0.5 font-bold ${
                          card.eligibility_status === 'ELIGIBLE'
                            ? 'bg-emerald-500/20 text-emerald-200'
                            : card.eligibility_status === 'CONDITIONAL_CHECK'
                              ? 'bg-amber-500/20 text-amber-200'
                              : 'bg-rose-500/20 text-rose-200'
                        }`}
                      >
                        {ELIG_TEXT[card.eligibility_status] || card.eligibility_status}
                      </span>
                      <span className="mt-1 block text-[11px] text-slate-400">
                        {card.announcement.is_demo ? 'DEMO ÖRNEK İLAN' : 'RESMÎ KAYNAK'} ·{' '}
                        {card.announcement.source_name}
                      </span>
                    </td>
                  ))}
                </tr>

                <tr>
                  <th scope="row" className="px-3 py-2.5 font-semibold text-slate-300">
                    Şehir &amp; Kontenjan
                  </th>
                  {items.map((card) => (
                    <td
                      key={card.position.id}
                      data-label={`${card.position.position_title} — Şehir/Kontenjan`}
                      className="px-3 py-2.5"
                    >
                      <span className="font-semibold text-slate-100">{card.position.city}</span> ·{' '}
                      <span>{card.position.quota} Kişi</span>
                    </td>
                  ))}
                </tr>

                <tr>
                  <th scope="row" className="px-3 py-2.5 font-semibold text-slate-300">
                    KPSS Puanı &amp; Türü
                  </th>
                  {items.map((card) => (
                    <td
                      key={card.position.id}
                      data-label={`${card.position.position_title} — KPSS`}
                      className="px-3 py-2.5"
                    >
                      <span className="font-semibold text-slate-100">{card.position.score_type}</span> ·{' '}
                      {card.position.min_kpss_score !== null
                        ? `En az ${card.position.min_kpss_score.toFixed(2)}`
                        : 'Taban puan yok'}
                    </td>
                  ))}
                </tr>

                <tr>
                  <th scope="row" className="px-3 py-2.5 font-semibold text-slate-300">
                    Geçmiş Taban Farkı
                  </th>
                  {items.map((card) => (
                    <td
                      key={card.position.id}
                      data-label={`${card.position.position_title} — Referans Taban`}
                      className="px-3 py-2.5"
                    >
                      {card.placement_reference ? (
                        <div>
                          <span className="font-semibold text-slate-100">
                            {card.placement_reference.cutoff_score.toFixed(2)} (
                            {card.placement_reference.score_delta >= 0 ? '+' : ''}
                            {card.placement_reference.score_delta.toFixed(2)})
                          </span>
                          <span className="block text-[11px] text-slate-400">
                            {card.placement_reference.cutoff_period}
                          </span>
                        </div>
                      ) : (
                        <span className="text-slate-400">Referans taban kaydı yok</span>
                      )}
                    </td>
                  ))}
                </tr>

                <tr>
                  <th scope="row" className="px-3 py-2.5 font-semibold text-slate-300">
                    Başvuru Takvimi
                  </th>
                  {items.map((card) => {
                    const dl = calculateApplicationRemaining(
                      card.announcement.application_start,
                      card.announcement.application_end,
                    );
                    return (
                      <td
                        key={card.position.id}
                        data-label={`${card.position.position_title} — Takvim`}
                        className="px-3 py-2.5"
                      >
                        <span>
                          {formatTrDate(card.announcement.application_start)} –{' '}
                          {formatTrDate(card.announcement.application_end)}
                        </span>
                        <span className="mt-0.5 block font-semibold text-indigo-300">{dl.label}</span>
                      </td>
                    );
                  })}
                </tr>

                <tr>
                  <th scope="row" className="px-3 py-2.5 font-semibold text-slate-300">
                    Aday Uyum Skoru
                  </th>
                  {items.map((card) => (
                    <td
                      key={card.position.id}
                      data-label={`${card.position.position_title} — Uyum Skoru`}
                      className="px-3 py-2.5"
                    >
                      <div className="flex items-center gap-2">
                        <progress max={100} value={card.match_score} className="h-2 w-24" />
                        <span className="font-bold text-slate-100">{card.match_score}/100</span>
                      </div>
                    </td>
                  ))}
                </tr>

                <tr>
                  <th scope="row" className="px-3 py-2.5 font-semibold text-slate-300">
                    8 Kriter Özeti
                  </th>
                  {items.map((card) => {
                    const passCount = card.criteria.filter((c) => c.status === 'PASS').length;
                    const failCount = card.criteria.filter((c) => c.status === 'FAIL').length;
                    return (
                      <td
                        key={card.position.id}
                        data-label={`${card.position.position_title} — Kriterler`}
                        className="px-3 py-2.5"
                      >
                        <span className="font-semibold text-emerald-300">{passCount} Uygun</span>
                        {failCount > 0 && (
                          <span className="ml-2 font-semibold text-rose-300">
                            {failCount} Eksik
                          </span>
                        )}
                        {card.ineligibility_reasons.length > 0 && (
                          <p className="mt-1 text-[11px] text-rose-200">
                            {card.ineligibility_reasons[0]}
                          </p>
                        )}
                      </td>
                    );
                  })}
                </tr>

                <tr>
                  <th scope="row" className="px-3 py-2.5 font-semibold text-slate-300">
                    Nitelik Kodları &amp; Bağlantı
                  </th>
                  {items.map((card) => (
                    <td
                      key={card.position.id}
                      data-label={`${card.position.position_title} — Kodlar`}
                      className="px-3 py-2.5"
                    >
                      <span className="block text-slate-200">
                        {[...card.position.required_grad_codes, ...card.position.required_extra_codes].join(
                          ', ',
                        ) || 'Genel'}
                      </span>
                      <a
                        href={getSafeOfficialHref(card.announcement.source_url)}
                        target="_blank"
                        rel="noopener noreferrer nofollow"
                        className="mt-1.5 inline-flex items-center gap-1 font-semibold text-indigo-300 hover:underline"
                      >
                        <span>Resmî Sayfa</span>
                        <ExternalLink className="h-3 w-3" aria-hidden="true" />
                      </a>
                    </td>
                  ))}
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      )}
    </dialog>
  );
}
