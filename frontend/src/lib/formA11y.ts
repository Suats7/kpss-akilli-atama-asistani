/**
 * Native :user-invalid ile aria-invalid, dinamik aria-describedby ve sayfa düzeyinde
 * tek bir aria-live="polite" duyurucuyu senkronize eder.
 */
export function initAccessibleFormValidation(root: HTMLElement | Document = document): () => void {
  const supportsUserInvalid =
    typeof CSS !== 'undefined' &&
    typeof CSS.supports === 'function' &&
    CSS.supports('selector(:user-invalid)');

  const announcer = document.createElement('div');
  announcer.setAttribute('aria-live', 'polite');
  announcer.className = 'visually-hidden';
  document.body.append(announcer);

  let announceTimer: number | undefined;
  let announcedField: Element | null = null;
  const flagged = new WeakSet<Element>();
  const announced = new WeakSet<Element>();
  const dirtyFallback = new WeakMap<Element, { interacted: boolean; blurred: boolean }>();

  const linkError = (el: HTMLElement, shown: boolean) => {
    const errorId = el.dataset.error;
    if (!errorId) return;
    const ids = (el.getAttribute('aria-describedby') || '')
      .split(/\s+/)
      .filter((id) => id && id !== errorId);
    if (shown) {
      ids.push(errorId);
    }
    if (ids.length > 0) {
      el.setAttribute('aria-describedby', ids.join(' '));
    } else {
      el.removeAttribute('aria-describedby');
    }
  };

  const spokenText = (node: HTMLElement): string => {
    const copy = node.cloneNode(true) as HTMLElement;
    copy.querySelectorAll('[aria-hidden="true"]').forEach((n) => n.remove());
    copy.querySelectorAll('[role="img"][aria-label]').forEach((n) => {
      n.replaceWith(`${n.getAttribute('aria-label')}: `);
    });
    return (copy.textContent || '').replace(/\s+/g, ' ').trim();
  };

  const announceError = (el: HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement) => {
    const errorId = el.dataset.error;
    if (!errorId) return;
    const errorEl = document.getElementById(errorId);
    if (!errorEl) return;
    const firstLabel = el.labels?.[0];
    const labelText = firstLabel ? `${spokenText(firstLabel)}: ` : '';
    window.clearTimeout(announceTimer);
    announcer.textContent = '';
    announcedField = el;
    announceTimer = window.setTimeout(() => {
      announcer.textContent = `${labelText}${spokenText(errorEl)}`;
    }, 500);
  };

  const isFieldUserInvalid = (el: HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement): boolean => {
    if (supportsUserInvalid) {
      try {
        return el.matches(':user-invalid');
      } catch {
        // fallback below
      }
    }
    const state = dirtyFallback.get(el);
    return Boolean(state?.interacted && state?.blurred && !el.validity.valid);
  };

  const syncAria = (target: EventTarget | null, announce = false) => {
    if (!(target instanceof HTMLInputElement || target instanceof HTMLSelectElement || target instanceof HTMLTextAreaElement)) {
      return;
    }
    const invalid = isFieldUserInvalid(target);
    if (!supportsUserInvalid) {
      const state = dirtyFallback.get(target);
      if (state?.interacted && state?.blurred) {
        target.classList.toggle('user-invalid-fallback', !target.validity.valid);
        target.classList.toggle('user-valid-fallback', target.validity.valid);
      }
    }

    if (invalid) {
      if (announce && !announced.has(target)) {
        announceError(target);
        announced.add(target);
      }
      target.setAttribute('aria-invalid', 'true');
      linkError(target, true);
      flagged.add(target);
    } else if (flagged.has(target) || target.getAttribute('aria-invalid') !== 'true') {
      target.setAttribute('aria-invalid', 'false');
      linkError(target, false);
      flagged.delete(target);
      announced.delete(target);
      if (announcedField === target) {
        window.clearTimeout(announceTimer);
        announcer.textContent = '';
      }
    }
  };

  root.querySelectorAll('input, select, textarea').forEach((el) => {
    if (!el.hasAttribute('aria-invalid')) {
      el.setAttribute('aria-invalid', 'false');
    }
  });

  const onBlur = (e: Event) => {
    if (!supportsUserInvalid && e.target instanceof Element) {
      const st = dirtyFallback.get(e.target) || { interacted: false, blurred: false };
      st.blurred = true;
      dirtyFallback.set(e.target, st);
    }
    syncAria(e.target, true);
  };

  const onInput = (e: Event) => {
    if (!supportsUserInvalid && e.target instanceof Element) {
      const st = dirtyFallback.get(e.target) || { interacted: false, blurred: false };
      st.interacted = true;
      dirtyFallback.set(e.target, st);
    }
    if (e.target instanceof Element && e.target.hasAttribute('aria-invalid')) {
      syncAria(e.target, false);
    }
  };

  const onChange = (e: Event) => {
    if (!supportsUserInvalid && e.target instanceof Element) {
      dirtyFallback.set(e.target, { interacted: true, blurred: true });
    }
    syncAria(e.target, true);
  };

  const onInvalid = (e: Event) => {
    if (e.target instanceof Element) {
      if (!supportsUserInvalid) {
        dirtyFallback.set(e.target, { interacted: true, blurred: true });
      }
      announced.add(e.target);
    }
    syncAria(e.target, false);
  };

  const onReset = (e: Event) => {
    const form = e.target;
    if (!(form instanceof HTMLFormElement)) return;
    window.setTimeout(() => {
      Array.from(form.elements).forEach((el) => {
        dirtyFallback.delete(el);
        el.classList.remove('user-invalid-fallback', 'user-valid-fallback');
        syncAria(el, false);
      });
    });
  };

  root.addEventListener('blur', onBlur, true);
  root.addEventListener('input', onInput);
  root.addEventListener('change', onChange, true);
  root.addEventListener('invalid', onInvalid, true);
  root.addEventListener('reset', onReset, true);

  return () => {
    window.clearTimeout(announceTimer);
    announcer.remove();
    root.removeEventListener('blur', onBlur, true);
    root.removeEventListener('input', onInput);
    root.removeEventListener('change', onChange, true);
    root.removeEventListener('invalid', onInvalid, true);
    root.removeEventListener('reset', onReset, true);
  };
}
