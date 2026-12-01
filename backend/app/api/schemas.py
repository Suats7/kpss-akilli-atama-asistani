from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.matching.catalogs import ALLOWED_SCORE_TYPES_BY_LEVEL, DEFAULT_SCORE_TYPE_BY_LEVEL
from app.security.password import validate_password_policy
from app.security.sanitizer import sanitize_plain_text


def _ensure_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


UtcDatetime = Annotated[datetime, AfterValidator(_ensure_utc)]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class RegisterRequest(StrictModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=10, max_length=128)

    @field_validator("full_name")
    @classmethod
    def _clean_name(cls, v: str) -> str:
        cleaned = sanitize_plain_text(v, max_len=120)
        if len(cleaned) < 2:
            raise ValueError("Ad soyad en az 2 karakter olmalıdır.")
        return cleaned

    @field_validator("password")
    @classmethod
    def _check_password(cls, v: str) -> str:
        validate_password_policy(v)
        return v


class LoginRequest(StrictModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserOut(BaseModel):
    id: str
    email: EmailStr
    full_name: str
    role: str
    created_at: UtcDatetime


class AuthResponse(BaseModel):
    user: UserOut
    csrf_token: str


class CsrfResponse(BaseModel):
    csrf_token: str


class CandidateProfileInput(StrictModel):
    kpss_score: float = Field(ge=0.0, le=100.0)
    kpss_year: int = Field(default=2026, ge=2020, le=2032)
    education_level: Literal["ORTAOGRETIM", "ONLISANS", "LISANS"]
    diploma_type: str = Field(default="Lisans Diploması", min_length=2, max_length=80)
    department_name: str = Field(min_length=2, max_length=160)
    score_type: str = Field(default="P3", pattern=r"^P(93|94|[1-9]|[1-3]\d|4[0-8])$")
    birth_year: int | None = Field(default=None, ge=1955, le=2012)
    driver_licenses: list[str] = Field(default_factory=list, max_length=8)
    certificates: list[str] = Field(default_factory=list, max_length=15)
    yds_score: float | None = Field(default=None, ge=0.0, le=100.0)
    qualification_codes: list[str] = Field(default_factory=list, max_length=25)
    preferred_cities: list[str] = Field(default_factory=list, max_length=20)
    notifications_enabled: bool = True

    @field_validator("diploma_type", "department_name")
    @classmethod
    def _clean_text_fields(cls, v: str) -> str:
        cleaned = sanitize_plain_text(v, max_len=160)
        if len(cleaned) < 2:
            raise ValueError("Metin alanı en az 2 karakter olmalıdır.")
        return cleaned

    @field_validator("driver_licenses")
    @classmethod
    def _clean_licenses(cls, items: list[str]) -> list[str]:
        allowed = {"A", "A1", "A2", "B", "BE", "C", "CE", "D", "DE", "E"}
        cleaned: list[str] = []
        for item in items:
            val = sanitize_plain_text(item, max_len=8).upper()
            if val in allowed and val not in cleaned:
                cleaned.append(val)
        return cleaned

    @field_validator("certificates", "preferred_cities")
    @classmethod
    def _clean_str_list(cls, items: list[str]) -> list[str]:
        out: list[str] = []
        for item in items:
            val = sanitize_plain_text(item, max_len=100)
            if val and val not in out:
                out.append(val)
        return out

    @field_validator("qualification_codes")
    @classmethod
    def _clean_codes(cls, items: list[str]) -> list[str]:
        out: list[str] = []
        for item in items:
            val = item.strip()
            if val.isdigit() and len(val) == 4 and val not in out:
                out.append(val)
        return out

    def normalize_score_type_if_needed(self) -> str:
        allowed = ALLOWED_SCORE_TYPES_BY_LEVEL.get(self.education_level, {"P3"})
        if self.score_type.upper() in allowed:
            return self.score_type.upper()
        return DEFAULT_SCORE_TYPE_BY_LEVEL[self.education_level]


class CandidateProfileOut(BaseModel):
    kpss_score: float
    kpss_year: int
    education_level: str
    diploma_type: str
    department_name: str
    score_type: str
    birth_year: int | None
    driver_licenses: list[str]
    certificates: list[str]
    yds_score: float | None
    qualification_codes: list[str]
    preferred_cities: list[str]
    notifications_enabled: bool
    updated_at: UtcDatetime | None = None


class CriterionCheckOut(BaseModel):
    key: str
    label: str
    status: str
    candidate_value: str
    required_value: str
    explanation: str


class PlacementReferenceOut(BaseModel):
    cutoff_score: float
    cutoff_period: str
    score_delta: float
    outlook: str
    disclaimer: str


class PositionOut(BaseModel):
    id: str
    position_title: str
    city: str
    quota: int
    education_level: str
    score_type: str
    min_kpss_score: float | None
    required_departments: list[str]
    required_grad_codes: list[str]
    required_extra_codes: list[str]
    max_age: int | None
    required_licenses: list[str]
    required_certificates: list[str]
    min_yds_score: float | None
    special_conditions: list[str]
    historical_cutoff_score: float | None
    historical_cutoff_period: str | None


class AnnouncementOut(BaseModel):
    id: str
    external_id: str
    title: str
    institution_name: str
    institution_type: str
    recruitment_type: str
    source_code: str
    source_name: str
    source_url: str
    verification_status: str
    is_demo: bool
    lifecycle_status: str
    published_at: UtcDatetime
    application_start: UtcDatetime
    application_end: UtcDatetime
    last_checked_at: UtcDatetime
    official_conditions_text: str
    positions: list[PositionOut]


class MatchedPositionCardOut(BaseModel):
    announcement: AnnouncementOut
    position: PositionOut
    lifecycle_status: str
    eligibility_status: str
    is_eligible: bool
    match_score: int
    criteria: list[CriterionCheckOut]
    ineligibility_reasons: list[str]
    warnings: list[str]
    placement_reference: PlacementReferenceOut | None


class DashboardSummaryOut(BaseModel):
    eligible_count: int
    conditional_count: int
    ineligible_count: int
    new_last_7_days: int
    closing_soon_count: int
    active_total: int
    demo_count: int
    verified_count: int


class MatchingFeedOut(BaseModel):
    candidate: CandidateProfileOut
    summary: DashboardSummaryOut
    items: list[MatchedPositionCardOut]


class SimulateMatchRequest(StrictModel):
    profile: CandidateProfileInput
    include_demo: bool = True
    include_expired: bool = False
    city: str | None = Field(default=None, max_length=80)
    source_code: str | None = Field(default=None, max_length=64)
    q: str | None = Field(default=None, max_length=120)


class ExplainRequest(StrictModel):
    position_id: str = Field(min_length=1, max_length=64)
    profile: CandidateProfileInput | None = None
    use_ai: bool = True


class NotificationOut(BaseModel):
    id: str
    announcement_id: str
    position_id: str | None
    title: str
    message: str
    is_read: bool
    created_at: UtcDatetime


class OfficialSourceOut(BaseModel):
    code: str
    name: str
    category: str
    base_url: str
    feed_url: str
    is_enabled: bool
    last_checked_at: UtcDatetime | None
    last_status: str
    last_error: str | None


class SourceSyncRequest(StrictModel):
    source_codes: list[str] | None = Field(default=None, max_length=10)


class InsightsBaselineOut(BaseModel):
    eligible_count: int
    conditional_count: int
    ineligible_count: int
    total_positions: int
    avg_match_score: float


class ScoreCurvePointOut(BaseModel):
    score: float
    eligible_count: int
    conditional_count: int
    accessible_count: int
    delta_from_current: int
    is_current: bool


class UnlockOpportunityOut(BaseModel):
    key: str
    label: str
    description: str
    action_type: str
    unlocked_count: int
    sample_positions: list[str]


class BreakdownBucketOut(BaseModel):
    key: str
    label: str
    total: int
    eligible: int
    conditional: int
    ineligible: int


class CityBreakdownOut(BaseModel):
    city: str
    total: int
    eligible: int
    quota_sum: int


class DeadlineBucketsOut(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    days_0_3: int = Field(alias="0_3_days")
    days_4_7: int = Field(alias="4_7_days")
    days_8_14: int = Field(alias="8_14_days")
    days_15_plus: int = Field(alias="15_plus_days")
    upcoming: int


class CutoffComparisonOut(BaseModel):
    competitive: int
    borderline: int
    low_chance: int
    no_reference: int


class CareerInsightsOut(BaseModel):
    baseline: InsightsBaselineOut
    score_curve: list[ScoreCurvePointOut]
    unlock_opportunities: list[UnlockOpportunityOut]
    by_institution_type: list[BreakdownBucketOut]
    by_city: list[CityBreakdownOut]
    deadline_buckets: DeadlineBucketsOut
    cutoff_comparison: CutoffComparisonOut


TrackedApplicationStatusLiteral = Literal[
    "PLANNED",
    "PREPARING",
    "APPLIED",
    "INTERVIEW",
    "RESULTED",
]


class TrackedApplicationCreateRequest(StrictModel):
    position_id: str = Field(min_length=1, max_length=64)
    status: TrackedApplicationStatusLiteral = "PLANNED"
    priority_rank: int | None = Field(default=None, ge=1, le=30)
    notes: str = Field(default="", max_length=1000)
    checklist_state: dict[str, bool] | None = None

    @field_validator("notes")
    @classmethod
    def _clean_notes(cls, v: str) -> str:
        return sanitize_plain_text(v, max_len=1000)


class TrackedApplicationUpdateRequest(StrictModel):
    status: TrackedApplicationStatusLiteral | None = None
    priority_rank: int | None = Field(default=None, ge=1, le=30)
    notes: str | None = Field(default=None, max_length=1000)
    checklist_state: dict[str, bool] | None = None

    @field_validator("notes")
    @classmethod
    def _clean_notes(cls, v: str | None) -> str | None:
        if v is None:
            return None
        return sanitize_plain_text(v, max_len=1000)


class TrackedApplicationOut(BaseModel):
    id: str
    position_id: str
    announcement_id: str
    status: TrackedApplicationStatusLiteral
    priority_rank: int
    notes: str
    checklist_state: dict[str, bool]
    created_at: UtcDatetime
    updated_at: UtcDatetime
    announcement: AnnouncementOut
    position: PositionOut
    eligibility_status: str | None = None
    match_score: int | None = None


class CollectorRunOut(BaseModel):
    id: str
    source_code: str
    source_name: str
    started_at: UtcDatetime
    finished_at: UtcDatetime | None
    duration_ms: int | None
    status: str
    fetched_count: int
    new_count: int
    updated_count: int
    error_message: str | None


class NotificationChannelPrefInput(StrictModel):
    in_app_enabled: bool = True
    email_enabled: bool = False
    email_address: EmailStr | None = None
    telegram_enabled: bool = False
    telegram_chat_id: str | None = Field(default=None, pattern=r"^-?\d{5,20}$")
    deadline_reminder_days: int = Field(default=3, ge=1, le=14)
    min_match_score_to_notify: int = Field(default=60, ge=0, le=100)


class NotificationChannelPrefOut(BaseModel):
    in_app_enabled: bool
    email_enabled: bool
    email_address: str | None
    telegram_enabled: bool
    telegram_chat_id_masked: str | None
    deadline_reminder_days: int
    min_match_score_to_notify: int
    updated_at: UtcDatetime | None = None


class NotificationDeliveryLogOut(BaseModel):
    id: str
    channel: str
    status: str
    recipient_masked: str
    subject: str
    detail: str
    created_at: UtcDatetime


class NotificationChannelSettingsOut(BaseModel):
    pref: NotificationChannelPrefOut
    smtp_configured: bool
    telegram_configured: bool
    recent_logs: list[NotificationDeliveryLogOut]



