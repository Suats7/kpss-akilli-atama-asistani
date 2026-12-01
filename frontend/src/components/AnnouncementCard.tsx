import {
  AlertCircle,
  Bookmark,
  BookmarkCheck,
  Building2,
  Calendar,
  CheckCircle2,
  ExternalLink,
  FlaskConical,
  Info,
  MapPin,
  Scale,
  ShieldCheck,
  Users,
  XCircle,
} from 'lucide-react';
import { getSafeOfficialHref } from '../lib/security';
import { calculateApplicationRemaining, formatTrDate, formatTrDateTime } from '../lib/time';
import type { MatchedPositionCard } from '../types/kpss';

interface AnnouncementCardProps {
  item: MatchedPositionCard;
  onInspect: (item: MatchedPositionCard) => void;
  isTracked?: boolean;
  isCompared?: boolean;
  onToggleTrack?: (item: MatchedPositionCard) => void;
  onToggleCompare?: (item: MatchedPositionCard) => void;
  onInspectCode?: (code: string) => void;
}

const EDUCATION_LABELS: Record<string, string> = {
  ORTAOGRETIM: 'Ortaöğretim',
  ONLISANS: 'Ön Lisans',
  LISANS: 'Lisans',
};

export function AnnouncementCard({
  item,
  onInspect,
  isTracked = false,
  isCompared = false,
  onToggleTrack,
  onToggleCompare,
  onInspectCode,
}: AnnouncementCardProps) {
  const { announcement, position, eligibility_status, ineligibility_reasons, warnings, placement_reference } =
    item;
  const deadline = calculateApplicationRemaining(
    announcement.application_start,
    announcement.application_end,
  );
  const safeHref = getSafeOfficialHref(announcement.source_url);
  const allPositionCodes = Array.from(
    new Set([...position.required_grad_codes, ...position.required_extra_codes]),
  );

  const badgeConfig =
    eligibility_status === 'ELIGIBLE'
      ? {
          bg: 'bg-emerald-500/15 text-emerald-200 ring-emerald-500/40',
          icon: <CheckCircle2 className="h-4 w-4 text-emerald-400" aria-hidden="true" />,
          label: 'Başvuruya Uygun',
        }
      : eligibility_status === 'CONDITIONAL_CHECK'
        ? {
            bg: 'bg-amber-500/15 text-amber-200 ring-amber-500/40',
            icon: <AlertCircle className="h-4 w-4 text-amber-300" aria-hidden="true" />,
            label: 'Ek Şart / Takvim Teyidi Gerekli',
          }
        : {
            bg: 'bg-rose-500/15 text-rose-200 ring-rose-500/40',
            icon: <XCircle className="h-4 w-4 text-rose-400" aria-hidden="true" />,
            label: 'Şartlar Karşılanmıyor',
          };

  return (
    <article className="glass-surface card-lift flex flex-col justify-between rounded-2xl border border-slate-700/80 p-5 shadow-lg shadow-slate-950/40 transition hover:border-indigo-500/50">
      <div>
        {/* Doğrulama & Demo Ayrım Şeridi */}
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-2">
            {announcement.is_demo ? (
              <span className="inline-flex items-center gap-1 rounded-md bg-amber-500/15 px-2.5 py-1 text-xs font-bold text-amber-200 ring-1 ring-amber-500/40">
                <FlaskConical className="h-3.5 w-3.5 text-amber-300" aria-hidden="true" />
                DEMO ÖRNEK İLAN (Simülasyon Verisi)
              </span>
            ) : (
              <span className="inline-flex items-center gap-1 rounded-md bg-emerald-500/15 px-2.5 py-1 text-xs font-bold text-emerald-200 ring-1 ring-emerald-500/40">
                <ShieldCheck className="h-3.5 w-3.5 text-emerald-400" aria-hidden="true" />
                RESMÎ KAYNAK DOĞRULANDI
              </span>
            )}
            <span className="rounded-md border border-slate-700 bg-slate-950/70 px-2 py-1 text-xs font-medium text-slate-300">
              {announcement.source_name}
            </span>
          </div>

          <span
            className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-bold ring-1 ${badgeConfig.bg}`}
          >
            {badgeConfig.icon}
            <span>{badgeConfig.label}</span>
          </span>
        </div>

        {/* Kurum & Kadro Başlığı */}
        <div className="mb-3">
          <p className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-indigo-300">
            <Building2 className="h-3.5 w-3.5" aria-hidden="true" />
            <span>{announcement.institution_name}</span>
          </p>
          <h3 className="mt-1 text-lg font-bold text-slate-50">{position.position_title}</h3>
          <p className="mt-0.5 text-xs text-slate-300">{announcement.title}</p>
        </div>

        {/* Temel İlan Kartı Alanları */}
        <dl className="grid grid-cols-2 gap-2.5 rounded-xl border border-slate-800 bg-slate-950/60 p-3 text-xs sm:grid-cols-4">
          <div>
            <dt className="flex items-center gap-1 font-medium text-slate-400">
              <MapPin className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Şehir</span>
            </dt>
            <dd className="mt-0.5 font-semibold text-slate-100">{position.city}</dd>
          </div>
          <div>
            <dt className="flex items-center gap-1 font-medium text-slate-400">
              <Users className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Kontenjan</span>
            </dt>
            <dd className="mt-0.5 font-semibold text-slate-100">{position.quota} Kişi</dd>
          </div>
          <div>
            <dt className="font-medium text-slate-400">Aranan Puan</dt>
            <dd className="mt-0.5 font-semibold text-slate-100">
              KPSS {position.score_type}{' '}
              {position.min_kpss_score !== null ? `(Min ${position.min_kpss_score})` : '(Taban yok)'}
            </dd>
          </div>
          <div>
            <dt className="font-medium text-slate-400">İstenen Mezuniyet</dt>
            <dd className="mt-0.5 font-semibold text-slate-100">
              {EDUCATION_LABELS[position.education_level] || position.education_level} ·{' '}
              {position.required_grad_codes.join('/') || 'Genel'}
            </dd>
          </div>
        </dl>

        {/* Başvuru Tarihleri + Kalan Süre + Özel Şartlar */}
        <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-xs">
          <div className="flex items-center gap-1.5 text-slate-300">
            <Calendar className="h-4 w-4 text-slate-400" aria-hidden="true" />
            <span>
              Başvuru: {formatTrDate(announcement.application_start)} –{' '}
              {formatTrDate(announcement.application_end)}
            </span>
          </div>
          <span
            className={`rounded-full px-2.5 py-0.5 font-semibold ${
              deadline.isExpired
                ? 'bg-slate-800 text-slate-300 ring-1 ring-slate-700'
                : deadline.isUrgent
                  ? 'bg-rose-500/20 text-rose-200 ring-1 ring-rose-500/40'
                  : 'bg-indigo-500/20 text-indigo-200 ring-1 ring-indigo-500/40'
            }`}
          >
            {deadline.label}
          </span>
        </div>

        {(position.special_conditions.length > 0 || position.required_extra_codes.length > 0) && (
          <p className="mt-2.5 text-xs text-slate-300">
            <span className="font-semibold text-slate-100">Özel Şartlar:</span>{' '}
            {position.special_conditions.join(' ') ||
              `Ek nitelik kodları: ${position.required_extra_codes.join(', ')}`}
          </p>
        )}

        {onInspectCode && allPositionCodes.length > 0 && (
          <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
            <span className="text-[11px] font-medium text-slate-400">Kod Rehberi:</span>
            {allPositionCodes.map((code) => (
              <button
                key={code}
                type="button"
                onClick={() => onInspectCode(code)}
                title={`${code} ÖSYM nitelik kodunu rehberde aç`}
                className="inline-flex min-h-7 items-center rounded-md border border-indigo-500/35 bg-indigo-500/10 px-2 py-0.5 text-[11px] font-semibold text-indigo-200 hover:border-indigo-400 hover:bg-indigo-500/25"
              >
                {code}
              </button>
            ))}
          </div>
        )}

        {/* Uygunsuzluk Nedenleri veya Uyarılar */}
        {ineligibility_reasons.length > 0 && (
          <div className="mt-3 rounded-xl border border-rose-500/35 bg-rose-950/45 p-3 text-xs text-rose-100">
            <p className="font-bold text-rose-200">Neden Başvuru Yapamazsınız:</p>
            <ul className="mt-1 list-disc space-y-0.5 pl-4">
              {ineligibility_reasons.map((reason) => (
                <li key={reason}>{reason}</li>
              ))}
            </ul>
          </div>
        )}

        {warnings.length > 0 && ineligibility_reasons.length === 0 && (
          <div className="mt-3 rounded-xl border border-amber-500/35 bg-amber-950/45 p-3 text-xs text-amber-100">
            <p className="font-bold text-amber-200">Kontrol Gerektiren Noktalar:</p>
            <ul className="mt-1 list-disc space-y-0.5 pl-4">
              {warnings.map((w) => (
                <li key={w}>{w}</li>
              ))}
            </ul>
          </div>
        )}

        {/* Geçmiş Taban Puanı Referans Ayrımı */}
        {placement_reference && (
          <div className="mt-3 flex items-start gap-2 rounded-xl border border-slate-700/80 bg-slate-950/60 p-2.5 text-xs text-slate-300">
            <Info className="mt-0.5 h-4 w-4 shrink-0 text-indigo-400" aria-hidden="true" />
            <div>
              <span className="font-semibold text-slate-100">
                {placement_reference.cutoff_period} Referans Tabanı:{' '}
                {placement_reference.cutoff_score.toFixed(2)}
              </span>{' '}
              ({placement_reference.outlook}).{' '}
              <span className="text-slate-300">
                Geçmiş taban puanları yalnızca referanstır; başvuru uygunluğu ile atanma ihtimali ayrıdır.
              </span>
            </div>
          </div>
        )}
      </div>

      {/* Alt Meta Bilgisi & Eylem Düğmeleri */}
      <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-slate-800 pt-3">
        <span className="text-xs text-slate-400">
          Son kontrol: {formatTrDateTime(announcement.last_checked_at)}
        </span>

        <div className="flex flex-wrap items-center gap-2">
          {onToggleTrack && (
            <button
              type="button"
              aria-pressed={isTracked}
              onClick={() => onToggleTrack(item)}
              className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-2 text-xs font-semibold transition ${
                isTracked
                  ? 'border-emerald-500/50 bg-emerald-500/15 text-emerald-200 hover:bg-emerald-500/25'
                  : 'border-slate-600 bg-slate-900/90 text-slate-200 hover:border-slate-500 hover:bg-slate-800'
              }`}
            >
              {isTracked ? (
                <BookmarkCheck className="h-3.5 w-3.5 text-emerald-400" aria-hidden="true" />
              ) : (
                <Bookmark className="h-3.5 w-3.5" aria-hidden="true" />
              )}
              <span>{isTracked ? 'Listemde' : 'Tercih Listem'}</span>
            </button>
          )}

          {onToggleCompare && (
            <button
              type="button"
              aria-pressed={isCompared}
              onClick={() => onToggleCompare(item)}
              className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-2 text-xs font-semibold transition ${
                isCompared
                  ? 'border-indigo-400 bg-indigo-500/20 text-indigo-100 hover:bg-indigo-500/30'
                  : 'border-slate-600 bg-slate-900/90 text-slate-200 hover:border-slate-500 hover:bg-slate-800'
              }`}
            >
              <Scale className="h-3.5 w-3.5" aria-hidden="true" />
              <span>{isCompared ? 'Kıyaslamadan Çıkar' : 'Kıyasla'}</span>
            </button>
          )}

          <a
            href={safeHref}
            target="_blank"
            rel="noopener noreferrer nofollow"
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-600 bg-slate-900/90 px-3 py-2 text-xs font-semibold text-slate-100 hover:border-slate-500 hover:bg-slate-800"
          >
            <span>Resmî İlan Kaynağı</span>
            <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
          </a>

          <button
            type="button"
            onClick={() => onInspect(item)}
            className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-2 text-xs font-semibold text-white shadow-sm shadow-indigo-950/60 hover:bg-indigo-500"
          >
            <span>Şartları Karşılaştır &amp; Analiz Et</span>
          </button>
        </div>
      </div>
    </article>
  );
}
