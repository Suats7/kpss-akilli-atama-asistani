import { getSafeOfficialHref } from './security';

export interface CalendarExportRow {
  id: string;
  priority_rank: number;
  position_title: string;
  institution_name: string;
  city: string;
  score_type: string;
  status_label: string;
  application_start: string;
  application_end: string;
  source_url: string;
}

export interface CsvExportRow {
  priority_rank: number;
  status_label: string;
  institution_name: string;
  position_title: string;
  city: string;
  score_type: string;
  min_kpss_score: number | null;
  eligibility_label: string;
  application_start: string;
  application_end: string;
  checklist_done: number;
  checklist_total: number;
  notes: string;
  source_url: string;
}

function escapeIcsText(value: string): string {
  return value
    .replace(/\\/g, '\\\\')
    .replace(/\r?\n/g, '\\n')
    .replace(/,/g, '\\,')
    .replace(/;/g, '\\;');
}

function formatIcsUtc(isoDate: string): string {
  const dt = new Date(isoDate);
  if (Number.isNaN(dt.getTime())) {
    return '20261231T170000Z';
  }
  return dt
    .toISOString()
    .replace(/[-:]/g, '')
    .replace(/\.\d{3}Z$/, 'Z');
}

export function buildIcsCalendar(rows: CalendarExportRow[]): string {
  const nowIso = new Date().toISOString();
  const lines = [
    'BEGIN:VCALENDAR',
    'VERSION:2.0',
    'PRODID:-//KPSS Akilli Atama Asistani//TR',
    'CALSCALE:GREGORIAN',
    'METHOD:PUBLISH',
  ];

  for (const row of rows) {
    const endDt = new Date(row.application_end);
    const startMs = Number.isNaN(endDt.getTime()) ? Date.now() : endDt.getTime() - 60 * 60 * 1000;
    const startIso = new Date(startMs).toISOString();
    const safeUrl = getSafeOfficialHref(row.source_url);
    const summary = `[Son Başvuru] #${row.priority_rank} ${row.position_title}`;
    const desc =
      `Tercih Sırası: #${row.priority_rank} | Durum: ${row.status_label}\n` +
      `Kurum: ${row.institution_name}\nKPSS: ${row.score_type}\nResmî Kaynak: ${safeUrl}`;

    lines.push(
      'BEGIN:VEVENT',
      `UID:kpss-tercih-${row.id}@kpss-asistan`,
      `DTSTAMP:${formatIcsUtc(nowIso)}`,
      `DTSTART:${formatIcsUtc(startIso)}`,
      `DTEND:${formatIcsUtc(row.application_end)}`,
      `SUMMARY:${escapeIcsText(summary)}`,
      `LOCATION:${escapeIcsText(`${row.city} - ${row.institution_name}`)}`,
      `DESCRIPTION:${escapeIcsText(desc)}`,
      `URL:${safeUrl}`,
      'BEGIN:VALARM',
      'ACTION:DISPLAY',
      'TRIGGER:-PT48H',
      `DESCRIPTION:${escapeIcsText(`48 saat kaldı: ${row.position_title}`)}`,
      'END:VALARM',
      'BEGIN:VALARM',
      'ACTION:DISPLAY',
      'TRIGGER:-PT6H',
      `DESCRIPTION:${escapeIcsText(`Son 6 saat: ${row.position_title}`)}`,
      'END:VALARM',
      'END:VEVENT',
    );
  }

  lines.push('END:VCALENDAR');
  return `${lines.join('\r\n')}\r\n`;
}

/** CSV formül enjeksiyonuna (=, +, -, @) karşı hücreyi güvenli biçimde kaçışlar. */
export function sanitizeCsvCell(raw: string | number | null | undefined): string {
  if (raw === null || raw === undefined) return '""';
  let text = String(raw).replace(/\r?\n/g, ' ');
  if (/^[=+\-@\t\r]/.test(text)) {
    text = `'${text}`;
  }
  const escaped = text.replace(/"/g, '""');
  return `"${escaped}"`;
}

export function buildPreferencesCsv(rows: CsvExportRow[]): string {
  const headers = [
    'Öncelik Sırası',
    'Durum',
    'Kurum',
    'Kadro',
    'Şehir',
    'Puan Türü',
    'Taban Puan',
    'Uygunluk',
    'Başlangıç',
    'Bitiş',
    'Belge Hazırlığı',
    'Notlar',
    'Resmî Bağlantı',
  ];

  const lines = [headers.map((h) => sanitizeCsvCell(h)).join(';')];
  for (const r of rows) {
    lines.push(
      [
        `#${r.priority_rank}`,
        r.status_label,
        r.institution_name,
        r.position_title,
        r.city,
        r.score_type,
        r.min_kpss_score !== null ? r.min_kpss_score.toFixed(2) : 'Taban yok',
        r.eligibility_label,
        r.application_start,
        r.application_end,
        `${r.checklist_done}/${r.checklist_total}`,
        r.notes,
        getSafeOfficialHref(r.source_url),
      ]
        .map((c) => sanitizeCsvCell(c))
        .join(';'),
    );
  }
  return `\uFEFF${lines.join('\r\n')}\r\n`;
}

export function downloadTextFile(filename: string, content: string, mimeType: string): void {
  const blob = new Blob([content], { type: mimeType });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement('a');
  anchor.href = url;
  anchor.download = filename;
  anchor.rel = 'noopener';
  document.body.appendChild(anchor);
  anchor.click();
  document.body.removeChild(anchor);
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}
