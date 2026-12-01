import { BarChart3, Clock, MapPin, RefreshCw, Sparkles, TrendingUp, Unlock } from 'lucide-react';
import { type CSSProperties, useEffect, useState } from 'react';
import type { CandidateProfilePayload } from '../lib/api';
import type { CareerInsights } from '../types/kpss';

interface CareerInsightsViewProps {
  insights: CareerInsights | null;
  loading: boolean;
  error: string | null;
  profileForm: CandidateProfilePayload;
  onReload: () => void;
  onApplyProfilePatch: (patch: Partial<CandidateProfilePayload>, message: string) => void;
}

export function CareerInsightsView({
  insights,
  loading,
  error,
  profileForm,
  onReload,
  onApplyProfilePatch,
}: CareerInsightsViewProps) {
  const [simScore, setSimScore] = useState<number>(Math.round(profileForm.kpss_score));

  useEffect(() => {
    setSimScore(Math.round(profileForm.kpss_score));
  }, [profileForm.kpss_score]);

  if (loading && !insights) {
    return (
      <div className="glass-surface rounded-2xl border border-slate-700/80 p-10 text-center text-sm text-slate-300">
        KPSS puan hassasiyet eğrisi ve kariyer senaryoları hesaplanıyor...
      </div>
    );
  }

  if (error && !insights) {
    return (
      <div role="alert" className="glass-surface rounded-2xl border border-rose-500/40 bg-rose-950/45 p-6 text-sm text-rose-100">
        <p className="font-semibold">{error}</p>
        <button
          type="button"
          onClick={onReload}
          className="mt-3 inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-indigo-500"
        >
          <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
          <span>Tekrar Hesapla</span>
        </button>
      </div>
    );
  }

  if (!insights) {
    return null;
  }

  const currentAccessible =
    insights.baseline.eligible_count + insights.baseline.conditional_count;

  // Kaydırıcı değerine en yakın hesaplanmış referans puanını bul
  const closestPoint = insights.score_curve.reduce((best, pt) =>
    Math.abs(pt.score - simScore) < Math.abs(best.score - simScore) ? pt : best,
  );

  // SVG eğri koordinatları
  const svgW = 620;
  const svgH = 190;
  const padX = 36;
  const padY = 22;
  const maxAccessible = Math.max(
    1,
    ...insights.score_curve.map((pt) => pt.accessible_count),
  );
  const points = insights.score_curve.map((pt, idx) => {
    const x =
      insights.score_curve.length <= 1
        ? svgW / 2
        : padX + (idx / (insights.score_curve.length - 1)) * (svgW - padX * 2);
    const y = svgH - padY - (pt.accessible_count / maxAccessible) * (svgH - padY * 2);
    return { ...pt, x, y };
  });
  const polylinePoints = points.map((p) => `${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(' ');

  const handleApplyUnlock = (key: string, label: string) => {
    if (key === 'score_plus_2') {
      onApplyProfilePatch(
        { kpss_score: Math.min(100, Number((profileForm.kpss_score + 2).toFixed(2))) },
        `${label} senaryosu profilinize uygulanarak yeniden eşleştirildi.`,
      );
    } else if (key === 'score_plus_5') {
      onApplyProfilePatch(
        { kpss_score: Math.min(100, Number((profileForm.kpss_score + 5).toFixed(2))) },
        `${label} senaryosu profilinize uygulanarak yeniden eşleştirildi.`,
      );
    } else if (key === 'score_plus_10') {
      onApplyProfilePatch(
        { kpss_score: Math.min(100, Number((profileForm.kpss_score + 10).toFixed(2))) },
        `${label} senaryosu profilinize uygulanarak yeniden eşleştirildi.`,
      );
    } else if (key === 'cert_6225') {
      onApplyProfilePatch(
        {
          certificates: Array.from(
            new Set([...profileForm.certificates, 'MEB Bilgisayar İşletmenliği']),
          ),
          qualification_codes: Array.from(
            new Set([...(profileForm.qualification_codes ?? []), '6225']),
          ),
        },
        'MEB Bilgisayar İşletmenliği (6225) profilinize eklendi.',
      );
    } else if (key === 'license_b') {
      onApplyProfilePatch(
        {
          driver_licenses: Array.from(new Set([...profileForm.driver_licenses, 'B'])),
          qualification_codes: Array.from(
            new Set([...(profileForm.qualification_codes ?? []), '6551']),
          ),
        },
        'B Sınıfı Sürücü Belgesi (6551) profilinize eklendi.',
      );
    } else if (key === 'yds_70') {
      onApplyProfilePatch(
        { yds_score: 70 },
        'YDS 70 puanı senaryosu profilinize uygulanarak eşleştirildi.',
      );
    } else if (key === 'cert_7361') {
      onApplyProfilePatch(
        {
          certificates: Array.from(
            new Set([...profileForm.certificates, 'Özel Güvenlik Kimlik Kartı (5188)']),
          ),
          qualification_codes: Array.from(
            new Set([...(profileForm.qualification_codes ?? []), '7361']),
          ),
        },
        'Özel Güvenlik Kimlik Kartı (7361) profilinize eklendi.',
      );
    }
  };

  const rangeProgress = ((Math.min(95, Math.max(50, simScore)) - 50) / 45) * 100;

  return (
    <section aria-labelledby="insights-heading" className="space-y-6">
      {/* Üst Özet & Canlı "Puanım Kaç Olsaydı?" Simülatörü */}
      <div className="glass-surface rounded-2xl border border-slate-700/80 p-5 shadow-xl shadow-slate-950/50">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 pb-4">
          <div>
            <h2 id="insights-heading" className="flex items-center gap-2 text-base font-bold text-slate-50 sm:text-lg">
              <TrendingUp className="h-5 w-5 text-indigo-400" aria-hidden="true" />
              <span>Kariyer Stratejisi &amp; &ldquo;Puanım Kaç Olsaydı?&rdquo; Analizi</span>
            </h2>
            <p className="mt-1 text-xs text-slate-300">
              Mevcut profiliniz ({profileForm.kpss_score.toFixed(2)} puan · Ortalama uyum:{' '}
              {insights.baseline.avg_match_score}/100) ile puan ve nitelik artışlarının açacağı kadroları görün.
            </p>
          </div>
          <button
            type="button"
            disabled={loading}
            onClick={onReload}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-700 bg-slate-900 px-3 py-2 text-xs font-semibold text-slate-200 hover:bg-slate-800 disabled:opacity-60"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} aria-hidden="true" />
            <span>Analizi Yenile</span>
          </button>
        </div>

        <div className="mt-4 grid grid-cols-1 gap-5 lg:grid-cols-12">
          <div className="rounded-xl border border-indigo-500/35 bg-indigo-950/35 p-4 lg:col-span-5">
            <div className="flex items-center justify-between">
              <label htmlFor="whatif-score-slider" className="text-xs font-bold text-indigo-200">
                Hedef KPSS Puanı Simülatörü
              </label>
              <span className="rounded-lg bg-indigo-600 px-2.5 py-0.5 text-sm font-extrabold text-white">
                {simScore} Puan
              </span>
            </div>

            <input
              id="whatif-score-slider"
              type="range"
              min={50}
              max={95}
              step={1}
              value={Math.min(95, Math.max(50, simScore))}
              style={{ '--progress': `${rangeProgress}%` } as CSSProperties}
              onChange={(e) => setSimScore(Number(e.target.value))}
              className="mt-3 w-full cursor-pointer"
            />

            <div className="mt-2 flex justify-between text-[11px] text-slate-400">
              <span>50 Puan</span>
              <span>70 Puan</span>
              <span>95 Puan</span>
            </div>

            <div className="mt-4 rounded-xl border border-slate-800 bg-slate-950/70 p-3 text-xs">
              <div className="flex items-center justify-between">
                <span className="text-slate-300">Mevcut Erişilebilir Kadro:</span>
                <span className="font-bold text-slate-100">{currentAccessible} kadro</span>
              </div>
              <div className="mt-1.5 flex items-center justify-between">
                <span className="text-slate-300">
                  {closestPoint.score} Puan Noktasında:
                </span>
                <span className="font-bold text-emerald-300">
                  {closestPoint.accessible_count} kadro (
                  {closestPoint.delta_from_current >= 0 ? '+' : ''}
                  {closestPoint.delta_from_current})
                </span>
              </div>
            </div>

            <div className="mt-3 flex flex-wrap gap-2">
              {[2, 5, 10].map((bump) => (
                <button
                  key={bump}
                  type="button"
                  onClick={() => setSimScore(Math.min(95, Math.round(profileForm.kpss_score + bump)))}
                  className="rounded-lg border border-indigo-500/40 bg-indigo-500/15 px-2.5 py-1.5 text-xs font-semibold text-indigo-100 hover:bg-indigo-500/30"
                >
                  +{bump} Puan
                </button>
              ))}
              <button
                type="button"
                onClick={() =>
                  onApplyProfilePatch(
                    { kpss_score: simScore },
                    `${simScore} KPSS puanı profilinize uygulanarak tüm kartlar güncellendi.`,
                  )
                }
                className="ml-auto inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-500"
              >
                <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Puanı Profile Uygula</span>
              </button>
            </div>
          </div>

          {/* SVG Puan Hassasiyet Eğrisi */}
          <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-4 lg:col-span-7">
            <h3 className="mb-2 flex items-center gap-2 text-xs font-bold text-slate-200">
              <BarChart3 className="h-4 w-4 text-emerald-400" aria-hidden="true" />
              <span>KPSS Puanına Göre Açılan Kadro Eğrisi (50–95 Puan)</span>
            </h3>
            <svg
              viewBox={`0 0 ${svgW} ${svgH}`}
              role="img"
              aria-label="50 ile 95 KPSS puanı arasında başvuruya uygun kadro sayısını gösteren grafik"
              className="h-48 w-full overflow-visible"
            >
              <line x1={padX} y1={svgH - padY} x2={svgW - padX} y2={svgH - padY} stroke="#334155" strokeWidth="1" />
              <line x1={padX} y1={padY} x2={padX} y2={svgH - padY} stroke="#334155" strokeWidth="1" />
              {polylinePoints && (
                <polyline
                  fill="none"
                  stroke="#818cf8"
                  strokeWidth="3"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  points={polylinePoints}
                />
              )}
              {points.map((pt) => (
                <g key={pt.score}>
                  <circle
                    cx={pt.x}
                    cy={pt.y}
                    r={pt.is_current ? 6 : 4}
                    fill={pt.is_current ? '#34d399' : '#818cf8'}
                    stroke="#060b16"
                    strokeWidth="2"
                  />
                  <text
                    x={pt.x}
                    y={Math.max(12, pt.y - 10)}
                    textAnchor="middle"
                    fill={pt.is_current ? '#6ee7b7' : '#cbd5e1'}
                    fontSize="10"
                    fontWeight={pt.is_current ? '700' : '500'}
                  >
                    {pt.accessible_count}
                  </text>
                  <text
                    x={pt.x}
                    y={svgH - 4}
                    textAnchor="middle"
                    fill={pt.is_current ? '#6ee7b7' : '#94a3b8'}
                    fontSize="10"
                  >
                    {pt.score}
                  </text>
                </g>
              ))}
            </svg>
          </div>
        </div>
      </div>

      {/* Tek Adımla Açılacak Fırsatlar */}
      <div className="glass-surface rounded-2xl border border-slate-700/80 p-5 shadow-xl shadow-slate-950/50">
        <h3 className="flex items-center gap-2 text-sm font-bold text-slate-50 sm:text-base">
          <Unlock className="h-4 w-4 text-emerald-400" aria-hidden="true" />
          <span>Tek Adımla Açılacak Fırsatlar ({insights.unlock_opportunities.length})</span>
        </h3>
        {insights.unlock_opportunities.length === 0 ? (
          <p className="mt-2 text-xs text-slate-300">
            Mevcut ilan havuzunda ek sertifika, ehliyet veya puan artışı ile yeni açılacak ek kadro
            bulunmadı (uygun olan tüm eşleşmeler zaten açık).
          </p>
        ) : (
          <div className="mt-3 grid grid-cols-1 gap-3 md:grid-cols-2 lg:grid-cols-3">
            {insights.unlock_opportunities.map((opp) => (
              <article
                key={opp.key}
                className="flex flex-col justify-between rounded-xl border border-emerald-500/35 bg-emerald-950/25 p-4"
              >
                <div>
                  <div className="flex items-center justify-between gap-2">
                    <span className="rounded-full bg-emerald-500/20 px-2.5 py-0.5 text-xs font-extrabold text-emerald-200 ring-1 ring-emerald-500/40">
                      +{opp.unlocked_count} Yeni Kadro
                    </span>
                    <span className="text-[11px] font-semibold text-slate-400">
                      {opp.action_type}
                    </span>
                  </div>
                  <h4 className="mt-2 text-sm font-bold text-slate-50">{opp.label}</h4>
                  <p className="mt-1 text-xs text-slate-300">{opp.description}</p>
                  {opp.sample_positions.length > 0 && (
                    <ul className="mt-2 list-disc space-y-0.5 pl-4 text-[11px] text-slate-300">
                      {opp.sample_positions.map((s) => (
                        <li key={s}>{s}</li>
                      ))}
                    </ul>
                  )}
                </div>
                <button
                  type="button"
                  onClick={() => handleApplyUnlock(opp.key, opp.label)}
                  className="mt-3 rounded-lg border border-emerald-500/40 bg-emerald-500/15 px-3 py-1.5 text-xs font-semibold text-emerald-100 hover:bg-emerald-500/30"
                >
                  Profilime Ekle &amp; Test Et
                </button>
              </article>
            ))}
          </div>
        )}
      </div>

      {/* Kurum, Şehir, Son Başvuru ve Taban Puan Dağılımları */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <div className="glass-surface rounded-2xl border border-slate-700/80 p-5">
          <h3 className="mb-3 flex items-center gap-2 text-sm font-bold text-slate-50">
            <Clock className="h-4 w-4 text-amber-300" aria-hidden="true" />
            <span>Başvuru Aciliyet &amp; Rekabet Özeti</span>
          </h3>
          <dl className="grid grid-cols-2 gap-2.5 text-xs sm:grid-cols-3">
            <div className="rounded-xl border border-rose-500/35 bg-rose-950/35 p-3">
              <dt className="text-rose-200">Acil (≤3 Gün)</dt>
              <dd className="mt-1 text-lg font-extrabold text-white">
                {insights.deadline_buckets['0_3_days']}
              </dd>
            </div>
            <div className="rounded-xl border border-amber-500/35 bg-amber-950/35 p-3">
              <dt className="text-amber-200">Bu Hafta (4–7 Gün)</dt>
              <dd className="mt-1 text-lg font-extrabold text-white">
                {insights.deadline_buckets['4_7_days']}
              </dd>
            </div>
            <div className="rounded-xl border border-indigo-500/35 bg-indigo-950/35 p-3">
              <dt className="text-indigo-200">15+ Gün / Açılacak</dt>
              <dd className="mt-1 text-lg font-extrabold text-white">
                {insights.deadline_buckets['8_14_days'] +
                  insights.deadline_buckets['15_plus_days'] +
                  insights.deadline_buckets.upcoming}
              </dd>
            </div>
          </dl>

          <div className="mt-4 rounded-xl border border-slate-800 bg-slate-950/60 p-3 text-xs text-slate-300">
            <p className="mb-1.5 font-bold text-slate-100">Geçmiş Taban Puanı Karşılaştırması</p>
            <div className="flex flex-wrap gap-3">
              <span className="text-emerald-300">
                Rekabetçi (+2 puan üstü): <strong>{insights.cutoff_comparison.competitive}</strong>
              </span>
              <span className="text-amber-200">
                Sınırda (-3..+2): <strong>{insights.cutoff_comparison.borderline}</strong>
              </span>
              <span className="text-rose-300">
                Altında: <strong>{insights.cutoff_comparison.low_chance}</strong>
              </span>
            </div>
          </div>
        </div>

        <div className="glass-surface rounded-2xl border border-slate-700/80 p-5">
          <h3 className="mb-3 flex items-center gap-2 text-sm font-bold text-slate-50">
            <MapPin className="h-4 w-4 text-indigo-400" aria-hidden="true" />
            <span>Kurum Türü &amp; Öne Çıkan Şehirler</span>
          </h3>
          <div className="space-y-2.5 text-xs">
            {insights.by_institution_type.slice(0, 5).map((inst) => {
              const pct = inst.total > 0 ? Math.round(((inst.eligible + inst.conditional) / inst.total) * 100) : 0;
              return (
                <div key={inst.key}>
                  <div className="mb-1 flex items-center justify-between">
                    <span className="font-semibold text-slate-200">{inst.label}</span>
                    <span className="text-slate-300">
                      {inst.eligible + inst.conditional}/{inst.total} uygun ({pct}%)
                    </span>
                  </div>
                  <progress max={Math.max(1, inst.total)} value={inst.eligible + inst.conditional} className="h-2 w-full" />
                </div>
              );
            })}
          </div>
        </div>
      </div>
    </section>
  );
}
