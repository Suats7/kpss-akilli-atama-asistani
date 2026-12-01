from __future__ import annotations

import base64
import binascii
from datetime import timedelta
from decimal import Decimal
import re

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import Field, field_validator

from app.analyzer.osym_guide_importer import (
    MAX_TABLE_BYTES,
    decode_uploaded_table_bytes,
    parse_osym_tabular_text,
)
from app.analyzer.schemas import (
    AnnouncementExplanationResponse,
    CustomInspectPositionOut,
    CustomInspectResponse,
    InspectCriterionOut,
    OsymTableInspectResponse,
    OsymTableRowOut,
)
from app.analyzer.service import (
    analyze_raw_announcement_positions,
    explain_match_for_candidate,
)
from app.api.routes_matching import _snapshot_from_input
from app.api.schemas import CandidateProfileInput, StrictModel
from app.collectors.pdf_extractor import extract_text_from_pdf_bytes
from app.collectors.turkish_dates import parse_turkish_date_range
from app.db.base import utc_now
from app.db.models import Announcement, AnnouncementPosition, OfficialSource
from app.matching.engine import evaluate_position
from app.security.csrf import verify_csrf_protection
from app.security.rate_limit import make_rate_limit_dependency
from app.security.sanitizer import sanitize_plain_text

router = APIRouter(tags=["Özel İlan & PDF Analizörü"])
inspect_rate_limit = make_rate_limit_dependency("custom_inspect", limit=10, window_seconds=60)

MAX_PDF_BYTES = 4 * 1024 * 1024  # 4 MB
SOURCE_NOTICE = (
    "KULLANICI YÜKLEMESİ — Bu analiz yalnızca anlık bellek-içi ön inceleme içindir; "
    "genel ilan veritabanına kaydedilmez. Tüm şartları orijinal resmî belgeden teyit ediniz."
)


class CustomInspectRequest(StrictModel):
    title: str | None = Field(default=None, max_length=240)
    institution_name: str | None = Field(default=None, max_length=200)
    raw_text: str | None = Field(default=None, max_length=40000)
    pdf_base64: str | None = Field(default=None, max_length=5_600_000)
    profile: CandidateProfileInput
    use_ai: bool = False

    @field_validator("title", "institution_name")
    @classmethod
    def _clean_short(cls, v: str | None) -> str | None:
        if v is None:
            return None
        cleaned = sanitize_plain_text(v, max_len=240)
        return cleaned or None


def _sanitize_multiline_text(raw: str, max_len: int = 25000) -> str:
    lines: list[str] = []
    total = 0
    for line in re.split(r"\r?\n", raw):
        cleaned = sanitize_plain_text(line, max_len=1500)
        if not cleaned:
            continue
        lines.append(cleaned)
        total += len(cleaned) + 1
        if total >= max_len:
            break
    joined = "\n".join(lines)
    if len(joined) > max_len:
        return joined[: max_len - 1].rstrip() + "…"
    return joined


@router.post(
    "/analyzer/inspect-custom",
    response_model=CustomInspectResponse,
    dependencies=[Depends(verify_csrf_protection), Depends(inspect_rate_limit)],
)
def inspect_custom_announcement(payload: CustomInspectRequest) -> CustomInspectResponse:
    pdf_text = ""
    if payload.pdf_base64:
        b64_payload = payload.pdf_base64.strip()
        if b64_payload.lower().startswith("data:"):
            parts = b64_payload.split(",", 1)
            if len(parts) != 2:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Geçersiz PDF veri URI biçimi.",
                )
            b64_payload = parts[1].strip()
        try:
            pdf_bytes = base64.b64decode(b64_payload, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="PDF içeriği base64 olarak çözümlenemedi.",
            ) from exc

        if len(pdf_bytes) > MAX_PDF_BYTES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="PDF dosyası 4 MB sınırını aşamaz.",
            )
        if not pdf_bytes.lstrip().startswith(b"%PDF-"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Geçersiz PDF dosyası. Yalnızca geçerli %PDF- belgeleri analiz edilebilir.",
            )
        pdf_text = extract_text_from_pdf_bytes(pdf_bytes, max_pages=20, max_chars=25000)
        if not pdf_text:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="PDF dosyasından okunabilir metin çıkarılamadı (yalnızca taranmış görsel olabilir).",
            )

    user_text = _sanitize_multiline_text(payload.raw_text, max_len=25000) if payload.raw_text else ""
    combined_text = "\n".join(part for part in (user_text, pdf_text) if part).strip()
    if len(combined_text) < 20:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Analiz için en az 20 karakterlik ilan metni veya okunabilir PDF içeriği gereklidir.",
        )

    effective_title = payload.title or "Kullanıcı Yüklemesi — Personel Alım Ön İncelemesi"
    effective_inst = payload.institution_name or "Kullanıcı Yüklemesi (Teyit Gerekli)"

    now = utc_now()
    parsed_dates = parse_turkish_date_range(combined_text, reference_now=now)
    if parsed_dates:
        start_dt, end_dt = parsed_dates
        date_inferred = False
        detected_dates_label = f"{start_dt.strftime('%d.%m.%Y')} – {end_dt.strftime('%d.%m.%Y')}"
    else:
        start_dt = now
        end_dt = now + timedelta(days=30)
        date_inferred = True
        detected_dates_label = "Belirgin tarih aralığı tespit edilmedi (30 günlük geçici değerlendirme penceresi)"

    parsed_positions = analyze_raw_announcement_positions(effective_title, combined_text)
    snap, _ = _snapshot_from_input(payload.profile)

    transient_source = OfficialSource(
        code="custom_upload",
        name="Kullanıcı Yüklemesi",
        category="KULLANICI",
        base_url="https://www.kariyerkapisi.gov.tr/",
        feed_url="https://www.kariyerkapisi.gov.tr/",
    )
    transient_ann = Announcement(
        id="custom-transient-ann",
        source_id="custom-transient-src",
        external_id="CUSTOM-TRANSIENT",
        title=effective_title,
        institution_name=effective_inst,
        institution_type="KAMU_KURUMU",
        recruitment_type="SOZLESMELI_4B",
        source_url="https://www.kariyerkapisi.gov.tr/",
        content_hash="custom-transient-hash",
        verification_status="UNVERIFIED_EXTERNAL",
        is_demo=False,
        published_at=now,
        application_start=start_dt,
        application_end=end_dt,
        last_checked_at=now,
        official_conditions_text=combined_text[:12000],
    )
    transient_ann.source = transient_source

    position_outs: list[CustomInspectPositionOut] = []
    best_pair: tuple[AnnouncementPosition, object] | None = None
    best_score = -1

    for idx, parsed in enumerate(parsed_positions):
        transient_pos = AnnouncementPosition(
            id=f"custom-pos-{idx + 1}",
            announcement_id=transient_ann.id,
            position_title=parsed.position_title,
            city=parsed.city,
            quota=parsed.quota,
            education_level=parsed.education_level,
            score_type=parsed.score_type,
            min_kpss_score=(
                Decimal(str(parsed.min_kpss_score)) if parsed.min_kpss_score is not None else None
            ),
            required_departments=parsed.required_departments,
            required_grad_codes=parsed.required_grad_codes,
            required_extra_codes=parsed.required_extra_codes,
            max_age=parsed.max_age,
            required_licenses=parsed.required_licenses,
            required_certificates=parsed.required_certificates,
            min_yds_score=(
                Decimal(str(parsed.min_yds_score)) if parsed.min_yds_score is not None else None
            ),
            special_conditions=parsed.special_conditions,
            historical_cutoff_score=None,
            historical_cutoff_period=None,
        )
        match = evaluate_position(snap, transient_ann, transient_pos, now_utc=now)
        if match.match_score > best_score:
            best_score = match.match_score
            best_pair = (transient_pos, match)

        position_outs.append(
            CustomInspectPositionOut(
                parsed=parsed,
                eligibility_status=match.eligibility_status,
                is_eligible=match.is_eligible,
                match_score=match.match_score,
                criteria=[
                    InspectCriterionOut(
                        key=c.key,
                        label=c.label,
                        status=c.status,
                        candidate_value=c.candidate_value,
                        required_value=c.required_value,
                        explanation=c.explanation,
                    )
                    for c in match.criteria
                ],
                ineligibility_reasons=match.ineligibility_reasons,
                warnings=match.warnings,
            )
        )

    ai_explanation: AnnouncementExplanationResponse | None = None
    if payload.use_ai and best_pair is not None:
        best_pos, best_match = best_pair
        ai_explanation = explain_match_for_candidate(
            announcement=transient_ann,
            position=best_pos,
            match_result=best_match,  # type: ignore[arg-type]
            use_ai=True,
        )

    preview = combined_text[:1200] + ("…" if len(combined_text) > 1200 else "")
    return CustomInspectResponse(
        title=effective_title,
        institution_name=effective_inst,
        source_notice=SOURCE_NOTICE,
        detected_dates_label=detected_dates_label,
        date_inferred=date_inferred,
        extracted_char_count=len(combined_text),
        extracted_text_preview=preview,
        position_count=len(position_outs),
        positions=position_outs,
        ai_explanation=ai_explanation,
    )


class OsymTableInspectRequest(StrictModel):
    table_text: str | None = Field(default=None, max_length=500_000)
    file_base64: str | None = Field(default=None, max_length=2_800_000)
    guide_period: str = Field(default="KPSS 2026 Merkezi Yerleştirme", min_length=3, max_length=64)
    profile: CandidateProfileInput


@router.post(
    "/analyzer/inspect-osym-table",
    response_model=OsymTableInspectResponse,
    dependencies=[Depends(verify_csrf_protection), Depends(inspect_rate_limit)],
)
def inspect_osym_table(payload: OsymTableInspectRequest) -> OsymTableInspectResponse:
    """Adayın yüklediği ÖSYM kılavuz tablosunu DB'ye yazmadan bellek içinde toplu eşleştirir."""
    raw_table = (payload.table_text or "").strip()
    if payload.file_base64:
        b64_payload = payload.file_base64.strip()
        if b64_payload.lower().startswith("data:"):
            parts = b64_payload.split(",", 1)
            if len(parts) != 2:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Geçersiz dosya veri URI biçimi.",
                )
            b64_payload = parts[1].strip()
        try:
            raw_bytes = base64.b64decode(b64_payload, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Tablo dosyası base64 olarak çözümlenemedi.",
            ) from exc
        if len(raw_bytes) > MAX_TABLE_BYTES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Kılavuz tablo dosyası 2 MB sınırını aşamaz.",
            )
        decoded = decode_uploaded_table_bytes(raw_bytes)
        raw_table = decoded if not raw_table else f"{raw_table}\n{decoded}"

    if not raw_table:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Analiz için CSV/TSV tablo metni veya dosyası gereklidir.",
        )

    parsed_rows, parse_warnings = parse_osym_tabular_text(
        raw_table, default_period=payload.guide_period
    )
    if not parsed_rows:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=parse_warnings[0] if parse_warnings else "Tablodan geçerli kadro satırı çıkarılamadı.",
        )

    now = utc_now()
    snap, _ = _snapshot_from_input(payload.profile)
    transient_source = OfficialSource(
        code="osym_table_upload",
        name="ÖSYM Tablo Ön İncelemesi",
        category="MERKEZI_SINAV",
        base_url="https://www.osym.gov.tr",
        feed_url="https://www.osym.gov.tr",
    )

    row_outs: list[OsymTableRowOut] = []
    eligible_count = 0
    conditional_count = 0
    ineligible_count = 0

    for idx, r in enumerate(parsed_rows):
        transient_ann = Announcement(
            id=f"osym-table-ann-{idx}",
            source_id="osym-table-src",
            external_id=r.kadro_kodu,
            title=f"{payload.guide_period} — {r.kadro_kodu}",
            institution_name=r.institution_name,
            institution_type="MERKEZI_SINAV",
            recruitment_type="MERKEZI_ATAMA",
            source_url="https://www.osym.gov.tr",
            content_hash=f"osym-table-hash-{idx}",
            verification_status="UNVERIFIED_EXTERNAL",
            is_demo=False,
            published_at=now,
            application_start=now,
            application_end=now + timedelta(days=15),
            last_checked_at=now,
            official_conditions_text="; ".join(r.special_conditions) or r.position_title,
        )
        transient_ann.source = transient_source
        transient_pos = AnnouncementPosition(
            id=f"osym-table-pos-{idx}",
            announcement_id=transient_ann.id,
            position_title=r.position_title,
            city=r.city,
            quota=r.quota,
            education_level=r.education_level,
            score_type=r.score_type,
            min_kpss_score=(
                Decimal(str(r.min_kpss_score)) if r.min_kpss_score is not None else None
            ),
            required_departments=r.required_departments,
            required_grad_codes=r.required_grad_codes,
            required_extra_codes=r.required_extra_codes,
            max_age=None,
            required_licenses=[],
            required_certificates=[],
            min_yds_score=None,
            special_conditions=r.special_conditions,
            historical_cutoff_score=(
                Decimal(str(r.historical_cutoff_score))
                if r.historical_cutoff_score is not None
                else None
            ),
            historical_cutoff_period=r.historical_cutoff_period,
        )
        match = evaluate_position(snap, transient_ann, transient_pos, now_utc=now)
        if match.eligibility_status == "ELIGIBLE":
            eligible_count += 1
        elif match.eligibility_status == "CONDITIONAL_CHECK":
            conditional_count += 1
        else:
            ineligible_count += 1

        row_outs.append(
            OsymTableRowOut(
                kadro_kodu=r.kadro_kodu,
                institution_name=r.institution_name,
                position_title=r.position_title,
                city=r.city,
                quota=r.quota,
                education_level=r.education_level,
                score_type=r.score_type,
                required_grad_codes=r.required_grad_codes,
                required_extra_codes=r.required_extra_codes,
                historical_cutoff_score=r.historical_cutoff_score,
                historical_cutoff_period=r.historical_cutoff_period,
                score_delta=(
                    match.placement_reference.score_delta
                    if match.placement_reference is not None
                    else None
                ),
                outlook=(
                    match.placement_reference.outlook
                    if match.placement_reference is not None
                    else None
                ),
                eligibility_status=match.eligibility_status,
                is_eligible=match.is_eligible,
                match_score=match.match_score,
                criteria=[
                    InspectCriterionOut(
                        key=c.key,
                        label=c.label,
                        status=c.status,
                        candidate_value=c.candidate_value,
                        required_value=c.required_value,
                        explanation=c.explanation,
                    )
                    for c in match.criteria
                ],
                ineligibility_reasons=match.ineligibility_reasons,
                warnings=match.warnings,
            )
        )

    prio = {"ELIGIBLE": 0, "CONDITIONAL_CHECK": 1, "INELIGIBLE": 2}
    row_outs.sort(
        key=lambda row: (
            prio.get(row.eligibility_status, 9),
            -row.match_score,
            -(row.score_delta if row.score_delta is not None else -999.0),
        )
    )

    return OsymTableInspectResponse(
        source_notice=(
            "KULLANICI YÜKLEMESİ — Bu ÖSYM kılavuz tablosu yalnızca anlık bellek-içi toplu ön inceleme "
            "içindir; genel ilan veritabanına kaydedilmez. Tercih öncesi ÖSYM resmî kılavuzunu teyit ediniz."
        ),
        guide_period=payload.guide_period,
        total_rows=len(row_outs),
        eligible_count=eligible_count,
        conditional_count=conditional_count,
        ineligible_count=ineligible_count,
        parse_warnings=parse_warnings,
        rows=row_outs,
    )

