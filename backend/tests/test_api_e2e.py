from __future__ import annotations

from fastapi.testclient import TestClient


def test_full_end_to_end_candidate_journey(client: TestClient) -> None:
    # 1. Anonim simülasyon (Prompt Örnek 2: 70, Ortaöğretim, Bilgisayar)
    sim = client.post(
        "/api/v1/matching/simulate",
        json={
            "profile": {
                "kpss_score": 70.0,
                "kpss_year": 2026,
                "education_level": "ORTAOGRETIM",
                "diploma_type": "Meslek Lisesi Diploması",
                "department_name": "Bilgisayar",
                "score_type": "P94",
                "birth_year": 2002,
            }
        },
    )
    assert sim.status_code == 200
    sim_data = sim.json()
    assert sim_data["summary"]["eligible_count"] >= 3
    assert "2023" in sim_data["candidate"]["qualification_codes"]

    first_ann = sim_data["items"][0]["announcement"]
    for dt_field in ("published_at", "application_start", "application_end", "last_checked_at"):
        val = first_ann[dt_field]
        assert val.endswith("Z") or "+" in val, f"{dt_field} must carry explicit UTC offset: {val}"

    # 2. Kayıt + Profil kaydetme + /matching/me + Bildirimler
    csrf0 = client.get("/api/v1/auth/csrf").json()["csrf_token"]
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "e2e_aday@example.com",
            "full_name": "E2E Aday",
            "password": "E2EGuvenli!2026",
        },
        headers={"X-CSRF-Token": csrf0},
    )
    assert reg.status_code == 201
    csrf = reg.json()["csrf_token"]

    put_prof = client.put(
        "/api/v1/profile",
        json={
            "kpss_score": 65.0,
            "kpss_year": 2026,
            "education_level": "LISANS",
            "diploma_type": "Lisans Diploması",
            "department_name": "Elektrik-Elektronik Mühendisliği",
            "score_type": "P3",
            "birth_year": 1998,
            "driver_licenses": ["B"],
            "certificates": [],
            "preferred_cities": ["Ankara"],
            "notifications_enabled": True,
        },
        headers={"X-CSRF-Token": csrf},
    )
    assert put_prof.status_code == 200
    prof_body = put_prof.json()
    assert "4611" in prof_body["qualification_codes"]
    assert "6551" in prof_body["qualification_codes"]

    feed = client.get("/api/v1/matching/me")
    assert feed.status_code == 200
    feed_json = feed.json()
    assert feed_json["summary"]["eligible_count"] >= 3

    first_card = feed_json["items"][0]
    explain = client.post(
        f"/api/v1/announcements/{first_card['announcement']['id']}/explain",
        json={"position_id": first_card["position"]["id"], "use_ai": True},
        headers={"X-CSRF-Token": csrf},
    )
    assert explain.status_code == 200
    assert "disclaimer" in explain.json()

    notifs = client.get("/api/v1/notifications")
    assert notifs.status_code == 200
    notif_items = notifs.json()
    assert len(notif_items) >= 1

    read_all = client.post("/api/v1/notifications/read-all", headers={"X-CSRF-Token": csrf})
    assert read_all.status_code == 200

    sources = client.get("/api/v1/sources")
    assert sources.status_code == 200
    assert len(sources.json()) == 7

    depts = client.get("/api/v1/catalogs/departments?education_level=LISANS")
    assert depts.status_code == 200
    assert any(d["name"] == "Elektrik-Elektronik Mühendisliği" for d in depts.json()["items"])
