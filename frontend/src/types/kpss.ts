export type EducationLevel = 'ORTAOGRETIM' | 'ONLISANS' | 'LISANS';

export type EligibilityStatus = 'ELIGIBLE' | 'CONDITIONAL_CHECK' | 'INELIGIBLE';

export type LifecycleStatus = 'ACTIVE' | 'UPCOMING' | 'EXPIRED';

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: string;
  created_at: string;
}

export interface CandidateProfile {
  kpss_score: number;
  kpss_year: number;
  education_level: EducationLevel;
  diploma_type: string;
  department_name: string;
  score_type: string;
  birth_year: number | null;
  driver_licenses: string[];
  certificates: string[];
  yds_score: number | null;
  qualification_codes: string[];
  preferred_cities: string[];
  notifications_enabled: boolean;
  updated_at?: string | null;
}

export interface CriterionCheck {
  key: string;
  label: string;
  status: 'PASS' | 'FAIL' | 'WARNING' | 'INFO';
  candidate_value: string;
  required_value: string;
  explanation: string;
}

export interface PlacementReference {
  cutoff_score: number;
  cutoff_period: string;
  score_delta: number;
  outlook: string;
  disclaimer: string;
}

export interface Position {
  id: string;
  position_title: string;
  city: string;
  quota: number;
  education_level: EducationLevel;
  score_type: string;
  min_kpss_score: number | null;
  required_departments: string[];
  required_grad_codes: string[];
  required_extra_codes: string[];
  max_age: number | null;
  required_licenses: string[];
  required_certificates: string[];
  min_yds_score: number | null;
  special_conditions: string[];
  historical_cutoff_score: number | null;
  historical_cutoff_period: string | null;
}

export interface Announcement {
  id: string;
  external_id: string;
  title: string;
  institution_name: string;
  institution_type: string;
  recruitment_type: string;
  source_code: string;
  source_name: string;
  source_url: string;
  verification_status: 'VERIFIED_OFFICIAL' | 'UNVERIFIED_EXTERNAL' | 'DEMO_SAMPLE';
  is_demo: boolean;
  lifecycle_status: LifecycleStatus;
  published_at: string;
  application_start: string;
  application_end: string;
  last_checked_at: string;
  official_conditions_text: string;
  positions: Position[];
}

export interface MatchedPositionCard {
  announcement: Announcement;
  position: Position;
  lifecycle_status: LifecycleStatus;
  eligibility_status: EligibilityStatus;
  is_eligible: boolean;
  match_score: number;
  criteria: CriterionCheck[];
  ineligibility_reasons: string[];
  warnings: string[];
  placement_reference: PlacementReference | null;
}

export interface DashboardSummary {
  eligible_count: number;
  conditional_count: number;
  ineligible_count: number;
  new_last_7_days: number;
  closing_soon_count: number;
  active_total: number;
  demo_count: number;
  verified_count: number;
}

export interface MatchingFeed {
  candidate: CandidateProfile;
  summary: DashboardSummary;
  items: MatchedPositionCard[];
}

export interface ExplanationResult {
  summary_tr: string;
  eligibility_summary_tr: string;
  checklist_highlights: string[];
  warning_notes: string[];
  provider: string;
  disclaimer: string;
}

export interface NotificationItem {
  id: string;
  announcement_id: string;
  position_id: string | null;
  title: string;
  message: string;
  is_read: boolean;
  created_at: string;
}

export interface OfficialSource {
  code: string;
  name: string;
  category: string;
  base_url: string;
  feed_url: string;
  is_enabled: boolean;
  last_checked_at: string | null;
  last_status: string;
  last_error: string | null;
}

export interface DepartmentOption {
  education_level: EducationLevel;
  name: string;
  qualification_codes: string[];
}

export type TrackedApplicationStatus =
  | 'PLANNED'
  | 'PREPARING'
  | 'APPLIED'
  | 'INTERVIEW'
  | 'RESULTED';

export interface ChecklistState {
  kpss_sonuc: boolean;
  diploma_mezuniyet: boolean;
  nitelik_sertifika: boolean;
  kimlik_beyan: boolean;
  resmi_portal_onay: boolean;
}

export interface TrackedApplicationItem {
  id: string;
  position_id: string;
  announcement_id: string;
  status: TrackedApplicationStatus;
  priority_rank: number;
  notes: string;
  checklist_state: ChecklistState;
  created_at: string;
  updated_at: string;
  announcement: Announcement;
  position: Position;
  eligibility_status: string | null;
  match_score: number | null;
  is_local_only?: boolean;
}

export interface ScoreCurvePoint {
  score: number;
  eligible_count: number;
  conditional_count: number;
  accessible_count: number;
  delta_from_current: number;
  is_current: boolean;
}

export interface UnlockOpportunity {
  key: string;
  label: string;
  description: string;
  action_type: 'SCORE' | 'CERTIFICATE' | 'LICENSE' | 'YDS' | string;
  unlocked_count: number;
  sample_positions: string[];
}

export interface BreakdownBucket {
  key: string;
  label: string;
  total: number;
  eligible: number;
  conditional: number;
  ineligible: number;
}

export interface CityBreakdown {
  city: string;
  total: number;
  eligible: number;
  quota_sum: number;
}

export interface DeadlineBuckets {
  '0_3_days': number;
  '4_7_days': number;
  '8_14_days': number;
  '15_plus_days': number;
  upcoming: number;
}

export interface CutoffComparison {
  competitive: number;
  borderline: number;
  low_chance: number;
  no_reference: number;
}

export interface CareerInsights {
  baseline: {
    eligible_count: number;
    conditional_count: number;
    ineligible_count: number;
    total_positions: number;
    avg_match_score: number;
  };
  score_curve: ScoreCurvePoint[];
  unlock_opportunities: UnlockOpportunity[];
  by_institution_type: BreakdownBucket[];
  by_city: CityBreakdown[];
  deadline_buckets: DeadlineBuckets;
  cutoff_comparison: CutoffComparison;
}

export interface ParsedCustomPosition {
  position_title: string;
  city: string;
  quota: number;
  education_level: string;
  score_type: string;
  min_kpss_score: number | null;
  required_departments: string[];
  required_grad_codes: string[];
  required_extra_codes: string[];
  max_age: number | null;
  required_licenses: string[];
  required_certificates: string[];
  min_yds_score: number | null;
  special_conditions: string[];
  summary: string;
  parser_confidence: number;
  extraction_notes: string[];
}

export interface CustomInspectPosition {
  parsed: ParsedCustomPosition;
  eligibility_status: EligibilityStatus;
  is_eligible: boolean;
  match_score: number;
  criteria: CriterionCheck[];
  ineligibility_reasons: string[];
  warnings: string[];
}

export interface CustomInspectResult {
  title: string;
  institution_name: string;
  source_notice: string;
  detected_dates_label: string;
  date_inferred: boolean;
  extracted_char_count: number;
  extracted_text_preview: string;
  position_count: number;
  positions: CustomInspectPosition[];
  ai_explanation: ExplanationResult | null;
}

export interface CollectorRunItem {
  id: string;
  source_code: string;
  source_name: string;
  started_at: string;
  finished_at: string | null;
  duration_ms: number | null;
  status: string;
  fetched_count: number;
  new_count: number;
  updated_count: number;
  error_message: string | null;
}

export interface QualificationCodeItem {
  code: string;
  education_level: string;
  category: string;
  title: string;
  description: string;
  matched_departments: string[];
  active_position_count: number;
}

export interface NotificationChannelPref {
  in_app_enabled: boolean;
  email_enabled: boolean;
  email_address: string | null;
  telegram_enabled: boolean;
  telegram_chat_id_masked: string | null;
  deadline_reminder_days: number;
  min_match_score_to_notify: number;
  updated_at?: string | null;
}

export interface NotificationDeliveryLog {
  id: string;
  channel: string;
  status: 'SENT' | 'SKIPPED_NOT_CONFIGURED' | 'FAILED' | string;
  recipient_masked: string;
  subject: string;
  detail: string;
  created_at: string;
}

export interface NotificationChannelSettings {
  pref: NotificationChannelPref;
  smtp_configured: boolean;
  telegram_configured: boolean;
  recent_logs: NotificationDeliveryLog[];
}

export interface OsymTableRowResult {
  kadro_kodu: string;
  institution_name: string;
  position_title: string;
  city: string;
  quota: number;
  education_level: string;
  score_type: string;
  required_grad_codes: string[];
  required_extra_codes: string[];
  historical_cutoff_score: number | null;
  historical_cutoff_period: string | null;
  score_delta: number | null;
  outlook: string | null;
  eligibility_status: EligibilityStatus;
  is_eligible: boolean;
  match_score: number;
  criteria: CriterionCheck[];
  ineligibility_reasons: string[];
  warnings: string[];
}

export interface OsymTableInspectResult {
  source_notice: string;
  guide_period: string;
  total_rows: number;
  eligible_count: number;
  conditional_count: number;
  ineligible_count: number;
  parse_warnings: string[];
  rows: OsymTableRowResult[];
}

export interface SystemReadiness {
  status: string;
  db_ok: boolean;
  schema_ready: boolean;
  redis_configured: boolean;
  smtp_configured: boolean;
  telegram_configured: boolean;
  gemini_configured: boolean;
  scheduler_enabled: boolean;
  timestamp: string;
}

export interface SystemMetrics {
  verified_announcements: number;
  demo_announcements: number;
  total_positions: number;
  tracked_applications: number;
  collector_runs_success: number;
  collector_runs_failed: number;
  timestamp: string;
}

export interface OsymGuideImportResult {
  announcement_id: string;
  imported_positions: number;
  already_exists: boolean;
  parse_warnings: string[];
}


