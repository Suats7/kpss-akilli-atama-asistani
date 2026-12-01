import {
  AlertTriangle,
  CheckCircle2,
  FileSearch2,
  FileSpreadsheet,
  FileUp,
  Sparkles,
  XCircle,
} from 'lucide-react';
import { type ChangeEvent, type FormEvent, useId, useState } from 'react';
import { apiClient, type CandidateProfilePayload } from '../lib/api';
import type { CustomInspectResult, OsymTableInspectResult } from '../types/kpss';

interface CustomAnalyzerViewProps {
  profileForm: CandidateProfilePayload;
}

type AnalyzerMode = 'TEXT_PDF' | 'OSYM_TABLE';

const MAX_PDF_SIZE_BYTES = 4 * 1024 * 1024;
const MAX_TABLE_SIZE_BYTES = 2 * 1024 * 1024;

const SAMPLE_MULTI_POSITION_TEXT = `T.C. ÖRNEK KAMU KURUMU — 4/B SÖZLEŞMELİ PERSONEL ALIMI
Başvuru Tarihleri: 01.12.2026 - 22.12.2026 | Genel Şartlar: 35 yaşını doldurmamış olmak. Ankara ilinde görev yapılacaktır.
1. Elektrik-Elektronik Mühendisi (Lisans - 4611) KPSS P3 puan türünden en az 65 puan, 2 kişi alınacaktır.
2. Büro Personeli (Ön Lisans - 3001, 3179) KPSS P93 en az 60 puan ve MEB Bilgisayar İşletmenliği (6225) sertifikası ile 4 personel.
3. Bilgisayar Teknisyeni (Ortaöğretim - 2023) KPSS P94 en az 70 puan, B sınıfı sürücü belgesi ile 3 teknisyen alınacaktır.`;

const SAMPLE_OSYM_TABLE_TEXT = `Kadro Kodu;Kurum Adı;Kadro Unvanı;Şehir;Kontenjan;Öğrenim Düzeyi;Puan Türü;Nitelik Kodları;Taban Puan
3010101;TEİAŞ Genel Müdürlüğü;Mühendis (Elektrik-Elektronik);Ankara;6;Lisans;P3;4611;81,40
3010102;DSİ Genel Müdürlüğü;Mühendis (Elektrik-Elektronik);İzmir;3;Lisans;P3;4611, 6551;82,95
3010103;Karayolları Genel Müdürlüğü;Büro Memuru;Ankara;10;Lisans;P3;4001;84,10
3010104;Tapu ve Kadastro Genel Müdürlüğü;Bilgisayar İşletmeni;İstanbul;15;Ön Lisans;P93;3249, 6225;79,20
3010105;Millî Eğitim Bakanlığı;Teknisyen (Bilgisayar);Konya;8;Ortaöğretim;P94;2023;77,80`;

export function CustomAnalyzerView({ profileForm }: CustomAnalyzerViewProps) {
  const [mode, setMode] = useState<AnalyzerMode>('TEXT_PDF');

  // Metin / PDF modu state
  const [title, setTitle] = useState('');
  const [institutionName, setInstitutionName] = useState('');
  const [rawText, setRawText] = useState('');
  const [pdfFileName, setPdfFileName] = useState<string | null>(null);
  const [pdfBase64, setPdfBase64] = useState<string | null>(null);
  const [useAi, setUseAi] = useState(false);

  const [analyzing, setAnalyzing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<CustomInspectResult | null>(null);

  // ÖSYM Kılavuz Tablosu modu state
  const [guidePeriod, setGuidePeriod] = useState('KPSS 2026 Merkezi Yerleştirme');
  const [tableText, setTableText] = useState('');
  const [tableFileName, setTableFileName] = useState<string | null>(null);
  const [tableFileBase64, setTableFileBase64] = useState<string | null>(null);
  const [analyzingTable, setAnalyzingTable] = useState(false);
  const [tableError, setTableError] = useState<string | null>(null);
  const [tableResult, setTableResult] = useState<OsymTableInspectResult | null>(null);
  const [onlyEligibleRows, setOnlyEligibleRows] = useState(false);

  const tableCaptionId = useId();

  const handleFileChange = (e: ChangeEvent<HTMLInputElement>) => {
    setError(null);
    const file = e.target.files?.[0];
    if (!file) {
      setPdfFileName(null);
      setPdfBase64(null);
      return;
    }
    if (!file.name.toLowerCase().endsWith('.pdf') && file.type !== 'application/pdf') {
      setError('Yalnızca .pdf uzantılı ilan dosyaları yüklenebilir.');
      return;
    }
    if (file.size > MAX_PDF_SIZE_BYTES) {
      setError('PDF dosyası 4 MB sınırını aşamaz.');
      return;
    }
    const reader = new FileReader();
    reader.onload = () => {
      const dataUrl = typeof reader.result === 'string' ? reader.result : '';
      const commaIdx = dataUrl.indexOf(',');
      const b64 = commaIdx >= 0 ? dataUrl.slice(commaIdx + 1) : dataUrl;
      setPdfFileName(file.name);
      setPdfBase64(b64);
    };
    reader.onerror = () => {
      setError('PDF dosyası okunamadı.');
    };
    reader.readAsDataURL(file);
  };

  const handleTableFileChange = (e: ChangeEvent<HTMLInputElement>) => {
    setTableError(null);
    const file = e.target.files?.[0];
    if (!file) {
      setTableFileName(null);
      setTableFileBase64(null);
      return;
    }
    if (file.size > MAX_TABLE_SIZE_BYTES) {
      setTableError('Kılavuz tablo dosyası 2 MB sınırını aşamaz.');
      return;
    }
    const reader = new FileReader();
    reader.onload = () => {
      const dataUrl = typeof reader.result === 'string' ? reader.result : '';
      const commaIdx = dataUrl.indexOf(',');
      const b64 = commaIdx >= 0 ? dataUrl.slice(commaIdx + 1) : dataUrl;
      setTableFileName(file.name);
      setTableFileBase64(b64);
    };
    reader.onerror = () => {
      setTableError('Tablo dosyası okunamadı.');
    };
    reader.readAsDataURL(file);
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setAnalyzing(true);
    setError(null);
    try {
      const res = await apiClient.inspectCustomAnnouncement({
        title: title.trim() || null,
        institution_name: institutionName.trim() || null,
        raw_text: rawText.trim() || null,
        pdf_base64: pdfBase64,
        profile: profileForm,
        use_ai: useAi,
      });
      setResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'İlan analiz edilemedi.');
    } finally {
      setAnalyzing(false);
    }
  };

  const handleTableSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setAnalyzingTable(true);
    setTableError(null);
    try {
      const res = await apiClient.inspectOsymTable({
        table_text: tableText.trim() || null,
        file_base64: tableFileBase64,
        guide_period: guidePeriod.trim() || 'KPSS 2026 Merkezi Yerleştirme',
        profile: profileForm,
      });
      setTableResult(res);
    } catch (err) {
      setTableError(err instanceof Error ? err.message : 'ÖSYM tablosu analiz edilemedi.');
    } finally {
      setAnalyzingTable(false);
    }
  };

  const filteredTableRows =
    tableResult?.rows.filter((r) => !onlyEligibleRows || r.is_eligible) ?? [];

  return (
    <section aria-labelledby="custom-analyzer-heading" className="space-y-5">
      <div className="glass-surface rounded-2xl border border-slate-700/80 p-5 shadow-xl shadow-slate-950/50">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 pb-4">
          <div>
            <h2 id="custom-analyzer-heading" className="flex items-center gap-2 text-base font-bold text-slate-50 sm:text-lg">
              <FileSearch2 className="h-5 w-5 text-indigo-400" aria-hidden="true" />
              <span>Özel İlan Metni, PDF &amp; ÖSYM Kılavuz Tablosu Analizörü</span>
            </h2>
            <p className="mt-1 text-xs text-slate-300">
              Tekil PDF/metin ilanları veya toplu ÖSYM merkezi yerleştirme kılavuz tablolarını (CSV/TSV)
              veritabanını kirletmeden bellek içinde aday profilinizle karşılaştırın.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <div className="flex items-center gap-1 rounded-xl border border-slate-700 bg-slate-950/70 p-1">
              <button
                type="button"
                aria-pressed={mode === 'TEXT_PDF'}
                onClick={() => setMode('TEXT_PDF')}
                className={`min-h-9 rounded-lg px-3 py-1.5 text-xs font-semibold ${
                  mode === 'TEXT_PDF'
                    ? 'bg-indigo-600 text-white'
                    : 'text-slate-300 hover:bg-slate-800'
                }`}
              >
                Metin / PDF İlan
              </button>
              <button
                type="button"
                aria-pressed={mode === 'OSYM_TABLE'}
                onClick={() => setMode('OSYM_TABLE')}
                className={`inline-flex min-h-9 items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold ${
                  mode === 'OSYM_TABLE'
                    ? 'bg-indigo-600 text-white'
                    : 'text-slate-300 hover:bg-slate-800'
                }`}
              >
                <FileSpreadsheet className="h-3.5 w-3.5" aria-hidden="true" />
                <span>ÖSYM Kılavuz Tablosu (CSV / TSV)</span>
              </button>
            </div>
          </div>
        </div>

        {mode === 'TEXT_PDF' ? (
          <>
            <div className="mt-3 flex justify-end">
              <button
                type="button"
                onClick={() => {
                  setTitle('Örnek Çoklu Kadrolu 4/B Personel Alım Ön İncelemesi');
                  setInstitutionName('Örnek Kamu Kurumu');
                  setRawText(SAMPLE_MULTI_POSITION_TEXT);
                }}
                className="rounded-xl border border-indigo-500/40 bg-indigo-500/15 px-3 py-2 text-xs font-semibold text-indigo-100 hover:bg-indigo-500/30"
              >
                Örnek Çoklu-Kadro İlanı Yükle
              </button>
            </div>

            <form onSubmit={handleSubmit} className="mt-3 space-y-4">
              <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
                <div>
                  <label htmlFor="custom-title" className="mb-1 block text-xs font-semibold text-slate-300">
                    İlan Başlığı (İsteğe bağlı)
                  </label>
                  <input
                    id="custom-title"
                    type="text"
                    value={title}
                    onChange={(e) => setTitle(e.target.value)}
                    placeholder="Örn: Gazi Üni. Sözleşmeli Alım"
                    className="w-full rounded-xl border border-slate-700 bg-slate-950/80 px-3 py-2 text-sm text-slate-100 placeholder:text-slate-500"
                  />
                </div>

                <div>
                  <label htmlFor="custom-inst" className="mb-1 block text-xs font-semibold text-slate-300">
                    Kurum Adı (İsteğe bağlı)
                  </label>
                  <input
                    id="custom-inst"
                    type="text"
                    value={institutionName}
                    onChange={(e) => setInstitutionName(e.target.value)}
                    placeholder="Örn: Ankara Büyükşehir Belediyesi"
                    className="w-full rounded-xl border border-slate-700 bg-slate-950/80 px-3 py-2 text-sm text-slate-100 placeholder:text-slate-500"
                  />
                </div>

                <div>
                  <label htmlFor="custom-pdf-input" className="mb-1 block text-xs font-semibold text-slate-300">
                    Resmî PDF Yükle (En fazla 4 MB)
                  </label>
                  <label
                    htmlFor="custom-pdf-input"
                    className="flex min-h-12 cursor-pointer items-center justify-between gap-2 rounded-xl border border-dashed border-slate-600 bg-slate-950/80 px-3 py-2 text-xs text-slate-200 hover:border-indigo-400"
                  >
                    <span className="flex items-center gap-2 truncate">
                      <FileUp className="h-4 w-4 shrink-0 text-indigo-400" aria-hidden="true" />
                      <span className="truncate">{pdfFileName ?? 'PDF Dosyası Seç...'}</span>
                    </span>
                    {pdfFileName && (
                      <button
                        type="button"
                        onClick={(ev) => {
                          ev.preventDefault();
                          setPdfFileName(null);
                          setPdfBase64(null);
                        }}
                        className="min-h-7 rounded border border-slate-700 bg-slate-900 px-2 py-0.5 text-[11px] text-rose-300"
                      >
                        Temizle
                      </button>
                    )}
                  </label>
                  <input
                    id="custom-pdf-input"
                    type="file"
                    accept=".pdf,application/pdf"
                    onChange={handleFileChange}
                    className="visually-hidden"
                  />
                </div>
              </div>

              <div>
                <label htmlFor="custom-raw-text" className="mb-1 block text-xs font-semibold text-slate-300">
                  İlan Şartları Metni
                </label>
                <textarea
                  id="custom-raw-text"
                  rows={7}
                  value={rawText}
                  onChange={(e) => setRawText(e.target.value)}
                  placeholder="İlan PDF'inden kopyaladığınız nitelik kodlarını, puan türü ve özel şartları buraya yapıştırabilirsiniz..."
                  className="w-full rounded-xl border border-slate-700 bg-slate-950/80 p-3 text-sm text-slate-100 placeholder:text-slate-500"
                />
              </div>

              <div className="flex flex-wrap items-center justify-between gap-3">
                <label className="flex cursor-pointer items-center gap-2 text-xs text-slate-200">
                  <input
                    type="checkbox"
                    checked={useAi}
                    onChange={(e) => setUseAi(e.target.checked)}
                    className="h-4 w-4 rounded border-slate-600 bg-slate-900"
                  />
                  <span>Yapay zekâ (Gemini) sadeleştirilmiş açıklama özeti de üret</span>
                </label>

                <button
                  type="submit"
                  disabled={analyzing}
                  className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white shadow-sm shadow-indigo-950/60 hover:bg-indigo-500 disabled:opacity-60"
                >
                  <Sparkles className="h-4 w-4" aria-hidden="true" />
                  <span>{analyzing ? 'Analiz Ediliyor...' : 'Aday Profilimle Anlık Analiz Et'}</span>
                </button>
              </div>
            </form>
          </>
        ) : (
          <form onSubmit={handleTableSubmit} className="mt-4 space-y-4">
            <div className="flex flex-wrap items-end justify-between gap-3">
              <div className="grid flex-1 grid-cols-1 gap-3 md:grid-cols-2">
                <div>
                  <label htmlFor="osym-guide-period" className="mb-1 block text-xs font-semibold text-slate-300">
                    Kılavuz / Dönem Adı
                  </label>
                  <input
                    id="osym-guide-period"
                    type="text"
                    value={guidePeriod}
                    onChange={(e) => setGuidePeriod(e.target.value)}
                    className="w-full rounded-xl border border-slate-700 bg-slate-950/80 px-3 py-2 text-sm text-slate-100"
                  />
                </div>
                <div>
                  <label htmlFor="osym-table-file" className="mb-1 block text-xs font-semibold text-slate-300">
                    CSV / TSV Dosyası Seç (En fazla 2 MB)
                  </label>
                  <label
                    htmlFor="osym-table-file"
                    className="flex min-h-12 cursor-pointer items-center justify-between gap-2 rounded-xl border border-dashed border-slate-600 bg-slate-950/80 px-3 py-2 text-xs text-slate-200 hover:border-indigo-400"
                  >
                    <span className="flex items-center gap-2 truncate">
                      <FileUp className="h-4 w-4 shrink-0 text-emerald-400" aria-hidden="true" />
                      <span className="truncate">{tableFileName ?? 'CSV / TSV Dosyası Seç...'}</span>
                    </span>
                    {tableFileName && (
                      <button
                        type="button"
                        onClick={(ev) => {
                          ev.preventDefault();
                          setTableFileName(null);
                          setTableFileBase64(null);
                        }}
                        className="min-h-7 rounded border border-slate-700 bg-slate-900 px-2 py-0.5 text-[11px] text-rose-300"
                      >
                        Temizle
                      </button>
                    )}
                  </label>
                  <input
                    id="osym-table-file"
                    type="file"
                    accept=".csv,.tsv,.txt,text/csv,text/tab-separated-values"
                    onChange={handleTableFileChange}
                    className="visually-hidden"
                  />
                </div>
              </div>

              <button
                type="button"
                onClick={() => setTableText(SAMPLE_OSYM_TABLE_TEXT)}
                className="rounded-xl border border-indigo-500/40 bg-indigo-500/15 px-3 py-2.5 text-xs font-semibold text-indigo-100 hover:bg-indigo-500/30"
              >
                Örnek ÖSYM Kılavuz Tablosu Yükle
              </button>
            </div>

            <div>
              <label htmlFor="osym-table-text" className="mb-1 block text-xs font-semibold text-slate-300">
                ÖSYM Kılavuz Tablo İçeriği (`;`, `TAB` veya `,` ayracı otomatik tanınır)
              </label>
              <textarea
                id="osym-table-text"
                rows={7}
                value={tableText}
                onChange={(e) => setTableText(e.target.value)}
                placeholder="Kadro Kodu;Kurum Adı;Kadro Unvanı;Şehir;Kontenjan;Öğrenim Düzeyi;Puan Türü;Nitelik Kodları;Taban Puan"
                className="w-full rounded-xl border border-slate-700 bg-slate-950/80 p-3 font-mono text-xs text-slate-100 placeholder:text-slate-500"
              />
            </div>

            <div className="flex justify-end">
              <button
                type="submit"
                disabled={analyzingTable}
                className="inline-flex items-center gap-2 rounded-xl bg-emerald-600 px-5 py-2.5 text-sm font-semibold text-white shadow-sm shadow-emerald-950/60 hover:bg-emerald-500 disabled:opacity-60"
              >
                <FileSpreadsheet className="h-4 w-4" aria-hidden="true" />
                <span>
                  {analyzingTable ? 'Tablo Eşleştiriliyor...' : 'Tabloyu Profilimle Toplu Eşleştir'}
                </span>
              </button>
            </div>
          </form>
        )}
      </div>

      {mode === 'TEXT_PDF' && error && (
        <div role="alert" className="rounded-xl border border-rose-500/40 bg-rose-950/55 px-4 py-3 text-sm text-rose-100">
          {error}
        </div>
      )}

      {mode === 'OSYM_TABLE' && tableError && (
        <div role="alert" className="rounded-xl border border-rose-500/40 bg-rose-950/55 px-4 py-3 text-sm text-rose-100">
          {tableError}
        </div>
      )}

      {mode === 'TEXT_PDF' && result && (
        <div className="space-y-4">
          <div
            role="note"
            className="flex items-start gap-3 rounded-xl border border-amber-500/40 bg-amber-950/45 px-4 py-3 text-xs text-amber-100 sm:text-sm"
          >
            <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-amber-300" aria-hidden="true" />
            <div>
              <p className="font-bold text-amber-200">{result.source_notice}</p>
              <p className="mt-1 text-xs text-amber-100/90">
                Tespit Edilen Tarih: <strong>{result.detected_dates_label}</strong> · İncelenen
                Metin: <strong>{result.extracted_char_count} karakter</strong> · Ayrıştırılan Kadro:{' '}
                <strong>{result.position_count} adet</strong>
              </p>
            </div>
          </div>

          <details className="glass-surface rounded-xl border border-slate-700/80 p-3 text-xs text-slate-300">
            <summary className="cursor-pointer font-semibold text-slate-100">
              Metin Ön İzlemesini Göster / Gizle
            </summary>
            <pre className="mt-2 max-h-48 overflow-y-auto whitespace-pre-wrap rounded-lg bg-slate-950/80 p-3 text-[11px] text-slate-300">
              {result.extracted_text_preview}
            </pre>
          </details>

          <div className="space-y-4">
            {result.positions.map((posItem, idx) => (
              <article
                key={`${posItem.parsed.position_title}-${idx}`}
                className="glass-surface rounded-2xl border border-slate-700/80 p-5 shadow-lg shadow-slate-950/40"
              >
                <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-800 pb-3">
                  <div>
                    <p className="text-xs font-semibold text-indigo-300">
                      {result.institution_name} · {posItem.parsed.city} · {posItem.parsed.quota} Kişi
                    </p>
                    <h3 className="mt-0.5 text-base font-bold text-slate-50">
                      {posItem.parsed.position_title}
                    </h3>
                    <p className="mt-1 text-xs text-slate-300">
                      {posItem.parsed.education_level} · KPSS {posItem.parsed.score_type}{' '}
                      {posItem.parsed.min_kpss_score !== null
                        ? `(En az ${posItem.parsed.min_kpss_score})`
                        : ''}{' '}
                      · Kodlar:{' '}
                      {[...posItem.parsed.required_grad_codes, ...posItem.parsed.required_extra_codes].join(', ')}
                    </p>
                  </div>

                  <div className="flex flex-col items-end gap-1.5">
                    <span
                      className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-bold ring-1 ${
                        posItem.eligibility_status === 'ELIGIBLE'
                          ? 'bg-emerald-500/20 text-emerald-200 ring-emerald-500/40'
                          : posItem.eligibility_status === 'CONDITIONAL_CHECK'
                            ? 'bg-amber-500/20 text-amber-200 ring-amber-500/40'
                            : 'bg-rose-500/20 text-rose-200 ring-rose-500/40'
                      }`}
                    >
                      {posItem.eligibility_status === 'ELIGIBLE' ? (
                        <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400" aria-hidden="true" />
                      ) : posItem.eligibility_status === 'CONDITIONAL_CHECK' ? (
                        <AlertTriangle className="h-3.5 w-3.5 text-amber-300" aria-hidden="true" />
                      ) : (
                        <XCircle className="h-3.5 w-3.5 text-rose-400" aria-hidden="true" />
                      )}
                      <span>
                        {posItem.eligibility_status === 'ELIGIBLE'
                          ? 'Uygun Görünüyor'
                          : posItem.eligibility_status === 'CONDITIONAL_CHECK'
                            ? 'Teyit Gerekli'
                            : 'Şartlar Karşılanmıyor'}
                      </span>
                    </span>
                    <div className="flex items-center gap-2 text-[11px] text-slate-300">
                      <span>Ayrıştırma Güveni: {posItem.parsed.parser_confidence}%</span>
                      <progress max={100} value={posItem.parsed.parser_confidence} className="h-1.5 w-20" />
                    </div>
                  </div>
                </div>

                {posItem.parsed.extraction_notes.length > 0 && (
                  <div className="mt-3 rounded-xl border border-slate-800 bg-slate-950/60 p-3 text-xs text-slate-300">
                    <p className="font-semibold text-slate-100">Ayrıştırıcı Şeffaflık Notları:</p>
                    <ul className="mt-1 list-disc space-y-0.5 pl-4">
                      {posItem.parsed.extraction_notes.map((n) => (
                        <li key={n}>{n}</li>
                      ))}
                    </ul>
                  </div>
                )}

                <div className="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-4">
                  {posItem.criteria.map((c) => (
                    <div
                      key={c.key}
                      className="rounded-xl border border-slate-800 bg-slate-950/70 p-2.5 text-xs"
                    >
                      <div className="flex items-center justify-between gap-1">
                        <span className="font-semibold text-slate-200">{c.label}</span>
                        <span
                          className={`rounded px-1.5 py-0.5 text-[10px] font-bold ${
                            c.status === 'PASS'
                              ? 'bg-emerald-500/20 text-emerald-200'
                              : c.status === 'FAIL'
                                ? 'bg-rose-500/20 text-rose-200'
                                : 'bg-amber-500/20 text-amber-200'
                          }`}
                        >
                          {c.status}
                        </span>
                      </div>
                      <p className="mt-1 text-[11px] text-slate-300">{c.explanation}</p>
                    </div>
                  ))}
                </div>
              </article>
            ))}
          </div>

          {result.ai_explanation && (
            <div className="glass-surface rounded-2xl border border-indigo-500/40 bg-indigo-950/35 p-5 text-xs text-slate-200">
              <h3 className="flex items-center gap-2 text-sm font-bold text-indigo-200">
                <Sparkles className="h-4 w-4 text-indigo-300" aria-hidden="true" />
                <span>Sadeleştirilmiş Ön İnceleme Özeti ({result.ai_explanation.provider})</span>
              </h3>
              <p className="mt-2">{result.ai_explanation.summary_tr}</p>
              <p className="mt-1.5 font-semibold text-slate-100">
                {result.ai_explanation.eligibility_summary_tr}
              </p>
              <p className="mt-2 text-[11px] text-slate-400">{result.ai_explanation.disclaimer}</p>
            </div>
          )}
        </div>
      )}

      {mode === 'OSYM_TABLE' && tableResult && (
        <div className="space-y-4">
          <div
            role="note"
            className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-amber-500/40 bg-amber-950/45 px-4 py-3 text-xs text-amber-100"
          >
            <div>
              <p className="font-bold text-amber-200">{tableResult.source_notice}</p>
              <p className="mt-1">
                Toplam: <strong>{tableResult.total_rows}</strong> satır · Uygun:{' '}
                <strong className="text-emerald-300">{tableResult.eligible_count}</strong> · Teyit:{' '}
                <strong className="text-amber-200">{tableResult.conditional_count}</strong> · Uygun Değil:{' '}
                <strong className="text-rose-300">{tableResult.ineligible_count}</strong>
              </p>
            </div>

            <label className="flex cursor-pointer items-center gap-2 rounded-lg border border-slate-700 bg-slate-950/80 px-3 py-1.5 text-xs text-slate-100">
              <input
                type="checkbox"
                checked={onlyEligibleRows}
                onChange={(e) => setOnlyEligibleRows(e.target.checked)}
                className="h-4 w-4 rounded border-slate-600 bg-slate-900"
              />
              <span>Sadece Başvurabileceklerim</span>
            </label>
          </div>

          <div
            tabIndex={0}
            role="region"
            aria-labelledby={tableCaptionId}
            className="table-wrapper glass-surface rounded-2xl border border-slate-700/80 bg-slate-950/70"
          >
            <table className="responsive-table text-left text-xs text-slate-200">
              <caption id={tableCaptionId} className="visually-hidden">
                ÖSYM kılavuz tablosu toplu eşleştirme sonuçları
              </caption>
              <thead>
                <tr className="border-b border-slate-700 text-slate-300">
                  <th scope="col" className="px-3 py-3 font-bold">Kadro &amp; Kurum</th>
                  <th scope="col" className="px-3 py-3 font-bold">Unvan &amp; Şehir</th>
                  <th scope="col" className="px-3 py-3 font-bold">KPSS &amp; Kodlar</th>
                  <th scope="col" className="px-3 py-3 font-bold">Geçmiş Taban Farkı</th>
                  <th scope="col" className="px-3 py-3 font-bold">Durum</th>
                  <th scope="col" className="px-3 py-3 font-bold">Uyum</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800">
                {filteredTableRows.map((row, idx) => (
                  <tr key={`${row.kadro_kodu}-${idx}`}>
                    <th scope="row" className="px-3 py-2.5 font-semibold text-slate-100">
                      <span className="block text-[11px] font-bold text-indigo-300">
                        {row.kadro_kodu}
                      </span>
                      <span>{row.institution_name}</span>
                    </th>
                    <td data-label="Unvan & Şehir" className="px-3 py-2.5">
                      <span className="font-semibold text-slate-100">{row.position_title}</span>
                      <span className="block text-[11px] text-slate-400">
                        {row.city} · {row.quota} Kişi
                      </span>
                    </td>
                    <td data-label="KPSS & Kodlar" className="px-3 py-2.5">
                      <span>
                        {row.education_level} · {row.score_type}
                      </span>
                      <span className="block text-[11px] text-indigo-200">
                        {[...row.required_grad_codes, ...row.required_extra_codes].join(', ')}
                      </span>
                    </td>
                    <td data-label="Geçmiş Taban" className="px-3 py-2.5">
                      {row.historical_cutoff_score !== null ? (
                        <div>
                          <span className="font-semibold text-slate-100">
                            {row.historical_cutoff_score.toFixed(2)} (
                            {(row.score_delta ?? 0) >= 0 ? '+' : ''}
                            {(row.score_delta ?? 0).toFixed(2)})
                          </span>
                          <span className="block text-[11px] text-slate-400">Referans taban</span>
                        </div>
                      ) : (
                        <span className="text-slate-400">—</span>
                      )}
                    </td>
                    <td data-label="Durum" className="px-3 py-2.5">
                      <span
                        className={`inline-block rounded-full px-2.5 py-0.5 font-bold ${
                          row.eligibility_status === 'ELIGIBLE'
                            ? 'bg-emerald-500/20 text-emerald-200'
                            : row.eligibility_status === 'CONDITIONAL_CHECK'
                              ? 'bg-amber-500/20 text-amber-200'
                              : 'bg-rose-500/20 text-rose-200'
                        }`}
                      >
                        {row.eligibility_status === 'ELIGIBLE'
                          ? 'Uygun'
                          : row.eligibility_status === 'CONDITIONAL_CHECK'
                            ? 'Teyit'
                            : 'Uygun Değil'}
                      </span>
                      {row.ineligibility_reasons.length > 0 && (
                        <span className="mt-1 block text-[11px] text-rose-200">
                          {row.ineligibility_reasons[0]}
                        </span>
                      )}
                    </td>
                    <td data-label="Uyum Skoru" className="px-3 py-2.5">
                      <div className="flex items-center gap-2">
                        <progress max={100} value={row.match_score} className="h-2 w-16" />
                        <span className="font-bold text-slate-100">{row.match_score}</span>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </section>
  );
}
