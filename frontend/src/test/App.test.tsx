import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { App } from '../App';

const mockMatchingFeed = {
  candidate: {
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
    qualification_codes: ['4001', '4611'],
    preferred_cities: [],
    notifications_enabled: true,
  },
  summary: {
    eligible_count: 3,
    conditional_count: 1,
    ineligible_count: 2,
    new_last_7_days: 6,
    closing_soon_count: 1,
    active_total: 6,
    demo_count: 6,
    verified_count: 0,
  },
  items: [
    {
      announcement: {
        id: 'ann-1',
        external_id: 'DEMO-ETKB-2026-01',
        title: 'T.C. Enerji Bakanlığı Sözleşmeli Mühendis Alımı',
        institution_name: 'T.C. Enerji ve Tabii Kaynaklar Bakanlığı',
        institution_type: 'BAKANLIK',
        recruitment_type: 'SOZLESMELI_4B',
        source_code: 'kariyer_kapisi',
        source_name: 'Kariyer Kapısı',
        source_url: 'https://isealimkariyerkapisi.cbiko.gov.tr/',
        verification_status: 'DEMO_SAMPLE',
        is_demo: true,
        lifecycle_status: 'ACTIVE',
        published_at: '2026-11-28T09:00:00Z',
        application_start: '2026-11-28T09:00:00Z',
        application_end: '2026-12-20T17:00:00Z',
        last_checked_at: '2026-11-30T10:00:00Z',
        official_conditions_text: 'KPSS P3 en az 60 puan ve 4611 nitelik kodu.',
        positions: [],
      },
      position: {
        id: 'pos-1',
        position_title: 'Elektrik-Elektronik Mühendisi (4/B Sözleşmeli)',
        city: 'Ankara',
        quota: 6,
        education_level: 'LISANS',
        score_type: 'P3',
        min_kpss_score: 60,
        required_departments: ['Elektrik-Elektronik Mühendisliği'],
        required_grad_codes: ['4611'],
        required_extra_codes: [],
        max_age: 35,
        required_licenses: [],
        required_certificates: [],
        min_yds_score: null,
        special_conditions: ['35 yaşını doldurmamış olmak.'],
        historical_cutoff_score: 82.4,
        historical_cutoff_period: 'KPSS 2024/2 Referansı',
      },
      lifecycle_status: 'ACTIVE',
      eligibility_status: 'ELIGIBLE',
      is_eligible: true,
      match_score: 95,
      criteria: [
        {
          key: 'kpss_score',
          label: 'KPSS Puanı',
          status: 'PASS',
          candidate_value: '65.00',
          required_value: 'En az 60.00',
          explanation: 'KPSS puanınız asgari başvuru puanını karşılıyor.',
        },
      ],
      ineligibility_reasons: [],
      warnings: [],
      placement_reference: {
        cutoff_score: 82.4,
        cutoff_period: 'KPSS 2024/2 Referansı',
        score_delta: -17.4,
        outlook: 'Geçmiş referans puanının altında',
        disclaimer: 'Geçmiş taban puanları yalnızca referanstır.',
      },
    },
  ],
};

describe('KPSS Akıllı Atama Asistanı arayüzü', () => {
  let fetchMock: ReturnType<typeof vi.fn>;

  beforeEach(() => {
    fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.includes('/auth/csrf')) {
        return new Response(JSON.stringify({ csrf_token: 'csrf-test' }), { status: 200 });
      }
      if (url.includes('/auth/me')) {
        return new Response(JSON.stringify({ detail: 'Unauthorized' }), { status: 401 });
      }
      if (url.includes('/catalogs/departments')) {
        return new Response(
          JSON.stringify({
            items: [
              {
                education_level: 'LISANS',
                name: 'Elektrik-Elektronik Mühendisliği',
                qualification_codes: ['4001', '4611'],
              },
              {
                education_level: 'ORTAOGRETIM',
                name: 'Bilgisayar',
                qualification_codes: ['2001', '2023'],
              },
            ],
          }),
          { status: 200 },
        );
      }
      if (url.includes('/sources/runs')) {
        return new Response(
          JSON.stringify([
            {
              id: 'run-1',
              source_code: 'osym',
              source_name: 'ÖSYM',
              started_at: '2026-12-01T10:00:00Z',
              finished_at: '2026-12-01T10:00:01Z',
              duration_ms: 850,
              status: 'SUCCESS',
              fetched_count: 5,
              new_count: 1,
              updated_count: 4,
              error_message: null,
            },
          ]),
          { status: 200 },
        );
      }
      if (url.includes('/health/ready')) {
        return new Response(
          JSON.stringify({
            status: 'ready',
            db_ok: true,
            schema_ready: true,
            redis_configured: false,
            smtp_configured: false,
            telegram_configured: false,
            gemini_configured: false,
            scheduler_enabled: true,
            timestamp: '2026-12-01T10:00:00Z',
          }),
          { status: 200 },
        );
      }
      if (url.includes('/health/metrics')) {
        return new Response(
          JSON.stringify({
            verified_announcements: 29,
            demo_announcements: 6,
            total_positions: 35,
            tracked_applications: 2,
            collector_runs_success: 10,
            collector_runs_failed: 0,
            timestamp: '2026-12-01T10:00:00Z',
          }),
          { status: 200 },
        );
      }
      if (url.includes('/sources')) {
        return new Response(
          JSON.stringify([
            {
              code: 'osym',
              name: 'ÖSYM',
              category: 'MERKEZI_SINAV',
              base_url: 'https://www.osym.gov.tr',
              feed_url: 'https://www.osym.gov.tr/TR,8797/duyurular.html',
              is_enabled: true,
              last_checked_at: null,
              last_status: 'READY',
              last_error: null,
            },
          ]),
          { status: 200 },
        );
      }
      if (url.includes('/matching/insights')) {
        return new Response(
          JSON.stringify({
            baseline: {
              eligible_count: 3,
              conditional_count: 1,
              ineligible_count: 2,
              total_positions: 6,
              avg_match_score: 78.5,
            },
            score_curve: [
              {
                score: 50,
                eligible_count: 1,
                conditional_count: 0,
                accessible_count: 1,
                delta_from_current: -3,
                is_current: false,
              },
              {
                score: 65,
                eligible_count: 3,
                conditional_count: 1,
                accessible_count: 4,
                delta_from_current: 0,
                is_current: true,
              },
              {
                score: 80,
                eligible_count: 5,
                conditional_count: 1,
                accessible_count: 6,
                delta_from_current: 2,
                is_current: false,
              },
            ],
            unlock_opportunities: [
              {
                key: 'cert_6225',
                label: 'MEB Bilgisayar İşletmenliği (6225)',
                description: '6225 kodu ile yeni büro/teknik kadrolar açılır.',
                action_type: 'CERTIFICATE',
                unlocked_count: 2,
                sample_positions: ['Örnek Kurum — Bilgisayar İşletmeni'],
              },
            ],
            by_institution_type: [
              {
                key: 'BAKANLIK',
                label: 'Bakanlıklar',
                total: 4,
                eligible: 3,
                conditional: 0,
                ineligible: 1,
              },
            ],
            by_city: [{ city: 'Ankara', total: 4, eligible: 3, quota_sum: 12 }],
            deadline_buckets: {
              '0_3_days': 1,
              '4_7_days': 2,
              '8_14_days': 1,
              '15_plus_days': 2,
              upcoming: 0,
            },
            cutoff_comparison: {
              competitive: 1,
              borderline: 2,
              low_chance: 1,
              no_reference: 2,
            },
          }),
          { status: 200 },
        );
      }
      if (url.includes('/analyzer/inspect-osym-table')) {
        return new Response(
          JSON.stringify({
            source_notice:
              'KULLANICI YÜKLEMESİ — Bu ÖSYM kılavuz tablosu yalnızca anlık bellek-içi toplu ön inceleme içindir.',
            guide_period: 'KPSS 2026 Merkezi Yerleştirme',
            total_rows: 1,
            eligible_count: 1,
            conditional_count: 0,
            ineligible_count: 0,
            parse_warnings: [],
            rows: [
              {
                kadro_kodu: '3010101',
                institution_name: 'TEİAŞ Genel Müdürlüğü',
                position_title: 'Mühendis (Elektrik-Elektronik)',
                city: 'Ankara',
                quota: 6,
                education_level: 'LISANS',
                score_type: 'P3',
                required_grad_codes: ['4611'],
                required_extra_codes: [],
                historical_cutoff_score: 81.4,
                historical_cutoff_period: 'KPSS 2026 Merkezi Yerleştirme',
                score_delta: -16.4,
                outlook: 'Geçmiş referans puanının altında',
                eligibility_status: 'ELIGIBLE',
                is_eligible: true,
                match_score: 92,
                criteria: [],
                ineligibility_reasons: [],
                warnings: [],
              },
            ],
          }),
          { status: 200 },
        );
      }
      if (url.includes('/analyzer/inspect-custom')) {
        return new Response(
          JSON.stringify({
            title: 'Özel İlan Ön İncelemesi',
            institution_name: 'Örnek Kurum',
            source_notice:
              'KULLANICI YÜKLEMESİ — Bu analiz yalnızca anlık bellek-içi ön inceleme içindir; genel ilan veritabanına kaydedilmez.',
            detected_dates_label: '01.12.2026 – 22.12.2026',
            date_inferred: false,
            extracted_char_count: 120,
            extracted_text_preview: 'Örnek ön izleme metni',
            position_count: 1,
            positions: [
              {
                parsed: {
                  position_title: 'Elektrik-Elektronik Mühendisi',
                  city: 'Ankara',
                  quota: 2,
                  education_level: 'LISANS',
                  score_type: 'P3',
                  min_kpss_score: 65,
                  required_departments: ['Elektrik-Elektronik Mühendisliği'],
                  required_grad_codes: ['4611'],
                  required_extra_codes: [],
                  max_age: 35,
                  required_licenses: [],
                  required_certificates: [],
                  min_yds_score: null,
                  special_conditions: [],
                  summary: 'Özet',
                  parser_confidence: 95,
                  extraction_notes: ['KPSS P3 puan türü metinden doğrulandı.'],
                },
                eligibility_status: 'ELIGIBLE',
                is_eligible: true,
                match_score: 96,
                criteria: [
                  {
                    key: 'kpss_score',
                    label: 'KPSS Puanı',
                    status: 'PASS',
                    candidate_value: '65.00',
                    required_value: 'En az 65.00',
                    explanation: 'Karşılıyor',
                  },
                ],
                ineligibility_reasons: [],
                warnings: [],
              },
            ],
            ai_explanation: null,
          }),
          { status: 200 },
        );
      }
      if (url.includes('/catalogs/qualification-codes')) {
        return new Response(
          JSON.stringify({
            items: [
              {
                code: '4611',
                education_level: 'LISANS',
                category: 'MEZUNIYET',
                title: 'Elektrik-Elektronik Mühendisliği',
                description: 'Elektrik-Elektronik Mühendisliği lisans programından mezun olmak.',
                matched_departments: ['Elektrik-Elektronik Mühendisliği'],
                active_position_count: 3,
              },
            ],
          }),
          { status: 200 },
        );
      }
      if (url.includes('/matching/simulate')) {
        return new Response(JSON.stringify(mockMatchingFeed), { status: 200 });
      }
      if (url.includes('/explain')) {
        return new Response(
          JSON.stringify({
            summary_tr: 'Sadeleştirilmiş özet.',
            eligibility_summary_tr: 'Başvuru şartları uyumlu.',
            checklist_highlights: ['Diploma ve KPSS P3 çıktısını kontrol edin'],
            warning_notes: [],
            provider: 'deterministic_fallback',
            disclaimer: 'Bilgilendirme amaçlıdır.',
          }),
          { status: 200 },
        );
      }
      return new Response(JSON.stringify({}), { status: 404 });
    });
    vi.stubGlobal('fetch', fetchMock);
  });

  afterEach(() => {
    window.localStorage?.clear();
    vi.unstubAllGlobals();
  });

  it('aday özetini, demo uyarısını ve ilan kartını güvenle render eder', async () => {
    render(<App />);

    await waitFor(() => {
      expect(screen.getByText('Elektrik-Elektronik Mühendisi (4/B Sözleşmeli)')).toBeInTheDocument();
    });

    expect(screen.getByText('KPSS Akıllı Atama Asistanı')).toBeInTheDocument();
    expect(screen.getAllByText(/DEMO ÖRNEK İLAN/i).length).toBeGreaterThan(0);
    expect(screen.getByText('Başvuruya Uygun')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /3 Ana Merkezi Canlı Tara/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Sadece Canlı Resmî/i })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /Resmî İlan Kaynağı/i })).toHaveAttribute(
      'href',
      'https://isealimkariyerkapisi.cbiko.gov.tr/',
    );
  });

  it('hızlı senaryo örneği 2 seçildiğinde ortaöğretim bilgisayar simülasyonunu tetikler', async () => {
    render(<App />);
    await waitFor(() => {
      expect(screen.getByText('Elektrik-Elektronik Mühendisi (4/B Sözleşmeli)')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /Örnek 2: 70 Puan/i }));

    await waitFor(() => {
      expect(screen.getByText(/Örnek 2.*simüle edildi/i)).toBeInTheDocument();
    });

    const simCalls = fetchMock.mock.calls.filter(([u]) => String(u).includes('/matching/simulate'));
    expect(simCalls.length).toBeGreaterThanOrEqual(2);
    const lastPayload = JSON.parse(String(simCalls[simCalls.length - 1]?.[1]?.body));
    expect(lastPayload.profile.kpss_score).toBe(70);
    expect(lastPayload.profile.education_level).toBe('ORTAOGRETIM');
    expect(lastPayload.profile.department_name).toBe('Bilgisayar');
  });

  it('detay diyaloğunu açıp açıklama isteyebilir ve giriş modalında parola görünürlüğünü değiştirir', async () => {
    render(<App />);
    await waitFor(() => {
      expect(screen.getByText('Elektrik-Elektronik Mühendisi (4/B Sözleşmeli)')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /Şartları Karşılaştır/i }));
    await waitFor(() => {
      expect(screen.getByText('8 Kriterli Başvuru Şartı Karşılaştırması')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /Şartları Sadeleştir/i }));
    await waitFor(() => {
      expect(screen.getByText('Sadeleştirilmiş özet.')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /Detay penceresini kapat/i }));
    fireEvent.click(screen.getByRole('button', { name: /Giriş Yap \/ Kayıt Ol/i }));

    const toggleBtn = screen.getByRole('button', { name: /Parolayı göster/i });
    expect(toggleBtn).toHaveAttribute('aria-pressed', 'false');
    fireEvent.click(toggleBtn);
    expect(screen.getByRole('button', { name: /Parolayı gizle/i })).toHaveAttribute('aria-pressed', 'true');
  });

  it('tercih panosuna kadro ekler, analitik simülatörünü ve özel ilan analizörünü çalıştırır', async () => {
    render(<App />);
    await waitFor(() => {
      expect(screen.getByText('Elektrik-Elektronik Mühendisi (4/B Sözleşmeli)')).toBeInTheDocument();
    });

    // 1. Tercih listesine ekle & Tercih Panosu sekmesine geç
    fireEvent.click(screen.getByRole('button', { name: /Tercih Listem/i }));
    expect(screen.getByRole('button', { name: /Listemde/i })).toHaveAttribute('aria-pressed', 'true');

    fireEvent.click(screen.getByRole('tab', { name: /Tercih & Takip Panosu/i }));
    await waitFor(() => {
      expect(screen.getByText('Evrak & Başvuru Kontrol Listesi')).toBeInTheDocument();
    });
    const checkBox = screen.getByLabelText('KPSS Puan Belgesi Hazır');
    fireEvent.click(checkBox);
    expect(checkBox).toBeChecked();

    // 2. Analitik & Senaryo sekmesine geç
    fireEvent.click(screen.getByRole('tab', { name: /Analitik & Senaryo/i }));
    await waitFor(() => {
      expect(screen.getByLabelText(/Hedef KPSS Puanı Simülatörü/i)).toBeInTheDocument();
    });
    expect(screen.getByText(/\+2 Yeni Kadro/i)).toBeInTheDocument();

    // 3. İlan / PDF Analizörü sekmesine geç ve anlık analiz çalıştır
    fireEvent.click(screen.getByRole('tab', { name: /İlan \/ PDF Analizörü/i }));
    fireEvent.click(screen.getByRole('button', { name: /Örnek Çoklu-Kadro İlanı Yükle/i }));
    fireEvent.click(screen.getByRole('button', { name: /Aday Profilimle Anlık Analiz Et/i }));

    await waitFor(() => {
      expect(screen.getByText(/KULLANICI YÜKLEMESİ/i)).toBeInTheDocument();
    });
    expect(screen.getByText(/Ayrıştırma Güveni: 95%/i)).toBeInTheDocument();
  });

  it('ÖSYM kılavuz tablosu (CSV/TSV) modunda toplu eşleştirme tablosunu çalıştırır', async () => {
    render(<App />);
    await waitFor(() => {
      expect(screen.getByText('Elektrik-Elektronik Mühendisi (4/B Sözleşmeli)')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('tab', { name: /İlan \/ PDF Analizörü/i }));
    fireEvent.click(screen.getByRole('button', { name: /ÖSYM Kılavuz Tablosu \(CSV \/ TSV\)/i }));
    fireEvent.click(screen.getByRole('button', { name: /Örnek ÖSYM Kılavuz Tablosu Yükle/i }));
    fireEvent.click(screen.getByRole('button', { name: /Tabloyu Profilimle Toplu Eşleştir/i }));

    await waitFor(() => {
      expect(screen.getByText('TEİAŞ Genel Müdürlüğü')).toBeInTheDocument();
    });
    expect(screen.getByText(/KULLANICI YÜKLEMESİ/i)).toBeInTheDocument();
  });

  it('tarama telemetrisi ve sistem hazırlık durumunu açıp gösterir', async () => {
    render(<App />);
    await waitFor(() => {
      expect(screen.getByText('Elektrik-Elektronik Mühendisi (4/B Sözleşmeli)')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /Tarama Telemetrisi/i }));
    await waitFor(() => {
      expect(screen.getByText('DB: Hazır')).toBeInTheDocument();
    });
    expect(screen.getByText('850 ms')).toBeInTheDocument();
  });
});
