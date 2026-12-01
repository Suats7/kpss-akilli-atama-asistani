import type {
  Announcement,
  CandidateProfile,
  CareerInsights,
  ChecklistState,
  CollectorRunItem,
  CustomInspectResult,
  DepartmentOption,
  ExplanationResult,
  MatchingFeed,
  NotificationChannelSettings,
  NotificationItem,
  OfficialSource,
  OsymGuideImportResult,
  OsymTableInspectResult,
  QualificationCodeItem,
  SystemMetrics,
  SystemReadiness,
  TrackedApplicationItem,
  TrackedApplicationStatus,
  User,
} from '../types/kpss';

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

let cachedCsrfToken: string | null = null;

function readCsrfCookie(): string | null {
  if (typeof document === 'undefined') return null;
  const parts = document.cookie.split(';');
  for (const part of parts) {
    const [rawName, ...rest] = part.trim().split('=');
    if (rawName === '__Host-kpss_csrf' || rawName === 'kpss_csrf') {
      return decodeURIComponent(rest.join('='));
    }
  }
  return null;
}

export async function ensureCsrfToken(forceRefresh = false): Promise<string> {
  if (!forceRefresh) {
    const fromCookie = readCsrfCookie();
    if (fromCookie) {
      cachedCsrfToken = fromCookie;
      return fromCookie;
    }
    if (cachedCsrfToken) {
      return cachedCsrfToken;
    }
  }

  const res = await fetch('/api/v1/auth/csrf', {
    method: 'GET',
    credentials: 'include',
  });
  if (!res.ok) {
    throw new ApiError(res.status, 'Güvenlik belirteci alınamadı.');
  }
  const data = (await res.json()) as { csrf_token: string };
  cachedCsrfToken = data.csrf_token;
  return data.csrf_token;
}

async function apiFetch<T>(
  path: string,
  options: RequestInit & { skipAuthRefresh?: boolean } = {},
): Promise<T> {
  const method = (options.method || 'GET').toUpperCase();
  const isMutating = method !== 'GET' && method !== 'HEAD' && method !== 'OPTIONS';

  const headers = new Headers(options.headers);
  if (options.body && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }
  if (isMutating) {
    const token = await ensureCsrfToken();
    headers.set('X-CSRF-Token', token);
  }

  let response = await fetch(`/api/v1${path}`, {
    ...options,
    headers,
    credentials: 'include',
  });

  if (response.status === 403 && isMutating) {
    const cloned = response.clone();
    const errBody = (await cloned.json().catch(() => ({}))) as { detail?: string };
    if (errBody.detail && errBody.detail.includes('CSRF')) {
      const fresh = await ensureCsrfToken(true);
      headers.set('X-CSRF-Token', fresh);
      response = await fetch(`/api/v1${path}`, {
        ...options,
        headers,
        credentials: 'include',
      });
    }
  }

  if (response.status === 401 && !options.skipAuthRefresh && !path.startsWith('/auth/')) {
    const refreshed = await tryRefreshSession();
    if (refreshed) {
      const token = await ensureCsrfToken();
      if (isMutating) headers.set('X-CSRF-Token', token);
      response = await fetch(`/api/v1${path}`, {
        ...options,
        headers,
        credentials: 'include',
      });
    }
  }

  if (response.status === 204) {
    return undefined as T;
  }

  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = (data as { detail?: string }).detail || `İstek başarısız (${response.status})`;
    throw new ApiError(response.status, detail);
  }
  if ((data as { csrf_token?: string })?.csrf_token) {
    cachedCsrfToken = (data as { csrf_token: string }).csrf_token;
  }
  return data as T;
}

async function tryRefreshSession(): Promise<boolean> {
  try {
    const token = await ensureCsrfToken();
    const res = await fetch('/api/v1/auth/refresh', {
      method: 'POST',
      credentials: 'include',
      headers: { 'X-CSRF-Token': token },
    });
    if (!res.ok) return false;
    const body = (await res.json()) as { csrf_token?: string };
    if (body.csrf_token) cachedCsrfToken = body.csrf_token;
    return true;
  } catch {
    return false;
  }
}

export type CandidateProfilePayload = Omit<CandidateProfile, 'updated_at' | 'qualification_codes'> & {
  qualification_codes?: string[];
};

export const apiClient = {
  getMe: () => apiFetch<User>('/auth/me', { skipAuthRefresh: false }),
  register: (payload: { email: string; full_name: string; password: string }) =>
    apiFetch<{ user: User; csrf_token: string }>('/auth/register', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  login: (payload: { email: string; password: string }) =>
    apiFetch<{ user: User; csrf_token: string }>('/auth/login', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  logout: () =>
    apiFetch<void>('/auth/logout', {
      method: 'POST',
    }),
  getProfile: () => apiFetch<CandidateProfile>('/profile'),
  saveProfile: (payload: CandidateProfilePayload) =>
    apiFetch<CandidateProfile>('/profile', {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),
  getDepartments: (educationLevel?: string) => {
    const qs = educationLevel ? `?education_level=${encodeURIComponent(educationLevel)}` : '';
    return apiFetch<{ items: DepartmentOption[] }>(`/catalogs/departments${qs}`);
  },
  getMyMatches: (filters: {
    include_demo: boolean;
    include_expired: boolean;
    city?: string;
    source_code?: string;
    q?: string;
  }) => {
    const params = new URLSearchParams({
      include_demo: String(filters.include_demo),
      include_expired: String(filters.include_expired),
    });
    if (filters.city) params.set('city', filters.city);
    if (filters.source_code) params.set('source_code', filters.source_code);
    if (filters.q) params.set('q', filters.q);
    return apiFetch<MatchingFeed>(`/matching/me?${params.toString()}`);
  },
  simulateMatches: (payload: {
    profile: CandidateProfilePayload;
    include_demo: boolean;
    include_expired: boolean;
    city?: string | null;
    source_code?: string | null;
    q?: string | null;
  }) =>
    apiFetch<MatchingFeed>('/matching/simulate', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  explainAnnouncement: (
    announcementId: string,
    payload: { position_id: string; profile?: CandidateProfilePayload | null; use_ai?: boolean },
  ) =>
    apiFetch<ExplanationResult>(`/announcements/${encodeURIComponent(announcementId)}/explain`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  getAnnouncements: () => apiFetch<Announcement[]>('/announcements'),
  getNotifications: () => apiFetch<NotificationItem[]>('/notifications'),
  markNotificationRead: (id: string) =>
    apiFetch<NotificationItem>(`/notifications/${encodeURIComponent(id)}/read`, {
      method: 'PATCH',
    }),
  markAllNotificationsRead: () =>
    apiFetch<{ updated: number }>('/notifications/read-all', {
      method: 'POST',
    }),
  getSources: () => apiFetch<OfficialSource[]>('/sources'),
  syncSources: (sourceCodes?: string[]) =>
    apiFetch<{ results: Array<{ source_code: string; status: string; new_count?: number }> }>(
      '/sources/sync',
      {
        method: 'POST',
        body: JSON.stringify({ source_codes: sourceCodes ?? null }),
      },
    ),
  syncPrimarySources: () =>
    apiFetch<{
      results: Array<{
        source_code: string;
        status: string;
        fetched_count?: number;
        new_count?: number;
        updated_count?: number;
        error?: string;
      }>;
    }>('/sources/sync-primary', {
      method: 'POST',
    }),
  getCareerInsights: (payload: {
    profile: CandidateProfilePayload;
    include_demo: boolean;
    include_expired: boolean;
    city?: string | null;
    source_code?: string | null;
    q?: string | null;
  }) =>
    apiFetch<CareerInsights>('/matching/insights', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  inspectCustomAnnouncement: (payload: {
    title?: string | null;
    institution_name?: string | null;
    raw_text?: string | null;
    pdf_base64?: string | null;
    profile: CandidateProfilePayload;
    use_ai?: boolean;
  }) =>
    apiFetch<CustomInspectResult>('/analyzer/inspect-custom', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  getTrackedApplications: () => apiFetch<TrackedApplicationItem[]>('/applications'),
  saveTrackedApplication: (payload: {
    position_id: string;
    status?: TrackedApplicationStatus;
    priority_rank?: number | null;
    notes?: string;
    checklist_state?: Partial<ChecklistState>;
  }) =>
    apiFetch<TrackedApplicationItem>('/applications', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  updateTrackedApplication: (
    trackedId: string,
    payload: {
      status?: TrackedApplicationStatus;
      priority_rank?: number;
      notes?: string;
      checklist_state?: Partial<ChecklistState>;
    },
  ) =>
    apiFetch<TrackedApplicationItem>(`/applications/${encodeURIComponent(trackedId)}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
  deleteTrackedApplication: (trackedId: string) =>
    apiFetch<void>(`/applications/${encodeURIComponent(trackedId)}`, {
      method: 'DELETE',
    }),
  getSourceRuns: () => apiFetch<CollectorRunItem[]>('/sources/runs'),
  getQualificationCodes: (params?: {
    education_level?: string;
    category?: string;
    q?: string;
  }) => {
    const qs = new URLSearchParams();
    if (params?.education_level) qs.set('education_level', params.education_level);
    if (params?.category) qs.set('category', params.category);
    if (params?.q) qs.set('q', params.q);
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return apiFetch<{ items: QualificationCodeItem[] }>(`/catalogs/qualification-codes${suffix}`);
  },
  getNotificationChannels: () =>
    apiFetch<NotificationChannelSettings>('/notifications/channels'),
  updateNotificationChannels: (payload: {
    in_app_enabled: boolean;
    email_enabled: boolean;
    email_address: string | null;
    telegram_enabled: boolean;
    telegram_chat_id: string | null;
    deadline_reminder_days: number;
    min_match_score_to_notify: number;
  }) =>
    apiFetch<NotificationChannelSettings>('/notifications/channels', {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),
  testNotificationChannels: () =>
    apiFetch<NotificationChannelSettings>('/notifications/channels/test', {
      method: 'POST',
    }),
  inspectOsymTable: (payload: {
    table_text?: string | null;
    file_base64?: string | null;
    guide_period?: string;
    profile: CandidateProfilePayload;
  }) =>
    apiFetch<OsymTableInspectResult>('/analyzer/inspect-osym-table', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  getSystemReadiness: () => apiFetch<SystemReadiness>('/health/ready'),
  getSystemMetrics: () => apiFetch<SystemMetrics>('/health/metrics'),
  importOsymGuideOfficial: (payload: {
    guide_title: string;
    guide_period: string;
    official_source_url: string;
    application_start: string;
    application_end: string;
    table_text: string;
  }) =>
    apiFetch<OsymGuideImportResult>('/sources/import-osym-guide', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
};
