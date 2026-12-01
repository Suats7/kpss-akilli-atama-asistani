import { Bell, CheckCheck, Mail, Send, Settings2, X } from 'lucide-react';
import { type FormEvent, useEffect, useState } from 'react';
import { apiClient } from '../lib/api';
import { formatTrDateTime } from '../lib/time';
import type { NotificationChannelSettings, NotificationItem } from '../types/kpss';

interface NotificationPanelProps {
  open: boolean;
  isAuthenticated: boolean;
  notifications: NotificationItem[];
  onClose: () => void;
  onMarkRead: (id: string) => void;
  onMarkAllRead: () => void;
  onOpenAuth: () => void;
}

type PanelViewMode = 'INBOX' | 'CHANNELS';

export function NotificationPanel({
  open,
  isAuthenticated,
  notifications,
  onClose,
  onMarkRead,
  onMarkAllRead,
  onOpenAuth,
}: NotificationPanelProps) {
  const [viewMode, setViewMode] = useState<PanelViewMode>('INBOX');
  const [channelData, setChannelData] = useState<NotificationChannelSettings | null>(null);
  const [loadingChannels, setLoadingChannels] = useState(false);
  const [savingChannels, setSavingChannels] = useState(false);
  const [testingChannels, setTestingChannels] = useState(false);
  const [channelFeedback, setChannelFeedback] = useState<string | null>(null);
  const [channelError, setChannelError] = useState<string | null>(null);

  const [inAppEnabled, setInAppEnabled] = useState(true);
  const [emailEnabled, setEmailEnabled] = useState(false);
  const [emailAddress, setEmailAddress] = useState('');
  const [telegramEnabled, setTelegramEnabled] = useState(false);
  const [telegramChatId, setTelegramChatId] = useState('');
  const [reminderDays, setReminderDays] = useState(3);
  const [minMatchScore, setMinMatchScore] = useState(60);

  const hydrateFromSettings = (res: NotificationChannelSettings) => {
    setChannelData(res);
    setInAppEnabled(res.pref.in_app_enabled);
    setEmailEnabled(res.pref.email_enabled);
    setEmailAddress(res.pref.email_address ?? '');
    setTelegramEnabled(res.pref.telegram_enabled);
    setReminderDays(res.pref.deadline_reminder_days);
    setMinMatchScore(res.pref.min_match_score_to_notify);
  };

  useEffect(() => {
    if (!open || !isAuthenticated || viewMode !== 'CHANNELS') return;
    let active = true;
    setLoadingChannels(true);
    setChannelError(null);
    apiClient
      .getNotificationChannels()
      .then((res) => {
        if (active) hydrateFromSettings(res);
      })
      .catch((err) => {
        if (active) {
          setChannelError(err instanceof Error ? err.message : 'Kanal ayarları yüklenemedi.');
        }
      })
      .finally(() => {
        if (active) setLoadingChannels(false);
      });
    return () => {
      active = false;
    };
  }, [isAuthenticated, open, viewMode]);

  if (!open) return null;

  const handleSaveChannels = async (e: FormEvent) => {
    e.preventDefault();
    setSavingChannels(true);
    setChannelError(null);
    setChannelFeedback(null);
    try {
      const updated = await apiClient.updateNotificationChannels({
        in_app_enabled: inAppEnabled,
        email_enabled: emailEnabled,
        email_address: emailAddress.trim() || null,
        telegram_enabled: telegramEnabled,
        telegram_chat_id: telegramChatId.trim() || null,
        deadline_reminder_days: reminderDays,
        min_match_score_to_notify: minMatchScore,
      });
      hydrateFromSettings(updated);
      setTelegramChatId('');
      setChannelFeedback('Bildirim kanalı tercihleriniz kaydedildi.');
    } catch (err) {
      setChannelError(err instanceof Error ? err.message : 'Kanal tercihleri kaydedilemedi.');
    } finally {
      setSavingChannels(false);
    }
  };

  const handleTestChannels = async () => {
    setTestingChannels(true);
    setChannelError(null);
    setChannelFeedback(null);
    try {
      const res = await apiClient.testNotificationChannels();
      hydrateFromSettings(res);
      setChannelFeedback('Test teslimat isteği çalıştırıldı; aşağıdaki günlükten sonucu inceleyebilirsiniz.');
    } catch (err) {
      setChannelError(err instanceof Error ? err.message : 'Test bildirimi gönderilemedi.');
    } finally {
      setTestingChannels(false);
    }
  };

  return (
    <section
      aria-label="Akıllı Bildirim Merkezi"
      className="glass-surface mb-6 rounded-2xl border border-indigo-500/35 p-4 shadow-xl shadow-slate-950/50"
    >
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 pb-3">
        <div className="flex flex-wrap items-center gap-3">
          <h2 className="flex items-center gap-2 text-sm font-bold text-slate-50">
            <Bell className="h-4 w-4 text-indigo-400" aria-hidden="true" />
            <span>Akıllı Uygun İlan Bildirimleri</span>
          </h2>
          {isAuthenticated && (
            <div className="flex items-center gap-1 rounded-xl border border-slate-700 bg-slate-950/70 p-1">
              <button
                type="button"
                aria-pressed={viewMode === 'INBOX'}
                onClick={() => setViewMode('INBOX')}
                className={`min-h-8 rounded-lg px-2.5 py-1 text-xs font-semibold ${
                  viewMode === 'INBOX'
                    ? 'bg-indigo-600 text-white'
                    : 'text-slate-300 hover:bg-slate-800'
                }`}
              >
                Gelen Kutusu ({notifications.length})
              </button>
              <button
                type="button"
                aria-pressed={viewMode === 'CHANNELS'}
                onClick={() => setViewMode('CHANNELS')}
                className={`inline-flex min-h-8 items-center gap-1 rounded-lg px-2.5 py-1 text-xs font-semibold ${
                  viewMode === 'CHANNELS'
                    ? 'bg-indigo-600 text-white'
                    : 'text-slate-300 hover:bg-slate-800'
                }`}
              >
                <Settings2 className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Kanal Ayarları (E-posta / Telegram)</span>
              </button>
            </div>
          )}
        </div>

        <div className="flex items-center gap-2">
          {isAuthenticated && viewMode === 'INBOX' && notifications.some((n) => !n.is_read) && (
            <button
              type="button"
              onClick={onMarkAllRead}
              className="inline-flex items-center gap-1 rounded-lg bg-indigo-500/20 px-3 py-1.5 text-xs font-semibold text-indigo-200 ring-1 ring-indigo-500/40 hover:bg-indigo-500/30"
            >
              <CheckCheck className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Tümünü Okundu İşaretle</span>
            </button>
          )}
          <button
            type="button"
            onClick={onClose}
            aria-label="Bildirim panelini kapat"
            className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-slate-700 bg-slate-900 text-slate-300 hover:bg-slate-800 hover:text-white"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>
      </div>

      {!isAuthenticated ? (
        <div className="mt-3 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-800 bg-slate-950/60 p-3 text-xs text-slate-200">
          <span>
            Profilinize uygun yeni bir kamu personel alımı yayımlandığında kişisel bildirim, e-posta
            veya Telegram uyarısı almak için oturum açın.
          </span>
          <button
            type="button"
            onClick={onOpenAuth}
            className="rounded-lg bg-indigo-600 px-3 py-1.5 font-semibold text-white hover:bg-indigo-500"
          >
            Giriş Yap / Kayıt Ol
          </button>
        </div>
      ) : viewMode === 'INBOX' ? (
        notifications.length === 0 ? (
          <p className="mt-3 text-xs text-slate-300">
            Henüz yeni bildiriminiz bulunmuyor. Yeni uygun ilanlar yakalandığında burada görünecektir.
          </p>
        ) : (
          <ul className="mt-3 divide-y divide-slate-800">
            {notifications.map((n) => (
              <li
                key={n.id}
                className={`flex flex-wrap items-start justify-between gap-3 py-3 ${
                  n.is_read ? 'opacity-70' : 'rounded-lg bg-indigo-500/15 px-3'
                }`}
              >
                <div>
                  <p className="text-xs font-bold text-slate-50 sm:text-sm">{n.title}</p>
                  <p className="mt-0.5 text-xs text-slate-200">{n.message}</p>
                  <p className="mt-1 text-[11px] text-slate-400">{formatTrDateTime(n.created_at)}</p>
                </div>
                {!n.is_read && (
                  <button
                    type="button"
                    onClick={() => onMarkRead(n.id)}
                    className="rounded-lg border border-indigo-400/40 bg-slate-900 px-2.5 py-1 text-xs font-semibold text-indigo-200 hover:bg-indigo-950"
                  >
                    Okundu İşaretle
                  </button>
                )}
              </li>
            ))}
          </ul>
        )
      ) : (
        <div className="mt-4 space-y-4">
          {loadingChannels && !channelData ? (
            <p className="text-xs text-slate-300">Kanal tercihleri yükleniyor...</p>
          ) : (
            <>
              {channelData && (
                <div className="flex flex-wrap gap-2 text-xs">
                  <span
                    className={`rounded-lg px-2.5 py-1 font-semibold ring-1 ${
                      channelData.smtp_configured
                        ? 'bg-emerald-500/15 text-emerald-200 ring-emerald-500/40'
                        : 'bg-slate-800 text-slate-300 ring-slate-700'
                    }`}
                  >
                    {channelData.smtp_configured
                      ? 'Sunucu SMTP: Hazır'
                      : 'Sunucu SMTP: Yapılandırılmadı'}
                  </span>
                  <span
                    className={`rounded-lg px-2.5 py-1 font-semibold ring-1 ${
                      channelData.telegram_configured
                        ? 'bg-emerald-500/15 text-emerald-200 ring-emerald-500/40'
                        : 'bg-slate-800 text-slate-300 ring-slate-700'
                    }`}
                  >
                    {channelData.telegram_configured
                      ? 'Sunucu Telegram Bot: Hazır'
                      : 'Sunucu Telegram Bot: Yapılandırılmadı'}
                  </span>
                </div>
              )}

              <form onSubmit={handleSaveChannels} className="grid grid-cols-1 gap-3 md:grid-cols-2">
                <div className="space-y-2.5 rounded-xl border border-slate-800 bg-slate-950/60 p-3.5 text-xs">
                  <label className="flex cursor-pointer items-center gap-2 text-slate-200">
                    <input
                      type="checkbox"
                      checked={inAppEnabled}
                      onChange={(e) => setInAppEnabled(e.target.checked)}
                      className="h-4 w-4 rounded border-slate-600 bg-slate-900"
                    />
                    <span>Uygulama İçi Akıllı Bildirimler Aktif</span>
                  </label>

                  <label className="flex cursor-pointer items-center gap-2 text-slate-200">
                    <input
                      type="checkbox"
                      checked={emailEnabled}
                      onChange={(e) => setEmailEnabled(e.target.checked)}
                      className="h-4 w-4 rounded border-slate-600 bg-slate-900"
                    />
                    <span className="flex items-center gap-1">
                      <Mail className="h-3.5 w-3.5 text-indigo-300" aria-hidden="true" />
                      <span>E-posta (SMTP) Uyarıları Aktif</span>
                    </span>
                  </label>

                  <div>
                    <label htmlFor="chan-email" className="mb-1 block text-[11px] font-semibold text-slate-300">
                      Bildirim E-posta Adresi (Boşsa hesap e-postanız)
                    </label>
                    <input
                      id="chan-email"
                      type="email"
                      value={emailAddress}
                      onChange={(e) => setEmailAddress(e.target.value)}
                      placeholder="ornek@alanadi.com"
                      className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-xs text-slate-100"
                    />
                  </div>
                </div>

                <div className="space-y-2.5 rounded-xl border border-slate-800 bg-slate-950/60 p-3.5 text-xs">
                  <label className="flex cursor-pointer items-center gap-2 text-slate-200">
                    <input
                      type="checkbox"
                      checked={telegramEnabled}
                      onChange={(e) => setTelegramEnabled(e.target.checked)}
                      className="h-4 w-4 rounded border-slate-600 bg-slate-900"
                    />
                    <span className="flex items-center gap-1">
                      <Send className="h-3.5 w-3.5 text-emerald-300" aria-hidden="true" />
                      <span>Telegram Bot Anlık Uyarı Aktif</span>
                    </span>
                  </label>

                  <div>
                    <label htmlFor="chan-tg" className="mb-1 block text-[11px] font-semibold text-slate-300">
                      Telegram Chat ID{' '}
                      {channelData?.pref.telegram_chat_id_masked &&
                        `(Kayıtlı: ${channelData.pref.telegram_chat_id_masked})`}
                    </label>
                    <input
                      id="chan-tg"
                      type="text"
                      inputMode="numeric"
                      value={telegramChatId}
                      onChange={(e) => setTelegramChatId(e.target.value)}
                      placeholder="Yeni Chat ID (örn. 123456789)"
                      className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-xs text-slate-100"
                    />
                  </div>

                  <div className="grid grid-cols-2 gap-2">
                    <div>
                      <label htmlFor="chan-days" className="mb-1 block text-[11px] font-semibold text-slate-300">
                        Son Başvuru Hatırlatma (Gün)
                      </label>
                      <input
                        id="chan-days"
                        type="number"
                        min={1}
                        max={14}
                        value={reminderDays}
                        onChange={(e) => setReminderDays(Number(e.target.value))}
                        className="w-full rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-2 text-xs text-slate-100"
                      />
                    </div>
                    <div>
                      <label htmlFor="chan-min-score" className="mb-1 block text-[11px] font-semibold text-slate-300">
                        Asgari Uyum Eşiği (0–100)
                      </label>
                      <input
                        id="chan-min-score"
                        type="number"
                        min={0}
                        max={100}
                        value={minMatchScore}
                        onChange={(e) => setMinMatchScore(Number(e.target.value))}
                        className="w-full rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-2 text-xs text-slate-100"
                      />
                    </div>
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-2 md:col-span-2">
                  <button
                    type="submit"
                    disabled={savingChannels}
                    className="rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-500 disabled:opacity-60"
                  >
                    {savingChannels ? 'Kaydediliyor...' : 'Ayarları Kaydet'}
                  </button>
                  <button
                    type="button"
                    disabled={testingChannels}
                    onClick={handleTestChannels}
                    className="rounded-lg border border-slate-600 bg-slate-900 px-3.5 py-2 text-xs font-semibold text-slate-100 hover:bg-slate-800 disabled:opacity-60"
                  >
                    {testingChannels ? 'Gönderiliyor...' : 'Test Bildirimi Gönder'}
                  </button>
                </div>
              </form>

              {channelFeedback && (
                <p role="status" className="rounded-lg border border-emerald-500/40 bg-emerald-950/45 px-3 py-2 text-xs text-emerald-100">
                  {channelFeedback}
                </p>
              )}
              {channelError && (
                <p role="alert" className="rounded-lg border border-rose-500/40 bg-rose-950/55 px-3 py-2 text-xs text-rose-100">
                  {channelError}
                </p>
              )}

              {channelData && channelData.recent_logs.length > 0 && (
                <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-3 text-xs">
                  <p className="mb-2 font-bold text-slate-200">Son Teslimat Günlüğü (PII Maskeli)</p>
                  <ul className="divide-y divide-slate-800">
                    {channelData.recent_logs.map((lg) => (
                      <li key={lg.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
                        <div>
                          <span className="font-semibold text-slate-100">
                            [{lg.channel}] {lg.recipient_masked}
                          </span>
                          <span className="ml-2 text-slate-300">— {lg.detail}</span>
                        </div>
                        <span
                          className={`rounded px-2 py-0.5 text-[10px] font-bold ${
                            lg.status === 'SENT'
                              ? 'bg-emerald-500/20 text-emerald-200'
                              : lg.status === 'FAILED'
                                ? 'bg-rose-500/20 text-rose-200'
                                : 'bg-amber-500/20 text-amber-200'
                          }`}
                        >
                          {lg.status}
                        </span>
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </>
          )}
        </div>
      )}
    </section>
  );
}
