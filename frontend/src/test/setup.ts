import '@testing-library/jest-dom/vitest';
import { Temporal } from 'temporal-polyfill';

const g = globalThis as { Temporal?: typeof Temporal };
if (typeof g.Temporal === 'undefined') {
  g.Temporal = Temporal;
}

if (typeof HTMLDialogElement !== 'undefined') {
  if (!HTMLDialogElement.prototype.showModal) {
    HTMLDialogElement.prototype.showModal = function showModal() {
      this.setAttribute('open', '');
    };
  }
  if (!HTMLDialogElement.prototype.close) {
    HTMLDialogElement.prototype.close = function close() {
      this.removeAttribute('open');
      this.dispatchEvent(new Event('close'));
    };
  }
}
