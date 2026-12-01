from __future__ import annotations

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.analyzer.schemas import ParsedAnnouncementRequirements
from app.analyzer.service import (
    analyze_raw_announcement,
    analyze_raw_announcement_positions,
)
from app.collectors.base import BaseCollector, CollectorFetchError, SafeHttpFetcher
from app.collectors.institutional import InstitutionalCollector
from app.collectors.iskur import IskurCollector
from app.collectors.kariyer_kapisi import KariyerKapisiCollector
from app.collectors.osym import OsymCollector
from app.collectors.resmi_gazete import ResmiGazeteCollector
from app.db.base import utc_now
from app.db.models import Announcement, AnnouncementPosition, CollectorRun, OfficialSource
from app.db.seed import ensure_reference_data
from app.notifications.service import notify_matching_users_for_announcement
from app.security.ssrf import SSRFBlockedError, validate_official_url


def _position_from_parsed(parsed: ParsedAnnouncementRequirements) -> AnnouncementPosition:
    return AnnouncementPosition(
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


def build_collector_registry(fetcher: SafeHttpFetcher | None = None) -> dict[str, BaseCollector]:
    return {
        "osym": OsymCollector(fetcher=fetcher),
        "kariyer_kapisi": KariyerKapisiCollector(fetcher=fetcher),
        "resmi_gazete": ResmiGazeteCollector(fetcher=fetcher),
        "iskur": IskurCollector(fetcher=fetcher),
        "bakanliklar": InstitutionalCollector(
            source_code="bakanliklar",
            institution_type="BAKANLIK",
            institution_label="T.C. Bakanlık Personel Duyurusu",
            fetcher=fetcher,
        ),
        "universiteler": InstitutionalCollector(
            source_code="universiteler",
            institution_type="UNIVERSITE",
            institution_label="Devlet Üniversitesi Personel Dairesi",
            fetcher=fetcher,
        ),
        "belediyeler": InstitutionalCollector(
            source_code="belediyeler",
            institution_type="BELEDIYE",
            institution_label="Belediye Başkanlığı Personel İlanı",
            fetcher=fetcher,
        ),
    }


def run_source_sync(
    db: Session,
    *,
    source_codes: list[str] | None = None,
    fetcher: SafeHttpFetcher | None = None,
) -> list[dict[str, object]]:
    """Resmî kaynakları tarar; hata durumunda sahte ilan üretmeden FAILED kaydı yazar."""
    ensure_reference_data(db)
    registry = build_collector_registry(fetcher=fetcher)
    sources = list(db.scalars(select(OfficialSource).where(OfficialSource.is_enabled.is_(True))).all())
    if source_codes:
        allowed = set(source_codes)
        sources = [s for s in sources if s.code in allowed]

    summaries: list[dict[str, object]] = []
    for source in sources:
        started_at = utc_now()
        run = CollectorRun(
            source_id=source.id,
            started_at=started_at,
            status="FAILED",
            fetched_count=0,
            new_count=0,
            updated_count=0,
        )
        db.add(run)
        db.flush()

        collector = registry.get(source.code)
        if collector is None:
            run.status = "SKIPPED"
            run.finished_at = utc_now()
            run.error_message = "Bu kaynak için yapılandırılmış toplayıcı bulunamadı."
            source.last_checked_at = run.finished_at
            source.last_status = "SKIPPED"
            source.last_error = run.error_message
            db.commit()
            summaries.append({"source_code": source.code, "status": "SKIPPED", "new_count": 0})
            continue

        try:
            raw_items = collector.collect(source.feed_url)
            fetched_count = len(raw_items)
            new_count = 0
            updated_count = 0
            checked_at = utc_now()

            for dto in raw_items:
                safe_url = validate_official_url(dto.source_url, resolve_dns=False)
                content_hash = dto.compute_content_hash()
                existing = db.scalar(
                    select(Announcement).where(
                        (Announcement.content_hash == content_hash)
                        | (
                            (Announcement.source_id == source.id)
                            & (Announcement.external_id == dto.external_id)
                        )
                    )
                )
                if existing is not None:
                    existing.last_checked_at = checked_at
                    if not existing.is_demo and len(existing.positions) <= 1:
                        extracted = analyze_raw_announcement_positions(
                            dto.title, dto.official_conditions_text
                        )
                        if len(extracted) > 1:
                            if existing.positions:
                                first_parsed = extracted[0]
                                pos0 = existing.positions[0]
                                pos0.position_title = first_parsed.position_title
                                pos0.city = first_parsed.city
                                pos0.quota = first_parsed.quota
                                pos0.education_level = first_parsed.education_level
                                pos0.score_type = first_parsed.score_type
                                pos0.min_kpss_score = (
                                    Decimal(str(first_parsed.min_kpss_score))
                                    if first_parsed.min_kpss_score is not None
                                    else None
                                )
                                pos0.required_departments = first_parsed.required_departments
                                pos0.required_grad_codes = first_parsed.required_grad_codes
                                pos0.required_extra_codes = first_parsed.required_extra_codes
                                pos0.max_age = first_parsed.max_age
                                pos0.required_licenses = first_parsed.required_licenses
                                pos0.required_certificates = first_parsed.required_certificates
                                pos0.min_yds_score = (
                                    Decimal(str(first_parsed.min_yds_score))
                                    if first_parsed.min_yds_score is not None
                                    else None
                                )
                                pos0.special_conditions = first_parsed.special_conditions
                                remaining = extracted[1:]
                            else:
                                remaining = extracted
                            for parsed_pos in remaining:
                                existing.positions.append(_position_from_parsed(parsed_pos))
                    updated_count += 1
                    continue

                extracted_positions = analyze_raw_announcement_positions(
                    dto.title, dto.official_conditions_text
                )
                primary_parsed = (
                    extracted_positions[0]
                    if extracted_positions
                    else analyze_raw_announcement(dto.title, dto.official_conditions_text)
                )
                ann = Announcement(
                    source_id=source.id,
                    external_id=dto.external_id,
                    title=dto.title,
                    institution_name=dto.institution_name,
                    institution_type=dto.institution_type,
                    recruitment_type=dto.recruitment_type,
                    source_url=safe_url,
                    content_hash=content_hash,
                    verification_status="VERIFIED_OFFICIAL",
                    is_demo=False,
                    published_at=dto.published_at,
                    application_start=dto.application_start,
                    application_end=dto.application_end,
                    last_checked_at=checked_at,
                    official_conditions_text=dto.official_conditions_text,
                    ai_summary=primary_parsed.summary,
                )
                for parsed in extracted_positions or [primary_parsed]:
                    ann.positions.append(_position_from_parsed(parsed))
                db.add(ann)
                db.flush()
                notify_matching_users_for_announcement(db, ann)
                new_count += 1

            run.status = "SUCCESS"
            run.fetched_count = fetched_count
            run.new_count = new_count
            run.updated_count = updated_count
            run.finished_at = utc_now()
            source.last_checked_at = run.finished_at
            source.last_status = "SUCCESS"
            source.last_error = None
            db.commit()
            summaries.append(
                {
                    "source_code": source.code,
                    "status": "SUCCESS",
                    "fetched_count": fetched_count,
                    "new_count": new_count,
                    "updated_count": updated_count,
                }
            )
        except (CollectorFetchError, SSRFBlockedError, Exception) as exc:
            run.status = "FAILED"
            run.finished_at = utc_now()
            run.error_message = str(exc)[:500]
            source.last_checked_at = run.finished_at
            source.last_status = "FAILED"
            source.last_error = run.error_message
            db.commit()
            summaries.append(
                {
                    "source_code": source.code,
                    "status": "FAILED",
                    "new_count": 0,
                    "error": run.error_message,
                }
            )

    return summaries
