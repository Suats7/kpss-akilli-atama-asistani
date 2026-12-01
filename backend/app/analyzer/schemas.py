from __future__ import annotations

from pydantic import BaseModel, Field


class ParsedAnnouncementRequirements(BaseModel):
    position_title: str = Field(default="Kamu Personeli", max_length=200)
    city: str = Field(default="Türkiye Geneli", max_length=80)
    quota: int = Field(default=1, ge=1, le=50000)
    education_level: str = Field(default="LISANS")
    score_type: str = Field(default="P3")
    min_kpss_score: float | None = Field(default=None, ge=0, le=100)
    required_departments: list[str] = Field(default_factory=list)
    required_grad_codes: list[str] = Field(default_factory=list)
    required_extra_codes: list[str] = Field(default_factory=list)
    max_age: int | None = Field(default=None, ge=18, le=65)
    required_licenses: list[str] = Field(default_factory=list)
    required_certificates: list[str] = Field(default_factory=list)
    min_yds_score: float | None = Field(default=None, ge=0, le=100)
    special_conditions: list[str] = Field(default_factory=list)
    summary: str = Field(default="")
    parser_confidence: int = Field(default=70, ge=0, le=100)
    extraction_notes: list[str] = Field(default_factory=list)


class GeminiExplanationSchema(BaseModel):
    summary_tr: str = Field(description="İlanın kısa, net ve resmi gerçeklere sadık Türkçe özeti.")
    eligibility_summary_tr: str = Field(
        description="Adayın başvuru durumunu ve varsa eksik şartlarını anlatan sade Türkçe açıklama."
    )
    checklist_highlights: list[str] = Field(
        description="Başvuru öncesinde adayın mutlaka kontrol etmesi gereken 3-5 madde."
    )
    warning_notes: list[str] = Field(
        description="Özel şartlar, taban puan farkı veya belge doğrulaması için uyarılar."
    )


class AnnouncementExplanationResponse(BaseModel):
    summary_tr: str
    eligibility_summary_tr: str
    checklist_highlights: list[str]
    warning_notes: list[str]
    provider: str
    disclaimer: str


class InspectCriterionOut(BaseModel):
    key: str
    label: str
    status: str
    candidate_value: str
    required_value: str
    explanation: str


class CustomInspectPositionOut(BaseModel):
    parsed: ParsedAnnouncementRequirements
    eligibility_status: str
    is_eligible: bool
    match_score: int
    criteria: list[InspectCriterionOut]
    ineligibility_reasons: list[str]
    warnings: list[str]


class CustomInspectResponse(BaseModel):
    title: str
    institution_name: str
    source_notice: str
    detected_dates_label: str
    date_inferred: bool
    extracted_char_count: int
    extracted_text_preview: str
    position_count: int
    positions: list[CustomInspectPositionOut]
    ai_explanation: AnnouncementExplanationResponse | None = None


class OsymTableRowOut(BaseModel):
    kadro_kodu: str
    institution_name: str
    position_title: str
    city: str
    quota: int
    education_level: str
    score_type: str
    required_grad_codes: list[str]
    required_extra_codes: list[str]
    historical_cutoff_score: float | None
    historical_cutoff_period: str | None
    score_delta: float | None
    outlook: str | None
    eligibility_status: str
    is_eligible: bool
    match_score: int
    criteria: list[InspectCriterionOut]
    ineligibility_reasons: list[str]
    warnings: list[str]


class OsymTableInspectResponse(BaseModel):
    source_notice: str
    guide_period: str
    total_rows: int
    eligible_count: int
    conditional_count: int
    ineligible_count: int
    parse_warnings: list[str]
    rows: list[OsymTableRowOut]

