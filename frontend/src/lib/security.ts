const ALLOWED_OFFICIAL_EXACT_HOSTS = new Set([
  'osym.gov.tr',
  'www.osym.gov.tr',
  'ais.osym.gov.tr',
  'kariyerkapisi.gov.tr',
  'www.kariyerkapisi.gov.tr',
  'kariyerkapisi.cbiko.gov.tr',
  'isealimkariyerkapisi.cbiko.gov.tr',
  'resmigazete.gov.tr',
  'www.resmigazete.gov.tr',
  'iskur.gov.tr',
  'www.iskur.gov.tr',
  'esube.iskur.gov.tr',
]);

const ALLOWED_SUFFIXES = ['.gov.tr', '.edu.tr', '.bel.tr'];

/**
 * Dış bağlantıların yalnızca HTTPS protokolü ve Türkiye resmî kurum uzantıları
 * (.gov.tr / .edu.tr / .bel.tr) taşımasını doğrular.
 */
export function isSafeOfficialUrl(rawUrl: string): boolean {
  try {
    const parsed = new URL(rawUrl);
    if (parsed.protocol !== 'https:') {
      return false;
    }
    const host = parsed.hostname.toLowerCase();
    if (ALLOWED_OFFICIAL_EXACT_HOSTS.has(host)) {
      return true;
    }
    return ALLOWED_SUFFIXES.some((suffix) => host.endsWith(suffix) && host.length > suffix.length);
  } catch {
    return false;
  }
}

export function getSafeOfficialHref(rawUrl: string): string {
  return isSafeOfficialUrl(rawUrl) ? rawUrl : 'https://www.kariyerkapisi.gov.tr/';
}

export function isSafariLightDismissFallbackNeeded(): boolean {
  return typeof HTMLDialogElement !== 'undefined' && !('closedBy' in HTMLDialogElement.prototype);
}

/**
 * Safari veya closedby desteklemeyen tarayıcılarda <dialog closedby="any">
 * davranışı için pointer sınır kontrolü (pressedOutside && releasedOutside).
 */
export function attachDialogLightDismissFallback(dialog: HTMLDialogElement): () => void {
  if (!isSafariLightDismissFallbackNeeded()) {
    return () => {};
  }

  let pressedOutside = false;
  const isOutside = (e: PointerEvent): boolean => {
    const rect = dialog.getBoundingClientRect();
    return (
      e.clientX < rect.left ||
      e.clientX > rect.right ||
      e.clientY < rect.top ||
      e.clientY > rect.bottom
    );
  };

  const onDown = (e: PointerEvent) => {
    if (e.target === dialog) {
      pressedOutside = isOutside(e);
    } else {
      pressedOutside = false;
    }
  };

  const onUp = (e: PointerEvent) => {
    if (pressedOutside && isOutside(e)) {
      dialog.close();
    }
    pressedOutside = false;
  };

  dialog.addEventListener('pointerdown', onDown);
  dialog.addEventListener('pointerup', onUp);

  return () => {
    dialog.removeEventListener('pointerdown', onDown);
    dialog.removeEventListener('pointerup', onUp);
  };
}
