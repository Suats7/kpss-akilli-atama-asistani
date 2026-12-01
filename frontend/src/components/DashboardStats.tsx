import { Award, CheckCircle2, Clock, FileCheck2, Sparkles, TriangleAlert } from 'lucide-react';
import type { CandidateProfile, DashboardSummary } from '../types/kpss';

interface DashboardStatsProps {
  profile: CandidateProfile;
  summary: DashboardSummary;
}

const LEVEL_LABELS: Record<string, string> = {
  ORTAOGRETIM: 'Ortaöğretim (Lise)',
  ONLISANS: 'Ön Lisans',
  LISANS: 'Lisans',
};

export function DashboardStats({ profile, summary }: DashboardStatsProps) {
  const totalEligibleWithCheck = summary.eligible_count + summary.conditional_count;

  return (
    <section aria-labelledby="dashboard-stats-heading" className="mb-6">
      <h2 id="dashboard-stats-heading" className="visually-hidden">
        KPSS Özet İstatistikleri
      </h2>
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
        <div className="glass-surface rounded-xl border border-slate-700/80 p-4 shadow-lg shadow-slate-950/40">
          <div className="flex items-center justify-between text-xs font-semibold uppercase tracking-wide text-slate-300">
            <span>KPSS Puanınız</span>
            <Award className="h-4 w-4 text-indigo-400" aria-hidden="true" />
          </div>
          <p className="mt-2 text-2xl font-bold text-slate-50">
            {profile.kpss_score.toFixed(2)}{' '}
            <span className="text-sm font-semibold text-indigo-300">({profile.score_type})</span>
          </p>
          <p className="mt-1 text-xs text-slate-300">
            {LEVEL_LABELS[profile.education_level] || profile.education_level}
          </p>
        </div>

        <div className="glass-surface rounded-xl border border-slate-700/80 p-4 shadow-lg shadow-slate-950/40">
          <div className="flex items-center justify-between text-xs font-semibold uppercase tracking-wide text-slate-300">
            <span>Mezuniyet &amp; Kodlar</span>
            <FileCheck2 className="h-4 w-4 text-slate-300" aria-hidden="true" />
          </div>
          <p className="mt-2 line-clamp-1 text-base font-bold text-slate-50" title={profile.department_name}>
            {profile.department_name}
          </p>
          <p className="mt-1 text-xs text-slate-300">
            Kodlar: {profile.qualification_codes.join(', ') || 'Hesaplanıyor'}
          </p>
        </div>

        <div className="rounded-xl border border-emerald-500/40 bg-emerald-950/45 p-4 shadow-lg shadow-emerald-950/30 backdrop-blur-md">
          <div className="flex items-center justify-between text-xs font-semibold uppercase tracking-wide text-emerald-300">
            <span>Size Uygun Kadro</span>
            <CheckCircle2 className="h-4 w-4 text-emerald-400" aria-hidden="true" />
          </div>
          <p className="mt-2 text-2xl font-bold text-emerald-50">{totalEligibleWithCheck}</p>
          <p className="mt-1 text-xs text-emerald-200">
            {summary.eligible_count} doğrudan · {summary.conditional_count} ek teyitli
          </p>
        </div>

        <div className="glass-surface rounded-xl border border-slate-700/80 p-4 shadow-lg shadow-slate-950/40">
          <div className="flex items-center justify-between text-xs font-semibold uppercase tracking-wide text-slate-300">
            <span>Yeni &amp; Yaklaşan</span>
            <Sparkles className="h-4 w-4 text-amber-300" aria-hidden="true" />
          </div>
          <p className="mt-2 text-2xl font-bold text-slate-50">{summary.new_last_7_days}</p>
          <p className="mt-1 flex items-center gap-1 text-xs text-slate-300">
            <Clock className="h-3.5 w-3.5 text-amber-300" aria-hidden="true" />
            <span>{summary.closing_soon_count} ilanda son 7 gün</span>
          </p>
        </div>

        <div className="glass-surface rounded-xl border border-slate-700/80 p-4 shadow-lg shadow-slate-950/40">
          <div className="flex items-center justify-between text-xs font-semibold uppercase tracking-wide text-slate-300">
            <span>Veri &amp; Güvenilirlik</span>
            <TriangleAlert className="h-4 w-4 text-amber-300" aria-hidden="true" />
          </div>
          <p className="mt-2 text-2xl font-bold text-slate-50">{summary.active_total} İlan</p>
          <p className="mt-1 text-xs text-slate-300">
            {summary.verified_count} resmî · {summary.demo_count} demo örnek
          </p>
        </div>
      </div>
    </section>
  );
}
