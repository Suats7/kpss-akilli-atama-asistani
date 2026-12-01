import { Eye, EyeOff, Lock, X } from 'lucide-react';
import { useEffect, useId, useRef, useState } from 'react';
import { apiClient } from '../lib/api';
import { attachDialogLightDismissFallback } from '../lib/security';
import type { User } from '../types/kpss';

interface AuthModalProps {
  open: boolean;
  onClose: () => void;
  onSuccess: (user: User) => void;
}

export function AuthModal({ open, onClose, onSuccess }: AuthModalProps) {
  const dialogRef = useRef<HTMLDialogElement | null>(null);
  const titleId = useId();
  const [mode, setMode] = useState<'login' | 'register'>('login');
  const [email, setEmail] = useState('');
  const [fullName, setFullName] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;

    const cleanupFallback = attachDialogLightDismissFallback(dialog);
    const onDialogClose = () => {
      dialog.returnValue = '';
      onClose();
    };
    dialog.addEventListener('close', onDialogClose);

    if (open && !dialog.open) {
      setError(null);
      dialog.showModal();
    } else if (!open && dialog.open) {
      dialog.close();
    }

    return () => {
      cleanupFallback();
      dialog.removeEventListener('close', onDialogClose);
    };
  }, [open, onClose]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      const res =
        mode === 'login'
          ? await apiClient.login({ email, password })
          : await apiClient.register({ email, full_name: fullName, password });
      setPassword('');
      onSuccess(res.user);
      dialogRef.current?.close();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Kimlik doğrulama başarısız oldu.');
    } finally {
      setSubmitting(false);
    }
  };

  const inputClass =
    'w-full rounded-lg border border-slate-600/90 bg-slate-950/85 px-3 py-2 text-slate-100 placeholder:text-slate-400';

  return (
    <dialog
      ref={dialogRef}
      {...({ closedby: 'any' } as Record<string, string>)}
      aria-labelledby={titleId}
      className="w-full max-w-md rounded-2xl shadow-2xl"
    >
      <div className="glass-surface rounded-2xl border border-slate-700/80 p-6 text-slate-100">
        <div className="flex items-center justify-between border-b border-slate-800 pb-3">
          <h1 id={titleId} className="flex items-center gap-2 text-lg font-bold text-slate-50">
            <Lock className="h-5 w-5 text-indigo-400" aria-hidden="true" />
            <span>{mode === 'login' ? 'Hesabınıza Giriş Yapın' : 'Yeni Aday Hesabı Oluşturun'}</span>
          </h1>
          <button
            type="button"
            onClick={() => dialogRef.current?.close()}
            aria-label="Giriş penceresini kapat"
            className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-slate-700 bg-slate-900 text-slate-300 hover:bg-slate-800 hover:text-white"
          >
            <X className="h-5 w-5" aria-hidden="true" />
          </button>
        </div>

        <div className="mt-4 grid grid-cols-2 gap-2 rounded-xl border border-slate-800 bg-slate-950/80 p-1">
          <button
            type="button"
            onClick={() => {
              setMode('login');
              setError(null);
            }}
            className={`rounded-lg py-2 text-xs font-semibold ${
              mode === 'login'
                ? 'bg-indigo-600 text-white shadow-xs'
                : 'text-slate-300 hover:text-white'
            }`}
          >
            Giriş Yap
          </button>
          <button
            type="button"
            onClick={() => {
              setMode('register');
              setError(null);
            }}
            className={`rounded-lg py-2 text-xs font-semibold ${
              mode === 'register'
                ? 'bg-indigo-600 text-white shadow-xs'
                : 'text-slate-300 hover:text-white'
            }`}
          >
            Kayıt Ol
          </button>
        </div>

        <form onSubmit={handleSubmit} className="mt-4 space-y-4">
          {mode === 'register' && (
            <div className="field flex flex-col gap-1">
              <label htmlFor="auth-fullname" className="text-sm font-semibold text-slate-100">
                Ad Soyad
              </label>
              <input
                id="auth-fullname"
                name="full_name"
                type="text"
                autoComplete="name"
                required
                minLength={2}
                data-error="auth-fullname-error"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                className={inputClass}
              />
              <div id="auth-fullname-error" className="error-msg">
                En az 2 karakter ad soyad giriniz.
              </div>
            </div>
          )}

          <div className="field flex flex-col gap-1">
            <label htmlFor="auth-email" className="text-sm font-semibold text-slate-100">
              E-posta Adresi
            </label>
            <span id="auth-email-hint" className="text-xs text-slate-300">
              Örnek: aday@ornek.com
            </span>
            <input
              id="auth-email"
              name="email"
              type="email"
              autoComplete="username"
              autoCorrect="off"
              autoCapitalize="none"
              spellCheck={false}
              required
              aria-describedby="auth-email-hint"
              data-error="auth-email-error"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className={inputClass}
            />
            <div id="auth-email-error" className="error-msg">
              Geçerli bir e-posta adresi giriniz.
            </div>
          </div>

          <div className="field flex flex-col gap-1">
            <div className="flex items-center justify-between">
              <label htmlFor="auth-password" className="text-sm font-semibold text-slate-100">
                Parola
              </label>
              <button
                type="button"
                aria-pressed={showPassword}
                aria-label={showPassword ? 'Parolayı gizle' : 'Parolayı göster'}
                onClick={() => setShowPassword((prev) => !prev)}
                className="inline-flex min-h-0 items-center gap-1 rounded px-2 py-1 text-xs font-medium text-indigo-300 hover:bg-indigo-500/20"
              >
                {showPassword ? (
                  <>
                    <EyeOff className="h-3.5 w-3.5" aria-hidden="true" />
                    <span>Gizle</span>
                  </>
                ) : (
                  <>
                    <Eye className="h-3.5 w-3.5" aria-hidden="true" />
                    <span>Göster</span>
                  </>
                )}
              </button>
            </div>
            {mode === 'register' && (
              <ul id="auth-password-rules" className="rules-list list-disc pl-4 text-xs text-slate-300">
                <li>En az 10 karakter</li>
                <li>Büyük harf, küçük harf, rakam ve özel karakter içermeli</li>
              </ul>
            )}
            <input
              id="auth-password"
              name="password"
              type={showPassword ? 'text' : 'password'}
              autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
              required
              minLength={mode === 'register' ? 10 : 1}
              pattern={
                mode === 'register'
                  ? '(?=.*\\d)(?=.*[a-z])(?=.*[A-Z])(?=.*[\\W_]).{10,}'
                  : undefined
              }
              aria-describedby={mode === 'register' ? 'auth-password-rules' : undefined}
              data-error="auth-password-error"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className={inputClass}
            />
            <div id="auth-password-error" className="error-msg">
              Parola yukarıdaki güvenlik kurallarını karşılamalıdır.
            </div>
          </div>

          {error && (
            <p
              role="alert"
              className="rounded-lg border border-rose-500/35 bg-rose-950/55 px-3 py-2 text-xs font-medium text-rose-200"
            >
              {error}
            </p>
          )}

          <button
            type="submit"
            disabled={submitting}
            className="w-full rounded-xl bg-indigo-600 px-4 py-3 text-sm font-semibold text-white shadow-md shadow-indigo-950/60 hover:bg-indigo-500 disabled:opacity-60"
          >
            {submitting
              ? 'İşleniyor...'
              : mode === 'login'
                ? 'Güvenli Giriş Yap'
                : 'Hesap Oluştur'}
          </button>

          <p className="text-center text-[11px] text-slate-400">
            Oturumlar HttpOnly çerez + CSRF koruması ile saklanır; tarayıcı deposuna belirteç yazılmaz.
          </p>
        </form>
      </div>
    </dialog>
  );
}
