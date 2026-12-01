import { Sparkles, UserCog } from 'lucide-react';
import { useId } from 'react';
import type { CandidateProfilePayload } from '../lib/api';
import type { DepartmentOption, EducationLevel } from '../types/kpss';

interface ProfileCardProps {
  form: CandidateProfilePayload;
  derivedCodes: string[];
  departments: DepartmentOption[];
  isAuthenticated: boolean;
  isSubmitting: boolean;
  statusMessage: string | null;
  onChange: (next: CandidateProfilePayload) => void;
  onSubmit: () => void;
  onApplyPreset: (preset: 'ee_65' | 'cs_hs_70') => void;
}

const DEFAULT_SCORE_TYPE: Record<EducationLevel, string> = {
  ORTAOGRETIM: 'P94',
  ONLISANS: 'P93',
  LISANS: 'P3',
};

const DEFAULT_DIPLOMA_TYPE: Record<EducationLevel, string> = {
  ORTAOGRETIM: 'Meslek / Düz Lise Diploması',
  ONLISANS: 'Ön Lisans Diploması',
  LISANS: 'Lisans Diploması',
};

const SCORE_TYPE_OPTIONS: Record<EducationLevel, string[]> = {
  ORTAOGRETIM: ['P94'],
  ONLISANS: ['P93'],
  LISANS: ['P3', 'P1', 'P2', 'P10', 'P35', 'P48'],
};

const CERTIFICATE_OPTIONS = ['MEB Bilgisayar İşletmenliği'];
const LICENSE_OPTIONS = ['B', 'C', 'D'];

export function ProfileCard({
  form,
  derivedCodes,
  departments,
  isAuthenticated,
  isSubmitting,
  statusMessage,
  onChange,
  onSubmit,
  onApplyPreset,
}: ProfileCardProps) {
  const formTitleId = useId();
  const datalistId = useId();

  const handleLevelChange = (level: EducationLevel) => {
    const levelDepts = departments.filter((d) => d.education_level === level);
    const firstDept = levelDepts[0]?.name || form.department_name;
    onChange({
      ...form,
      education_level: level,
      score_type: DEFAULT_SCORE_TYPE[level],
      diploma_type: DEFAULT_DIPLOMA_TYPE[level],
      department_name: firstDept,
    });
  };

  const toggleItem = (list: string[], value: string): string[] => {
    return list.includes(value) ? list.filter((i) => i !== value) : [...list, value];
  };

  const inputClass =
    'w-full rounded-lg border border-slate-600/90 bg-slate-950/85 px-3 py-2 text-slate-100 placeholder:text-slate-400';

  return (
    <aside className="glass-surface rounded-2xl border border-slate-700/80 p-5 shadow-xl shadow-slate-950/50">
      <div className="mb-4 flex items-start justify-between gap-2">
        <div>
          <h2 id={formTitleId} className="flex items-center gap-2 text-base font-bold text-slate-50">
            <UserCog className="h-5 w-5 text-indigo-400" aria-hidden="true" />
            <span>Aday KPSS &amp; Mezuniyet Profili</span>
          </h2>
          <p className="mt-1 text-xs text-slate-300">
            Bilgilerinizi girin; sistem 8 kritere göre uygun kamu kadrolarını anında hesaplasın.
          </p>
        </div>
      </div>

      {/* Hızlı Senaryo Örnekleri */}
      <div className="mb-4 rounded-xl border border-indigo-500/30 bg-indigo-950/45 p-3">
        <p className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-indigo-200">
          <Sparkles className="h-3.5 w-3.5 text-indigo-300" aria-hidden="true" />
          <span>Hızlı Örnek Senaryoları Dene</span>
        </p>
        <div className="flex flex-col gap-2">
          <button
            type="button"
            onClick={() => onApplyPreset('ee_65')}
            className="w-full rounded-lg border border-indigo-500/35 bg-slate-900/85 px-3 py-2 text-left text-xs font-medium text-indigo-100 hover:border-indigo-400 hover:bg-indigo-950/80"
          >
            Örnek 1: 65 Puan · Lisans · Elektrik-Elektronik Müh.
          </button>
          <button
            type="button"
            onClick={() => onApplyPreset('cs_hs_70')}
            className="w-full rounded-lg border border-indigo-500/35 bg-slate-900/85 px-3 py-2 text-left text-xs font-medium text-indigo-100 hover:border-indigo-400 hover:bg-indigo-950/80"
          >
            Örnek 2: 70 Puan · Ortaöğretim · Bilgisayar
          </button>
        </div>
      </div>

      <form
        aria-labelledby={formTitleId}
        onSubmit={(e) => {
          e.preventDefault();
          onSubmit();
        }}
        className="space-y-4"
      >
        <div className="field flex flex-col gap-1">
          <label htmlFor="kpss-score" className="text-sm font-semibold text-slate-100">
            KPSS Puanınız <span aria-hidden="true" className="text-rose-400">*</span>
          </label>
          <span id="kpss-score-hint" className="text-xs text-slate-300">
            0 ile 100 arasında ondalıklı puan girin (örn. 65 veya 78.45)
          </span>
          <input
            id="kpss-score"
            name="kpss_score"
            type="number"
            step="0.01"
            min="0"
            max="100"
            inputMode="decimal"
            enterKeyHint="next"
            required
            aria-describedby="kpss-score-hint"
            data-error="kpss-score-error"
            value={Number.isNaN(form.kpss_score) ? '' : form.kpss_score}
            onChange={(e) =>
              onChange({
                ...form,
                kpss_score: e.target.value === '' ? 0 : Number(e.target.value),
              })
            }
            className={inputClass}
          />
          <div id="kpss-score-error" className="error-msg">
            <span role="img" aria-label="Hata">
              ⚠️
            </span>{' '}
            0 ile 100 arasında geçerli bir KPSS puanı giriniz.
          </div>
        </div>

        <fieldset className="rounded-xl border border-slate-700/85 bg-slate-950/45 p-3">
          <legend className="px-1 text-sm font-semibold text-slate-100">
            KPSS Sınav Seviyesi
          </legend>
          <div className="mt-1 space-y-2">
            {(
              [
                ['ORTAOGRETIM', 'Ortaöğretim (Lise)'],
                ['ONLISANS', 'Ön Lisans (2 Yıllık)'],
                ['LISANS', 'Lisans (4 Yıllık+)'],
              ] as const
            ).map(([val, label]) => (
              <label key={val} className="flex cursor-pointer items-center gap-2.5 text-sm text-slate-200">
                <input
                  type="radio"
                  name="education_level"
                  value={val}
                  checked={form.education_level === val}
                  onChange={() => handleLevelChange(val)}
                  className="h-4 w-4 accent-indigo-500"
                />
                <span>{label}</span>
              </label>
            ))}
          </div>
        </fieldset>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <div className="field flex flex-col gap-1">
            <label htmlFor="score-type" className="text-sm font-semibold text-slate-100">
              Puan Türü
            </label>
            <select
              id="score-type"
              name="score_type"
              value={form.score_type}
              onChange={(e) => onChange({ ...form, score_type: e.target.value })}
              className={inputClass}
            >
              {SCORE_TYPE_OPTIONS[form.education_level].map((st) => (
                <option key={st} value={st}>
                  KPSS {st}
                </option>
              ))}
            </select>
          </div>

          <div className="field flex flex-col gap-1">
            <label htmlFor="birth-year" className="text-sm font-semibold text-slate-100">
              Doğum Yılı
            </label>
            <input
              id="birth-year"
              name="birth_year"
              type="number"
              min="1960"
              max="2010"
              inputMode="numeric"
              placeholder="Örn. 1998"
              data-error="birth-year-error"
              value={form.birth_year ?? ''}
              onChange={(e) =>
                onChange({
                  ...form,
                  birth_year: e.target.value === '' ? null : Number(e.target.value),
                })
              }
              className={inputClass}
            />
            <div id="birth-year-error" className="error-msg">
              1960 ile 2010 arasında geçerli bir yıl giriniz.
            </div>
          </div>
        </div>

        <div className="field flex flex-col gap-1">
          <label htmlFor="department-name" className="text-sm font-semibold text-slate-100">
            Mezuniyet Bölümü <span aria-hidden="true" className="text-rose-400">*</span>
          </label>
          <span id="dept-hint" className="text-xs text-slate-300">
            Listeden seçin veya bölüm adınızı yazın (nitelik kodu otomatik eşlenir)
          </span>
          <input
            id="department-name"
            name="department_name"
            type="text"
            list={datalistId}
            required
            minLength={2}
            aria-describedby="dept-hint"
            data-error="dept-error"
            value={form.department_name}
            onChange={(e) => onChange({ ...form, department_name: e.target.value })}
            className={inputClass}
          />
          <datalist id={datalistId}>
            {departments
              .filter((d) => d.education_level === form.education_level)
              .map((d) => (
                <option key={d.name} value={d.name} />
              ))}
          </datalist>
          <div id="dept-error" className="error-msg">
            Lütfen en az 2 karakterlik mezuniyet bölümü giriniz.
          </div>
        </div>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <div className="field flex flex-col gap-1">
            <label htmlFor="diploma-type" className="text-sm font-semibold text-slate-100">
              Diploma Türü
            </label>
            <input
              id="diploma-type"
              name="diploma_type"
              type="text"
              required
              minLength={2}
              value={form.diploma_type}
              onChange={(e) => onChange({ ...form, diploma_type: e.target.value })}
              className={inputClass}
            />
          </div>

          <div className="field flex flex-col gap-1">
            <label htmlFor="yds-score" className="text-sm font-semibold text-slate-100">
              YDS / YÖKDİL (Varsa)
            </label>
            <input
              id="yds-score"
              name="yds_score"
              type="number"
              min="0"
              max="100"
              step="0.5"
              inputMode="decimal"
              placeholder="Örn. 65"
              value={form.yds_score ?? ''}
              onChange={(e) =>
                onChange({
                  ...form,
                  yds_score: e.target.value === '' ? null : Number(e.target.value),
                })
              }
              className={inputClass}
            />
          </div>
        </div>

        <fieldset className="rounded-xl border border-slate-700/85 bg-slate-950/45 p-3">
          <legend className="px-1 text-sm font-semibold text-slate-100">
            Ehliyet &amp; Özel Sertifikalar
          </legend>
          <div className="mt-1 space-y-2">
            <div className="flex flex-wrap gap-4">
              {LICENSE_OPTIONS.map((lic) => (
                <label key={lic} className="flex cursor-pointer items-center gap-2 text-sm text-slate-200">
                  <input
                    type="checkbox"
                    name="driver_licenses"
                    value={lic}
                    checked={form.driver_licenses.includes(lic)}
                    onChange={() =>
                      onChange({
                        ...form,
                        driver_licenses: toggleItem(form.driver_licenses, lic),
                      })
                    }
                    className="h-4 w-4 accent-indigo-500"
                  />
                  <span>{lic} Sınıfı Ehliyet</span>
                </label>
              ))}
            </div>
            {CERTIFICATE_OPTIONS.map((cert) => (
              <label key={cert} className="flex cursor-pointer items-center gap-2 text-sm text-slate-200">
                <input
                  type="checkbox"
                  name="certificates"
                  value={cert}
                  checked={form.certificates.includes(cert)}
                  onChange={() =>
                    onChange({
                      ...form,
                      certificates: toggleItem(form.certificates, cert),
                    })
                  }
                  className="h-4 w-4 accent-indigo-500"
                />
                <span>{cert} (6225)</span>
              </label>
            ))}
          </div>
        </fieldset>

        <div className="rounded-xl border border-slate-700/80 bg-slate-950/60 p-3">
          <p className="text-xs font-semibold text-slate-200">
            Türetilen ÖSYM Nitelik Kodlarınız
          </p>
          <div className="mt-2 flex flex-wrap gap-1.5">
            {derivedCodes.length > 0 ? (
              derivedCodes.map((code) => (
                <span
                  key={code}
                  className="rounded-md bg-indigo-500/15 px-2.5 py-0.5 text-xs font-semibold text-indigo-200 ring-1 ring-indigo-500/40"
                >
                  {code}
                </span>
              ))
            ) : (
              <span className="text-xs text-slate-400">Eşleştirme sonrası hesaplanır</span>
            )}
          </div>
        </div>

        <button
          type="submit"
          disabled={isSubmitting}
          className="w-full rounded-xl bg-indigo-600 px-4 py-3 text-sm font-semibold text-white shadow-md shadow-indigo-950/60 hover:bg-indigo-500 disabled:opacity-60"
        >
          {isSubmitting
            ? 'Analiz Ediliyor...'
            : isAuthenticated
              ? 'Profili Kaydet ve İlanları Eşleştir'
              : 'İlanları Anlık Eşleştir (Simülasyon)'}
        </button>

        {statusMessage && (
          <p
            role="status"
            className="rounded-lg border border-emerald-500/35 bg-emerald-950/50 px-3 py-2 text-xs font-medium text-emerald-200"
          >
            {statusMessage}
          </p>
        )}
      </form>
    </aside>
  );
}
