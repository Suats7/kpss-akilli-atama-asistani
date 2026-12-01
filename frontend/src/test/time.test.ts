import { describe, expect, it } from 'vitest';
import { isSafeOfficialUrl } from '../lib/security';
import { calculateApplicationRemaining } from '../lib/time';

describe('Temporal zaman farkı ve resmî URL güvenliği', () => {
  it('aktif ilan için Europe/Istanbul kalan süresini hesaplar', () => {
    const res = calculateApplicationRemaining(
      '2026-11-28T09:00:00Z',
      '2026-12-03T15:00:00Z',
      '2026-11-30T12:00:00Z',
    );
    expect(res.isExpired).toBe(false);
    expect(res.isUrgent).toBe(true);
    expect(res.label).toContain('Son');
  });

  it('süresi dolmuş ilanı doğru işaretler', () => {
    const res = calculateApplicationRemaining(
      '2026-10-01T00:00:00Z',
      '2026-10-15T20:59:00Z',
      '2026-11-30T12:00:00Z',
    );
    expect(res.isExpired).toBe(true);
    expect(res.label).toBe('Başvuru süresi doldu');
  });

  it('ofsetsiz SQLite ISO tarih metinlerini çökmeden UTC kabul edip hesaplar', () => {
    const res = calculateApplicationRemaining(
      '2026-11-28T12:31:08.021026',
      '2026-12-03T15:00:00.000000',
      '2026-11-30T12:00:00',
    );
    expect(res.isExpired).toBe(false);
    expect(res.isUrgent).toBe(true);
    expect(res.label).toContain('Son');
  });

  it('sadece resmî https (.gov.tr/.edu.tr/.bel.tr) adreslerine izin verir', () => {
    expect(isSafeOfficialUrl('https://www.osym.gov.tr/TR,8797/duyurular.html')).toBe(true);
    expect(isSafeOfficialUrl('https://isealimkariyerkapisi.cbiko.gov.tr/')).toBe(true);
    expect(isSafeOfficialUrl('http://www.osym.gov.tr/')).toBe(false);
    expect(isSafeOfficialUrl('javascript:alert(1)')).toBe(false);
    expect(isSafeOfficialUrl('https://evil.example.com/osym.gov.tr')).toBe(false);
  });
});
