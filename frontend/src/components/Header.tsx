import { Bell, LogIn, LogOut, ShieldCheck, UserCheck } from 'lucide-react';
import type { User } from '../types/kpss';

interface HeaderProps {
  user: User | null;
  unreadNotificationsCount: number;
  onOpenNotifications: () => void;
  onOpenAuth: () => void;
  onLogout: () => void;
}

export function Header({
  user,
  unreadNotificationsCount,
  onOpenNotifications,
  onOpenAuth,
  onLogout,
}: HeaderProps) {
  return (
    <header className="sticky top-0 z-20 border-b border-slate-800/80 bg-slate-950/80 backdrop-blur-xl">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-4 py-3 sm:px-6">
        <div className="flex items-center gap-3">
          <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-gradient-to-br from-indigo-600 to-emerald-600 text-white shadow-md shadow-indigo-950/60 ring-1 ring-white/15">
            <ShieldCheck className="h-6 w-6" aria-hidden="true" />
          </div>
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="text-lg font-bold tracking-tight text-slate-50 sm:text-xl">
                KPSS Akıllı Atama Asistanı
              </h1>
              <span className="rounded-full bg-emerald-500/15 px-2.5 py-0.5 text-xs font-semibold text-emerald-300 ring-1 ring-emerald-500/40">
                Doğrulanmış Kaynak İlkesi
              </span>
            </div>
            <p className="text-xs text-slate-300 sm:text-sm">
              8 Kriterli Şart Analizi · ÖSYM Nitelik Kodları · Resmî Duyuru Takibi
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <button
            type="button"
            onClick={onOpenNotifications}
            aria-label={`Akıllı bildirimler (${unreadNotificationsCount} okunmamış)`}
            className="relative inline-flex items-center gap-2 rounded-lg border border-slate-700 bg-slate-900/85 px-3.5 py-2 text-sm font-medium text-slate-100 hover:border-slate-500 hover:bg-slate-800"
          >
            <Bell className="h-4 w-4 text-indigo-300" aria-hidden="true" />
            <span>Bildirimler</span>
            {unreadNotificationsCount > 0 && (
              <span className="inline-flex min-w-5 items-center justify-center rounded-full bg-rose-500 px-1.5 py-0.5 text-xs font-bold text-white">
                {unreadNotificationsCount}
              </span>
            )}
          </button>

          {user ? (
            <div className="flex items-center gap-2">
              <span className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900/90 px-3 py-2 text-sm font-medium text-slate-100">
                <UserCheck className="h-4 w-4 text-emerald-400" aria-hidden="true" />
                <span>{user.full_name}</span>
              </span>
              <button
                type="button"
                onClick={onLogout}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900/85 px-3.5 py-2 text-sm font-medium text-slate-200 hover:border-slate-500 hover:bg-slate-800"
              >
                <LogOut className="h-4 w-4" aria-hidden="true" />
                <span>Çıkış Yap</span>
              </button>
            </div>
          ) : (
            <button
              type="button"
              onClick={onOpenAuth}
              className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white shadow-sm shadow-indigo-950/60 hover:bg-indigo-500"
            >
              <LogIn className="h-4 w-4" aria-hidden="true" />
              <span>Giriş Yap / Kayıt Ol</span>
            </button>
          )}
        </div>
      </div>
    </header>
  );
}
