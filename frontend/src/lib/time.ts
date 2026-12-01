import type { Temporal as TemporalNamespace } from 'temporal-polyfill';

const TR_TIMEZONE = 'Europe/Istanbul';
const HAS_TZ_SUFFIX_RE = /(?:Z|[+-]\d{2}:?\d{2})$/i;

type TemporalGlobal = typeof TemporalNamespace;

function getTemporal(): TemporalGlobal {
  const candidate = (globalThis as { Temporal?: TemporalGlobal }).Temporal;
  if (!candidate) {
    throw new Error('Temporal API henüz yüklenmedi.');
  }
  return candidate;
}

export async function ensureTemporalLoaded(): Promise<void> {
  const g = globalThis as { Temporal?: TemporalGlobal };
  if (typeof g.Temporal === 'undefined') {
    const mod = await import('temporal-polyfill');
    g.Temporal = mod.Temporal;
  }
}

function parseIsoToIstanbulZdt(
  isoString: string,
  T: TemporalGlobal,
): ReturnType<TemporalGlobal['Instant']['prototype']['toZonedDateTimeISO']> {
  const trimmed = isoString.trim();
  if (HAS_TZ_SUFFIX_RE.test(trimmed)) {
    return T.Instant.from(trimmed).toZonedDateTimeISO(TR_TIMEZONE);
  }
  // Ofsetsiz ISO zaman damgasını UTC varsayıp Europe/Istanbul dilimine çevir
  return T.PlainDateTime.from(trimmed).toZonedDateTime('UTC').withTimeZone(TR_TIMEZONE);
}

export interface DeadlineDifferential {
  label: string;
  isUrgent: boolean;
  isExpired: boolean;
  isoDuration: string;
}

/**
 * Temporal.ZonedDateTime ve Temporal.Duration kullanarak Europe/Istanbul saat
 * dilimine göre başvuru bitiş tarihine kalan süreyi DST güvenli hesaplar.
 */
export function calculateApplicationRemaining(
  applicationStartIso: string,
  applicationEndIso: string,
  nowIso?: string,
): DeadlineDifferential {
  try {
    const T = getTemporal();
    const now = nowIso
      ? parseIsoToIstanbulZdt(nowIso, T)
      : T.Now.zonedDateTimeISO(TR_TIMEZONE);
    const start = parseIsoToIstanbulZdt(applicationStartIso, T);
    const end = parseIsoToIstanbulZdt(applicationEndIso, T);

    const untilStart = now.until(start, { largestUnit: 'day', smallestUnit: 'minute' });
    if (untilStart.sign > 0) {
      return {
        label: `${formatDurationTr(untilStart)} sonra başlayacak`,
        isUrgent: false,
        isExpired: false,
        isoDuration: untilStart.toString(),
      };
    }

    const remaining = now.until(end, { largestUnit: 'day', smallestUnit: 'minute' });
    if (remaining.sign <= 0) {
      return {
        label: 'Başvuru süresi doldu',
        isUrgent: false,
        isExpired: true,
        isoDuration: remaining.toString(),
      };
    }

    const totalDays = remaining.days;
    return {
      label: `Son ${formatDurationTr(remaining)}`,
      isUrgent: totalDays <= 5,
      isExpired: false,
      isoDuration: remaining.toString(),
    };
  } catch {
    return {
      label: 'Takvim bilgisi ilan sayfasında',
      isUrgent: false,
      isExpired: false,
      isoDuration: 'P0D',
    };
  }
}

function formatDurationTr(duration: ReturnType<TemporalGlobal['Duration']['from']>): string {
  const days = Math.abs(duration.days);
  const hours = Math.abs(duration.hours);
  const minutes = Math.abs(duration.minutes);

  if (typeof Intl !== 'undefined' && 'DurationFormat' in Intl) {
    try {
      const df = new (
        Intl as unknown as {
          DurationFormat: new (
            locale: string,
            opts: { style: string },
          ) => { format: (d: unknown) => string };
        }
      ).DurationFormat('tr-TR', { style: 'long' });
      const trimmed = days > 0 ? { days, hours } : hours > 0 ? { hours, minutes } : { minutes };
      const formatted = df.format(trimmed);
      if (formatted) {
        return formatted;
      }
    } catch {
      // Fallback below
    }
  }

  if (days > 0) {
    return hours > 0 ? `${days} gün ${hours} saat` : `${days} gün`;
  }
  if (hours > 0) {
    return `${hours} saat ${minutes} dakika`;
  }
  return `${Math.max(1, minutes)} dakika`;
}

function normalizeUtcIsoForDate(isoString: string): string {
  const trimmed = isoString.trim();
  return HAS_TZ_SUFFIX_RE.test(trimmed) ? trimmed : `${trimmed}Z`;
}

export function formatTrDateTime(isoString: string | null | undefined): string {
  if (!isoString) {
    return 'Henüz kontrol edilmedi';
  }
  try {
    const date = new Date(normalizeUtcIsoForDate(isoString));
    return new Intl.DateTimeFormat('tr-TR', {
      dateStyle: 'medium',
      timeStyle: 'short',
      timeZone: TR_TIMEZONE,
    }).format(date);
  } catch {
    return isoString;
  }
}

export function formatTrDate(isoString: string): string {
  try {
    const date = new Date(normalizeUtcIsoForDate(isoString));
    return new Intl.DateTimeFormat('tr-TR', {
      day: '2-digit',
      month: '2-digit',
      year: 'numeric',
      timeZone: TR_TIMEZONE,
    }).format(date);
  } catch {
    return isoString;
  }
}
