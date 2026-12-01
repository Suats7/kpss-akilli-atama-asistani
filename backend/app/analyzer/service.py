from __future__ import annotations

from app.analyzer.gemini_analyzer import generate_gemini_explanation
from app.analyzer.rule_parser import (
    extract_positions_from_announcement,
    parse_announcement_rules,
)
from app.analyzer.schemas import (
    AnnouncementExplanationResponse,
    ParsedAnnouncementRequirements,
)
from app.db.models import Announcement, AnnouncementPosition
from app.matching.engine import PositionMatchResult

_COMMON_DISCLAIMER = (
    "Bu analiz bilgilendirme amaçlıdır. Başvuru öncesi tüm şartları resmî kaynak bağlantısındaki "
    "orijinal ilan metninden doğrulayınız; puanınızın yeterli olması atanma garantisi vermez."
)


def analyze_raw_announcement(title: str, body_text: str) -> ParsedAnnouncementRequirements:
    return parse_announcement_rules(title=title, body_text=body_text)


def analyze_raw_announcement_positions(
    title: str, body_text: str
) -> list[ParsedAnnouncementRequirements]:
    return extract_positions_from_announcement(title=title, body_text=body_text)


def explain_match_for_candidate(
    *,
    announcement: Announcement,
    position: AnnouncementPosition,
    match_result: PositionMatchResult,
    use_ai: bool = True,
) -> AnnouncementExplanationResponse:
    """Deterministik eşleştirme bulgularını sade Türkçe ile açıklar; Gemini yoksa yedeklenir."""
    if use_ai:
        ai_out, provider = generate_gemini_explanation(
            announcement_title=announcement.title,
            institution_name=announcement.institution_name,
            official_conditions_text=announcement.official_conditions_text,
            position_title=position.position_title,
            eligibility_status=match_result.eligibility_status,
            reasons=match_result.ineligibility_reasons,
            warnings=match_result.warnings,
        )
        if ai_out is not None:
            return AnnouncementExplanationResponse(
                summary_tr=ai_out.summary_tr,
                eligibility_summary_tr=ai_out.eligibility_summary_tr,
                checklist_highlights=ai_out.checklist_highlights,
                warning_notes=ai_out.warning_notes,
                provider=provider,
                disclaimer=_COMMON_DISCLAIMER,
            )

    min_score_text = (
        f"en az {float(position.min_kpss_score):.2f} {position.score_type} puanı"
        if position.min_kpss_score is not None
        else f"{position.score_type} puan türü (asgari taban puan sınırı yok)"
    )
    summary_tr = (
        f"{announcement.institution_name} tarafından açılan {position.position_title} ({position.city}, "
        f"{position.quota} kontenjan) kadrosu için {min_score_text} ve "
        f"{', '.join(position.required_grad_codes or ['ilgili mezuniyet'])} nitelik kodları aranmaktadır."
    )

    if match_result.eligibility_status == "ELIGIBLE":
        eligibility_summary_tr = (
            "Profilinizdeki KPSS puanı, öğrenim düzeyi, puan türü, bölüm ve nitelik kodları bu "
            "kadronun temel başvuru şartlarıyla uyumludur."
        )
    elif match_result.eligibility_status == "CONDITIONAL_CHECK":
        eligibility_summary_tr = (
            "Temel puan ve mezuniyet şartlarınız uyumlu görünüyor; ancak yaş sınırı veya başvuru "
            "başlangıç tarihi gibi teyit edilmesi gereken noktalar bulunmaktadır: "
            + " ".join(match_result.warnings)
        )
    else:
        eligibility_summary_tr = (
            "Bu kadroya şu aşamada başvuru yapamıyorsunuz. Karşılanmayan şartlar: "
            + " | ".join(match_result.ineligibility_reasons)
        )

    checklist: list[str] = [
        f"Başvuru tarih aralığını ({announcement.application_start.strftime('%d.%m.%Y')} – {announcement.application_end.strftime('%d.%m.%Y')}) kaçırmayın.",
        f"Aranan ÖSYM nitelik kodlarını ({', '.join(position.required_grad_codes + position.required_extra_codes) or 'Genel'}) diplomanızla karşılaştırın.",
        "Resmî kaynak bağlantısından tam kılavuz/ilan metnini inceleyin.",
    ]
    if position.special_conditions:
        checklist.extend(position.special_conditions[:2])

    warnings = list(match_result.warnings)
    if match_result.placement_reference is not None:
        warnings.append(
            f"Geçmiş dönem referans taban puanı ({match_result.placement_reference.cutoff_period}): "
            f"{match_result.placement_reference.cutoff_score:.2f}. Bu değer yalnızca fikir vermesi içindir."
        )
    if announcement.is_demo:
        warnings.append(
            "DİKKAT: Bu kayıt sistem tanıtımı için hazırlanmış DEMO ÖRNEK İLAN statüsündedir."
        )

    return AnnouncementExplanationResponse(
        summary_tr=summary_tr,
        eligibility_summary_tr=eligibility_summary_tr,
        checklist_highlights=checklist,
        warning_notes=warnings,
        provider="deterministic_fallback",
        disclaimer=_COMMON_DISCLAIMER,
    )
