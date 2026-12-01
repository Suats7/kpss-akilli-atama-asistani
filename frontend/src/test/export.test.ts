import { describe, expect, it } from 'vitest';
import { buildIcsCalendar, buildPreferencesCsv, sanitizeCsvCell } from '../lib/export';

describe('export yardımcıları (.ics ve .csv)', () => {
  it('RFC 5545 uyumlu VCALENDAR ve VALARM hatırlatıcıları üretir', () => {
    const ics = buildIcsCalendar([
      {
        id: 'app-1',
        priority_rank: 1,
        position_title: 'Elektrik-Elektronik Mühendisi',
        institution_name: 'T.C. Enerji Bakanlığı',
        city: 'Ankara',
        score_type: 'P3',
        status_label: 'Planlandı',
        application_start: '2026-12-01T09:00:00Z',
        application_end: '2026-12-20T17:00:00Z',
        source_url: 'https://isealimkariyerkapisi.cbiko.gov.tr/',
      },
    ]);

    expect(ics).toContain('BEGIN:VCALENDAR\r\n');
    expect(ics).toContain('BEGIN:VEVENT\r\n');
    expect(ics).toContain('TRIGGER:-PT48H\r\n');
    expect(ics).toContain('TRIGGER:-PT6H\r\n');
    expect(ics).toContain('https://isealimkariyerkapisi.cbiko.gov.tr/');
  });

  it('CSV formül enjeksiyonunu engeller ve UTF-8 BOM ekler', () => {
    expect(sanitizeCsvCell('=CMD("calc")')).toBe('"\'=CMD(""calc"")"');
    expect(sanitizeCsvCell('+SUM(A1:A2)')).toBe('"\'+SUM(A1:A2)"');
    expect(sanitizeCsvCell('-100')).toBe('"\'-100"');
    expect(sanitizeCsvCell('@malicious')).toBe('"\'@malicious"');

    const csv = buildPreferencesCsv([
      {
        priority_rank: 1,
        status_label: 'Planlandı',
        institution_name: 'Örnek Kurum',
        position_title: 'Mühendis',
        city: 'Ankara',
        score_type: 'P3',
        min_kpss_score: 65,
        eligibility_label: 'Uygun',
        application_start: '01.12.2026',
        application_end: '20.12.2026',
        checklist_done: 2,
        checklist_total: 5,
        notes: '=2+2',
        source_url: 'https://www.osym.gov.tr',
      },
    ]);
    expect(csv.startsWith('\uFEFF')).toBe(true);
    expect(csv).toContain('"\'=2+2"');
  });
});
