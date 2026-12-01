import { AlertTriangle, Scale, ShieldCheck, X } from 'lucide-react';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { AnnouncementCard } from './components/AnnouncementCard';
import { AnnouncementDetailDialog } from './components/AnnouncementDetailDialog';
import { AuthModal } from './components/AuthModal';
import { CareerInsightsView } from './components/CareerInsightsView';
import { ComparisonDialog } from './components/ComparisonDialog';
import { CustomAnalyzerView } from './components/CustomAnalyzerView';
import { DashboardStats } from './components/DashboardStats';
import {
  type DataSourceMode,
  type EligibilityFilterTab,
  FilterBar,
} from './components/FilterBar';
import { Header } from './components/Header';
import { NotificationPanel } from './components/NotificationPanel';
import { PreferenceTrackerView } from './components/PreferenceTrackerView';
import { ProfileCard } from './components/ProfileCard';
import { QualificationGuideView } from './components/QualificationGuideView';
import { SourcesStatusBar } from './components/SourcesStatusBar';
import { WorkspaceTabs, type WorkspaceTabKey } from './components/WorkspaceTabs';
import { apiClient, type CandidateProfilePayload, ensureCsrfToken } from './lib/api';
import { initAccessibleFormValidation } from './lib/formA11y';
import type {
  CareerInsights,
  ChecklistState,
  CollectorRunItem,
  DepartmentOption,
  MatchedPositionCard,
  MatchingFeed,
  NotificationItem,
  OfficialSource,
  SystemMetrics,
  SystemReadiness,
  TrackedApplicationItem,
  TrackedApplicationStatus,
  User,
} from './types/kpss';

const GUEST_TRACKED_STORAGE_KEY = 'kpss_guest_tracked_v3';

const DEFAULT_CHECKLIST: ChecklistState = {
  kpss_sonuc: false,
  diploma_mezuniyet: false,
  nitelik_sertifika: false,
  kimlik_beyan: false,
  resmi_portal_onay: false,
};

function loadGuestTracked(): TrackedApplicationItem[] {
  if (typeof window === 'undefined' || !window.localStorage) return [];
  try {
    const raw = window.localStorage.getItem(GUEST_TRACKED_STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? (parsed as TrackedApplicationItem[]) : [];
  } catch {
    return [];
  }
}

function saveGuestTracked(items: TrackedApplicationItem[]): void {
  if (typeof window === 'undefined' || !window.localStorage) return;
  try {
    window.localStorage.setItem(GUEST_TRACKED_STORAGE_KEY, JSON.stringify(items));
  } catch {
    // ignore storage quota / private browsing blocks
  }
}

const PRESET_EE_65: CandidateProfilePayload = {
  kpss_score: 65,
  kpss_year: 2026,
  education_level: 'LISANS',
  diploma_type: 'Lisans Diploması',
  department_name: 'Elektrik-Elektronik Mühendisliği',
  score_type: 'P3',
  birth_year: 1998,
  driver_licenses: [],
  certificates: [],
  yds_score: null,
  qualification_codes: [],
  preferred_cities: [],
  notifications_enabled: true,
};

const PRESET_CS_HS_70: CandidateProfilePayload = {
  kpss_score: 70,
  kpss_year: 2026,
  education_level: 'ORTAOGRETIM',
  diploma_type: 'Meslek Lisesi Diploması',
  department_name: 'Bilgisayar',
  score_type: 'P94',
  birth_year: 2002,
  driver_licenses: [],
  certificates: [],
  yds_score: null,
  qualification_codes: [],
  preferred_cities: [],
  notifications_enabled: true,
};

export function App() {
  const [user, setUser] = useState<User | null>(null);
  const [profileForm, setProfileForm] = useState<CandidateProfilePayload>(PRESET_EE_65);
  const [feed, setFeed] = useState<MatchingFeed | null>(null);
  const [departments, setDepartments] = useState<DepartmentOption[]>([]);
  const [sources, setSources] = useState<OfficialSource[]>([]);
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);

  const [workspaceTab, setWorkspaceTab] = useState<WorkspaceTabKey>('DISCOVER');
  const [activeTab, setActiveTab] = useState<EligibilityFilterTab>('ALL');
  const [dataMode, setDataMode] = useState<DataSourceMode>('ALL');
  const [query, setQuery] = useState('');
  const [cityFilter, setCityFilter] = useState('');
  const [sourceFilter, setSourceFilter] = useState('');
  const [includeExpired, setIncludeExpired] = useState(false);

  const includeDemo = dataMode !== 'OFFICIAL_ONLY';

  const [loadingFeed, setLoadingFeed] = useState(true);
  const [submittingProfile, setSubmittingProfile] = useState(false);
  const [profileStatus, setProfileStatus] = useState<string | null>(null);
  const [errorBanner, setErrorBanner] = useState<string | null>(null);

  const [authModalOpen, setAuthModalOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [inspectedCard, setInspectedCard] = useState<MatchedPositionCard | null>(null);
  const [syncingSources, setSyncingSources] = useState(false);
  const [syncMessage, setSyncMessage] = useState<string | null>(null);

  // V3: Tercih Takibi, Kıyaslama, Kariyer Analitiği, Kod Rehberi & Telemetri
  const [trackedItems, setTrackedItems] = useState<TrackedApplicationItem[]>(() =>
    loadGuestTracked(),
  );
  const [hasLocalGuestItems, setHasLocalGuestItems] = useState<boolean>(
    () => loadGuestTracked().length > 0,
  );
  const [syncingGuestTracked, setSyncingGuestTracked] = useState(false);
  const [comparedIds, setComparedIds] = useState<string[]>([]);
  const [comparisonOpen, setComparisonOpen] = useState(false);
  const [insights, setInsights] = useState<CareerInsights | null>(null);
  const [loadingInsights, setLoadingInsights] = useState(false);
  const [insightsError, setInsightsError] = useState<string | null>(null);
  const [sourceRuns, setSourceRuns] = useState<CollectorRunItem[]>([]);
  const [loadingRuns, setLoadingRuns] = useState(false);
  const [systemReadiness, setSystemReadiness] = useState<SystemReadiness | null>(null);
  const [systemMetrics, setSystemMetrics] = useState<SystemMetrics | null>(null);
  const [codeSearchSeed, setCodeSearchSeed] = useState('');

  useEffect(() => {
    const cleanup = initAccessibleFormValidation(document);
    return cleanup;
  }, []);

  const runSimulation = useCallback(
    async (
      targetProfile: CandidateProfilePayload,
      opts?: {
        demo?: boolean;
        expired?: boolean;
        city?: string;
        sourceCode?: string;
        q?: string;
      },
    ) => {
      setLoadingFeed(true);
      setErrorBanner(null);
      try {
        const res = await apiClient.simulateMatches({
          profile: targetProfile,
          include_demo: opts?.demo ?? includeDemo,
          include_expired: opts?.expired ?? includeExpired,
          city: (opts?.city ?? cityFilter) || null,
          source_code: (opts?.sourceCode ?? sourceFilter) || null,
          q: (opts?.q ?? query) || null,
        });
        setFeed(res);
      } catch (err) {
        setErrorBanner(err instanceof Error ? err.message : 'Eşleştirme sonuçları alınamadı.');
      } finally {
        setLoadingFeed(false);
      }
    },
    [cityFilter, includeDemo, includeExpired, query, sourceFilter],
  );

  const loadCareerInsights = useCallback(
    async (targetProfile?: CandidateProfilePayload) => {
      setLoadingInsights(true);
      setInsightsError(null);
      try {
        const res = await apiClient.getCareerInsights({
          profile: targetProfile ?? profileForm,
          include_demo: includeDemo,
          include_expired: includeExpired,
          city: cityFilter || null,
          source_code: sourceFilter || null,
          q: query || null,
        });
        setInsights(res);
      } catch (err) {
        setInsightsError(err instanceof Error ? err.message : 'Kariyer analizi hesaplanamadı.');
      } finally {
        setLoadingInsights(false);
      }
    },
    [cityFilter, includeDemo, includeExpired, profileForm, query, sourceFilter],
  );

  const loadAuthenticatedContext = useCallback(
    async (loggedUser: User) => {
      setUser(loggedUser);
      try {
        const [savedProfile, notifList, serverTracked] = await Promise.all([
          apiClient.getProfile().catch(() => null),
          apiClient.getNotifications().catch(() => []),
          apiClient.getTrackedApplications().catch(() => []),
        ]);
        setNotifications(notifList);
        setTrackedItems(serverTracked);
        setHasLocalGuestItems(loadGuestTracked().length > 0);
        if (savedProfile) {
          const payload: CandidateProfilePayload = {
            kpss_score: savedProfile.kpss_score,
            kpss_year: savedProfile.kpss_year,
            education_level: savedProfile.education_level,
            diploma_type: savedProfile.diploma_type,
            department_name: savedProfile.department_name,
            score_type: savedProfile.score_type,
            birth_year: savedProfile.birth_year,
            driver_licenses: savedProfile.driver_licenses,
            certificates: savedProfile.certificates,
            yds_score: savedProfile.yds_score,
            qualification_codes: savedProfile.qualification_codes,
            preferred_cities: savedProfile.preferred_cities,
            notifications_enabled: savedProfile.notifications_enabled,
          };
          setProfileForm(payload);
          const myFeed = await apiClient.getMyMatches({
            include_demo: includeDemo,
            include_expired: includeExpired,
            city: cityFilter || undefined,
            source_code: sourceFilter || undefined,
            q: query || undefined,
          });
          setFeed(myFeed);
          return;
        }
      } catch {
        // Fallback to simulation if profile not saved yet
      }
      await runSimulation(profileForm);
    },
    [cityFilter, includeDemo, includeExpired, profileForm, query, runSimulation, sourceFilter],
  );

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        await ensureCsrfToken().catch(() => '');
        const [deptRes, srcRes, meRes] = await Promise.all([
          apiClient.getDepartments().catch(() => ({ items: [] })),
          apiClient.getSources().catch(() => []),
          apiClient.getMe().catch(() => null),
        ]);
        if (!active) return;
        setDepartments(deptRes.items);
        setSources(srcRes);

        if (meRes) {
          await loadAuthenticatedContext(meRes);
        } else {
          await runSimulation(PRESET_EE_65, {
            demo: true,
            expired: false,
            city: '',
            sourceCode: '',
            q: '',
          });
        }
      } catch {
        if (active) setLoadingFeed(false);
      }
    })();
    return () => {
      active = false;
    };
    // Initial mount bootstrap only
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const refreshFeedWithCurrentFilters = async (nextOpts?: {
    demo?: boolean;
    expired?: boolean;
    city?: string;
    sourceCode?: string;
    q?: string;
  }) => {
    const demo = nextOpts?.demo ?? includeDemo;
    const expired = nextOpts?.expired ?? includeExpired;
    const city = nextOpts?.city ?? cityFilter;
    const sourceCode = nextOpts?.sourceCode ?? sourceFilter;
    const q = nextOpts?.q ?? query;

    if (user) {
      try {
        const myFeed = await apiClient.getMyMatches({
          include_demo: demo,
          include_expired: expired,
          city: city || undefined,
          source_code: sourceCode || undefined,
          q: q || undefined,
        });
        setFeed(myFeed);
        return;
      } catch {
        // User has no saved profile yet -> simulate
      }
    }
    await runSimulation(profileForm, { demo, expired, city, sourceCode, q });
  };

  const handleProfileSubmit = async () => {
    setSubmittingProfile(true);
    setProfileStatus(null);
    setErrorBanner(null);
    try {
      if (user) {
        await apiClient.saveProfile(profileForm);
        const [myFeed, notifList] = await Promise.all([
          apiClient.getMyMatches({
            include_demo: includeDemo,
            include_expired: includeExpired,
            city: cityFilter || undefined,
            source_code: sourceFilter || undefined,
            q: query || undefined,
          }),
          apiClient.getNotifications().catch(() => []),
        ]);
        setFeed(myFeed);
        setNotifications(notifList);
        setProfileStatus('Profiliniz kaydedildi ve uygun kadrolar güncellendi.');
      } else {
        await runSimulation(profileForm);
        setProfileStatus('Anlık simülasyon güncellendi. Kayıtlı bildirimler için giriş yapabilirsiniz.');
      }
      if (workspaceTab === 'INSIGHTS') {
        void loadCareerInsights(profileForm);
      }
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : 'Profil güncellenemedi.');
    } finally {
      setSubmittingProfile(false);
    }
  };

  const handleApplyPreset = async (preset: 'ee_65' | 'cs_hs_70') => {
    const chosen = preset === 'ee_65' ? PRESET_EE_65 : PRESET_CS_HS_70;
    setProfileForm(chosen);
    setProfileStatus(
      preset === 'ee_65'
        ? 'Örnek 1 (65 Puan · Lisans · Elektrik-Elektronik Mühendisliği) simüle edildi.'
        : 'Örnek 2 (70 Puan · Ortaöğretim · Bilgisayar) simüle edildi.',
    );
    await runSimulation(chosen);
  };

  const handleApplyProfilePatch = async (
    patch: Partial<CandidateProfilePayload>,
    message: string,
  ) => {
    const nextProfile: CandidateProfilePayload = {
      ...profileForm,
      ...patch,
    };
    setProfileForm(nextProfile);
    setProfileStatus(message);
    if (user) {
      try {
        await apiClient.saveProfile(nextProfile);
        const myFeed = await apiClient.getMyMatches({
          include_demo: includeDemo,
          include_expired: includeExpired,
          city: cityFilter || undefined,
          source_code: sourceFilter || undefined,
          q: query || undefined,
        });
        setFeed(myFeed);
      } catch {
        await runSimulation(nextProfile);
      }
    } else {
      await runSimulation(nextProfile);
    }
    if (workspaceTab === 'INSIGHTS') {
      await loadCareerInsights(nextProfile);
    }
  };

  const handleLogout = async () => {
    await apiClient.logout().catch(() => undefined);
    setUser(null);
    setNotifications([]);
    setNotifOpen(false);
    setProfileStatus(null);
    const localItems = loadGuestTracked();
    setTrackedItems(localItems);
    setHasLocalGuestItems(localItems.length > 0);
    await runSimulation(profileForm);
  };

  const handleMarkNotificationRead = async (id: string) => {
    try {
      const updated = await apiClient.markNotificationRead(id);
      setNotifications((prev) => prev.map((n) => (n.id === id ? updated : n)));
    } catch {
      // ignore
    }
  };

  const handleMarkAllRead = async () => {
    try {
      await apiClient.markAllNotificationsRead();
      setNotifications((prev) => prev.map((n) => ({ ...n, is_read: true })));
    } catch {
      // ignore
    }
  };

  const handleRefreshRuns = useCallback(async () => {
    setLoadingRuns(true);
    try {
      const [runsData, readyData, metricsData] = await Promise.all([
        apiClient.getSourceRuns().catch(() => null),
        apiClient.getSystemReadiness().catch(() => null),
        apiClient.getSystemMetrics().catch(() => null),
      ]);
      if (runsData) setSourceRuns(runsData);
      if (readyData) setSystemReadiness(readyData);
      if (metricsData) setSystemMetrics(metricsData);
    } finally {
      setLoadingRuns(false);
    }
  }, []);

  const handleSyncSources = async () => {
    setSyncingSources(true);
    setSyncMessage(null);
    try {
      const res = await apiClient.syncSources();
      const updatedSources = await apiClient.getSources();
      setSources(updatedSources);
      const totalNew = res.results.reduce((acc, r) => acc + (r.new_count ?? 0), 0);
      setSyncMessage(`Tüm kaynakların taraması tamamlandı. Yeni eklenen ilan: ${totalNew}`);
      await refreshFeedWithCurrentFilters();
      void handleRefreshRuns();
    } catch (err) {
      setSyncMessage(err instanceof Error ? err.message : 'Kaynak taraması sırasında hata oluştu.');
    } finally {
      setSyncingSources(false);
    }
  };

  const handleSyncPrimarySources = async () => {
    setSyncingSources(true);
    setSyncMessage(null);
    try {
      const res = await apiClient.syncPrimarySources();
      const updatedSources = await apiClient.getSources();
      setSources(updatedSources);
      const totalNew = res.results.reduce((acc, r) => acc + (r.new_count ?? 0), 0);
      const totalFetched = res.results.reduce((acc, r) => acc + (r.fetched_count ?? 0), 0);
      setSyncMessage(
        `3 ana resmî merkez tarandı (${totalFetched} duyuru incelendi, ${totalNew} yeni ilan eklendi).`,
      );
      await refreshFeedWithCurrentFilters();
      void handleRefreshRuns();
    } catch (err) {
      setSyncMessage(
        err instanceof Error ? err.message : '3 ana merkez taraması sırasında hata oluştu.',
      );
    } finally {
      setSyncingSources(false);
    }
  };

  // Tercih Takibi İşlemleri
  const trackedPositionIds = useMemo(
    () => new Set(trackedItems.map((t) => t.position_id)),
    [trackedItems],
  );

  const handleToggleTrack = async (card: MatchedPositionCard) => {
    setErrorBanner(null);
    const existing = trackedItems.find((t) => t.position_id === card.position.id);
    if (existing) {
      await handleRemoveTracked(existing.id);
      return;
    }
    if (trackedItems.length >= 30) {
      setErrorBanner('ÖSYM kuralına paralel olarak en fazla 30 kadro takip edebilirsiniz.');
      return;
    }

    if (user) {
      try {
        const saved = await apiClient.saveTrackedApplication({
          position_id: card.position.id,
          priority_rank: trackedItems.length + 1,
        });
        setTrackedItems((prev) =>
          [...prev, saved].sort((a, b) => a.priority_rank - b.priority_rank),
        );
      } catch (err) {
        setErrorBanner(err instanceof Error ? err.message : 'Tercih listesine eklenemedi.');
      }
      return;
    }

    const nowIso = new Date().toISOString();
    const localEntry: TrackedApplicationItem = {
      id: `local-${card.position.id}`,
      position_id: card.position.id,
      announcement_id: card.announcement.id,
      status: 'PLANNED',
      priority_rank: trackedItems.length + 1,
      notes: '',
      checklist_state: { ...DEFAULT_CHECKLIST },
      created_at: nowIso,
      updated_at: nowIso,
      announcement: card.announcement,
      position: card.position,
      eligibility_status: card.eligibility_status,
      match_score: card.match_score,
      is_local_only: true,
    };
    const next = [...trackedItems, localEntry];
    setTrackedItems(next);
    saveGuestTracked(next);
    setHasLocalGuestItems(true);
  };

  const handleUpdateTracked = async (
    id: string,
    patch: {
      status?: TrackedApplicationStatus;
      notes?: string;
      checklist_state?: Partial<ChecklistState>;
    },
  ) => {
    const target = trackedItems.find((t) => t.id === id);
    if (!target) return;

    if (user && !target.is_local_only) {
      try {
        const updated = await apiClient.updateTrackedApplication(id, patch);
        setTrackedItems((prev) => prev.map((t) => (t.id === id ? updated : t)));
      } catch (err) {
        setErrorBanner(err instanceof Error ? err.message : 'Tercih kaydı güncellenemedi.');
      }
      return;
    }

    const next = trackedItems.map((t) =>
      t.id === id
        ? {
            ...t,
            ...patch,
            checklist_state: patch.checklist_state
              ? { ...t.checklist_state, ...patch.checklist_state }
              : t.checklist_state,
            updated_at: new Date().toISOString(),
          }
        : t,
    );
    setTrackedItems(next);
    if (!user) {
      saveGuestTracked(next);
    }
  };

  const handleMoveTrackedRank = async (id: string, direction: 'up' | 'down') => {
    const idx = trackedItems.findIndex((t) => t.id === id);
    if (idx < 0) return;
    const swapIdx = direction === 'up' ? idx - 1 : idx + 1;
    if (swapIdx < 0 || swapIdx >= trackedItems.length) return;

    const reordered = [...trackedItems];
    const [moved] = reordered.splice(idx, 1);
    if (!moved) return;
    reordered.splice(swapIdx, 0, moved);
    const normalized = reordered.map((entry, index) => ({
      ...entry,
      priority_rank: index + 1,
    }));
    setTrackedItems(normalized);

    if (user) {
      const a = normalized[idx];
      const b = normalized[swapIdx];
      await Promise.all([
        a && !a.is_local_only
          ? apiClient.updateTrackedApplication(a.id, { priority_rank: a.priority_rank }).catch(() => null)
          : Promise.resolve(null),
        b && !b.is_local_only
          ? apiClient.updateTrackedApplication(b.id, { priority_rank: b.priority_rank }).catch(() => null)
          : Promise.resolve(null),
      ]);
    } else {
      saveGuestTracked(normalized);
    }
  };

  const handleRemoveTracked = async (id: string) => {
    const target = trackedItems.find((t) => t.id === id);
    if (!target) return;
    if (user && !target.is_local_only) {
      try {
        await apiClient.deleteTrackedApplication(id);
      } catch (err) {
        setErrorBanner(err instanceof Error ? err.message : 'Tercih kaydı silinemedi.');
        return;
      }
    }
    const next = trackedItems
      .filter((t) => t.id !== id)
      .map((entry, index) => ({ ...entry, priority_rank: index + 1 }));
    setTrackedItems(next);
    if (!user) {
      saveGuestTracked(next);
      setHasLocalGuestItems(next.length > 0);
    }
  };

  const handleSyncGuestToAccount = async () => {
    if (!user) return;
    const guestItems = loadGuestTracked();
    if (guestItems.length === 0) {
      setHasLocalGuestItems(false);
      return;
    }
    setSyncingGuestTracked(true);
    try {
      for (const g of guestItems) {
        await apiClient
          .saveTrackedApplication({
            position_id: g.position_id,
            status: g.status,
            priority_rank: g.priority_rank,
            notes: g.notes,
            checklist_state: g.checklist_state,
          })
          .catch(() => null);
      }
      saveGuestTracked([]);
      setHasLocalGuestItems(false);
      const serverTracked = await apiClient.getTrackedApplications().catch(() => []);
      setTrackedItems(serverTracked);
    } finally {
      setSyncingGuestTracked(false);
    }
  };

  // Yan Yana Kıyaslama İşlemleri
  const handleToggleCompare = (card: MatchedPositionCard) => {
    setErrorBanner(null);
    setComparedIds((prev) => {
      if (prev.includes(card.position.id)) {
        return prev.filter((id) => id !== card.position.id);
      }
      if (prev.length >= 4) {
        setErrorBanner('Aynı anda en fazla 4 kadroyu yan yana kıyaslayabilirsiniz.');
        return prev;
      }
      return [...prev, card.position.id];
    });
  };

  const comparedCards = useMemo(() => {
    const allItems = feed?.items ?? [];
    return comparedIds
      .map((id) => allItems.find((item) => item.position.id === id))
      .filter((card): card is MatchedPositionCard => Boolean(card));
  }, [comparedIds, feed]);

  const handleWorkspaceTabChange = (nextTab: WorkspaceTabKey) => {
    setWorkspaceTab(nextTab);
    if (nextTab === 'INSIGHTS') {
      void loadCareerInsights();
    }
  };

  const handleInspectCode = (code: string) => {
    setCodeSearchSeed(code);
    setWorkspaceTab('CODES');
  };

  const handleAddCodeToProfile = (code: string) => {
    const nextCodes = Array.from(new Set([...(profileForm.qualification_codes ?? []), code]));
    void handleApplyProfilePatch(
      { qualification_codes: nextCodes },
      `${code} nitelik kodu aday profilinize eklendi ve kadrolar güncellendi.`,
    );
  };

  const availableCities = useMemo(() => {
    const set = new Set<string>();
    for (const item of feed?.items ?? []) {
      set.add(item.position.city);
    }
    return Array.from(set).sort((a, b) => a.localeCompare(b, 'tr'));
  }, [feed]);

  const visibleItems = useMemo(() => {
    let items = feed?.items ?? [];
    if (dataMode === 'DEMO_ONLY') {
      items = items.filter((item) => item.announcement.is_demo);
    } else if (dataMode === 'OFFICIAL_ONLY') {
      items = items.filter((item) => !item.announcement.is_demo);
    }
    if (activeTab === 'ALL') return items;
    return items.filter((item) => item.eligibility_status === activeTab);
  }, [activeTab, dataMode, feed]);

  const unreadCount = useMemo(
    () => notifications.filter((n) => !n.is_read).length,
    [notifications],
  );

  return (
    <div className="app-night-bg min-h-screen text-slate-100">
      <Header
        user={user}
        unreadNotificationsCount={unreadCount}
        onOpenNotifications={() => setNotifOpen((prev) => !prev)}
        onOpenAuth={() => setAuthModalOpen(true)}
        onLogout={handleLogout}
      />

      <main className="mx-auto max-w-7xl px-4 py-6 pb-20 sm:px-6">
        {/* Canlı Resmî İlan Durum Bandı */}
        {feed && feed.summary.verified_count > 0 && (
          <div
            role="status"
            className="mb-4 flex items-start gap-3 rounded-xl border border-emerald-500/40 bg-emerald-950/45 px-4 py-3 text-xs text-emerald-100 backdrop-blur-md sm:text-sm"
          >
            <ShieldCheck className="mt-0.5 h-5 w-5 shrink-0 text-emerald-400" aria-hidden="true" />
            <div>
              <span className="font-bold text-emerald-200">Canlı Resmî Akış Aktif:</span>{' '}
              <span className="font-semibold text-white">{feed.summary.verified_count}</span> adet canlı resmî
              ilan 3 ana merkezden (SBB Kamu İlan, Resmî Gazete, ÖSYM) doğrulandı ve{' '}
              <span className="font-semibold text-emerald-200">RESMÎ KAYNAK DOĞRULANDI</span> rozetiyle listeleniyor.
            </div>
          </div>
        )}

        {/* Veri Güvenilirliği Uyarı Bandı */}
        {includeDemo && (
          <div
            role="note"
            className="mb-5 flex items-start gap-3 rounded-xl border border-amber-500/35 bg-amber-950/45 px-4 py-3 text-xs text-amber-100 backdrop-blur-md sm:text-sm"
          >
            <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-amber-300" aria-hidden="true" />
            <div>
              <span className="font-bold text-amber-200">Veri Güvenilirliği İlkesi:</span> Sistemdeki örnek kayıtlar
              açıkça <span className="font-semibold text-amber-200">DEMO ÖRNEK İLAN</span> olarak işaretlenir.
              Yukarıdaki filtre çubuğundan <span className="font-semibold text-white">Sadece Canlı Resmî</span>{' '}
              moduna geçebilir veya aşağıdaki <span className="font-semibold text-white">3 Ana Merkezi Canlı Tara</span>{' '}
              butonuyla güncel duyuruları çekebilirsiniz.
            </div>
          </div>
        )}

        <NotificationPanel
          open={notifOpen}
          isAuthenticated={Boolean(user)}
          notifications={notifications}
          onClose={() => setNotifOpen(false)}
          onMarkRead={handleMarkNotificationRead}
          onMarkAllRead={handleMarkAllRead}
          onOpenAuth={() => setAuthModalOpen(true)}
        />

        {errorBanner && (
          <div
            role="alert"
            className="mb-5 rounded-xl border border-rose-500/40 bg-rose-950/55 px-4 py-3 text-sm font-medium text-rose-100 backdrop-blur-md"
          >
            {errorBanner}
          </div>
        )}

        {feed && <DashboardStats profile={feed.candidate} summary={feed.summary} />}

        <WorkspaceTabs
          activeTab={workspaceTab}
          trackedCount={trackedItems.length}
          onChange={handleWorkspaceTabChange}
        />

        {workspaceTab === 'DISCOVER' && (
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
            <div className="lg:col-span-4">
              <ProfileCard
                form={profileForm}
                derivedCodes={feed?.candidate.qualification_codes ?? []}
                departments={departments}
                isAuthenticated={Boolean(user)}
                isSubmitting={submittingProfile}
                statusMessage={profileStatus}
                onChange={setProfileForm}
                onSubmit={handleProfileSubmit}
                onApplyPreset={handleApplyPreset}
              />
            </div>

            <div className="lg:col-span-8">
              <FilterBar
                activeTab={activeTab}
                dataMode={dataMode}
                query={query}
                city={cityFilter}
                sourceCode={sourceFilter}
                includeExpired={includeExpired}
                availableCities={availableCities}
                sources={sources}
                onTabChange={setActiveTab}
                onDataModeChange={(nextMode) => {
                  setDataMode(nextMode);
                  const nextIncludeDemo = nextMode !== 'OFFICIAL_ONLY';
                  void refreshFeedWithCurrentFilters({ demo: nextIncludeDemo });
                }}
                onQueryChange={setQuery}
                onCityChange={(val) => {
                  setCityFilter(val);
                  void refreshFeedWithCurrentFilters({ city: val });
                }}
                onSourceChange={(val) => {
                  setSourceFilter(val);
                  void refreshFeedWithCurrentFilters({ sourceCode: val });
                }}
                onIncludeExpiredChange={(val) => {
                  setIncludeExpired(val);
                  void refreshFeedWithCurrentFilters({ expired: val });
                }}
                onApplySearch={() => void refreshFeedWithCurrentFilters()}
              />

              {loadingFeed ? (
                <div className="glass-surface rounded-2xl border border-slate-700/80 p-10 text-center text-sm text-slate-300">
                  İlanlar 8 kriter üzerinden değerlendiriliyor...
                </div>
              ) : visibleItems.length === 0 ? (
                <div className="glass-surface rounded-2xl border border-slate-700/80 p-10 text-center">
                  <p className="text-sm font-semibold text-slate-100">
                    Seçili filtrelere uygun kadro kaydı bulunamadı.
                  </p>
                  <p className="mt-1 text-xs text-slate-300">
                    Sekmeyi &ldquo;Tümü&rdquo; yapabilir veya &ldquo;3 Ana Merkezi Canlı Tara&rdquo;
                    ile resmî duyuruları çekebilirsiniz.
                  </p>
                </div>
              ) : (
                <div className="space-y-4">
                  {visibleItems.map((item) => (
                    <AnnouncementCard
                      key={item.position.id}
                      item={item}
                      onInspect={setInspectedCard}
                      isTracked={trackedPositionIds.has(item.position.id)}
                      isCompared={comparedIds.includes(item.position.id)}
                      onToggleTrack={handleToggleTrack}
                      onToggleCompare={handleToggleCompare}
                      onInspectCode={handleInspectCode}
                    />
                  ))}
                </div>
              )}
            </div>
          </div>
        )}

        {workspaceTab === 'TRACKER' && (
          <PreferenceTrackerView
            items={trackedItems}
            isAuthenticated={Boolean(user)}
            hasLocalGuestItems={hasLocalGuestItems}
            syncingGuest={syncingGuestTracked}
            onUpdateItem={handleUpdateTracked}
            onMoveRank={handleMoveTrackedRank}
            onRemoveItem={handleRemoveTracked}
            onInspectItem={setInspectedCard}
            onSyncGuestToAccount={handleSyncGuestToAccount}
            onOpenAuth={() => setAuthModalOpen(true)}
            onSwitchToDiscover={() => setWorkspaceTab('DISCOVER')}
          />
        )}

        {workspaceTab === 'INSIGHTS' && (
          <CareerInsightsView
            insights={insights}
            loading={loadingInsights}
            error={insightsError}
            profileForm={profileForm}
            onReload={() => void loadCareerInsights()}
            onApplyProfilePatch={handleApplyProfilePatch}
          />
        )}

        {workspaceTab === 'ANALYZER' && <CustomAnalyzerView profileForm={profileForm} />}

        {workspaceTab === 'CODES' && (
          <QualificationGuideView
            initialQuery={codeSearchSeed}
            candidateCodes={
              feed?.candidate.qualification_codes ?? profileForm.qualification_codes ?? []
            }
            onAddCodeToProfile={handleAddCodeToProfile}
          />
        )}

        <SourcesStatusBar
          sources={sources}
          user={user}
          syncing={syncingSources}
          syncMessage={syncMessage}
          onSync={handleSyncSources}
          onSyncPrimary={handleSyncPrimarySources}
          runs={sourceRuns}
          loadingRuns={loadingRuns}
          onRefreshRuns={handleRefreshRuns}
          readiness={systemReadiness}
          metrics={systemMetrics}
          onImportedGuide={() => {
            void refreshFeedWithCurrentFilters();
            void handleRefreshRuns();
          }}
        />
      </main>

      {/* Sabit Alt Kıyaslama Tepsisi */}
      {comparedCards.length > 0 && (
        <div
          role="region"
          aria-label="Yan yana kadro kıyaslama seçimi"
          className="fixed inset-x-0 bottom-3 z-30 mx-auto max-w-3xl px-4"
        >
          <div className="glass-surface flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-indigo-500/50 bg-slate-950/95 px-4 py-3 shadow-2xl shadow-slate-950">
            <div className="flex items-center gap-2 text-xs text-slate-100">
              <Scale className="h-4 w-4 text-indigo-400" aria-hidden="true" />
              <span>
                <strong>{comparedCards.length} / 4</strong> kadro kıyaslama için seçildi
              </span>
            </div>

            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => setComparedIds([])}
                aria-label="Kıyaslama seçimini temizle"
                className="inline-flex items-center gap-1 rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs font-semibold text-slate-300 hover:bg-slate-800"
              >
                <X className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Temizle</span>
              </button>
              <button
                type="button"
                disabled={comparedCards.length < 2}
                onClick={() => setComparisonOpen(true)}
                className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-indigo-500 disabled:opacity-50"
              >
                <Scale className="h-3.5 w-3.5" aria-hidden="true" />
                <span>
                  {comparedCards.length < 2
                    ? 'Kıyaslamak için 1 kadro daha seçin'
                    : `Yan Yana Kıyasla (${comparedCards.length})`}
                </span>
              </button>
            </div>
          </div>
        </div>
      )}

      <AnnouncementDetailDialog
        item={inspectedCard}
        profilePayload={profileForm}
        onClose={() => setInspectedCard(null)}
      />

      <ComparisonDialog
        open={comparisonOpen}
        items={comparedCards}
        onClose={() => setComparisonOpen(false)}
        onRemovePosition={(posId) =>
          setComparedIds((prev) => prev.filter((id) => id !== posId))
        }
      />

      <AuthModal
        open={authModalOpen}
        onClose={() => setAuthModalOpen(false)}
        onSuccess={(loggedUser) => {
          void loadAuthenticatedContext(loggedUser);
        }}
      />
    </div>
  );
}
export default App;
