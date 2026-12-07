# 요청 54 부록. 발표 사실 자료를 8개사, 2026-12-07 기준으로 다시 생성한 결과 (Antigravity 개발 에이전트용)

**한 줄 요약**: 발표 영상 클립을 다시 만들 수 있게 `presentation_animation/facts.json`을 분석 화면과 같은 8개사, 2026-12-07 07:03 주간 마감 자료 기준으로 다시 생성했습니다. 항목 220개의 이름과 구조는 그대로이고 값만 바뀌었습니다. 영상 코드에서 회사 셋을 가정한 곳은 아래 2절의 목록대로 고쳐야 합니다.

- 요청 54의 본문(발표영상 클립 4개 재구성)은 Claude 채팅 앱에서 만든 지시서라 이 저장소에는 없습니다. 이 문서는 그 지시서의 "최신 주간 마감 자료(분석 화면 8개사 기준)" 요건에 맞춰 Claude가 사실 자료 쪽에서 한 일과, 영상 코드가 알아야 할 변경 사항만 적습니다.
- 덱(`proto_src/deck/`, `site/deck/`)과 작품설명서(`proto_src/form/`)는 다시 만들지 않습니다(사용자 결정 2026-12-07). 두 빌더는 2026-11-26 사실 자료의 고정 사본(`proto_src/facts_frozen_20261126.json`)을 읽습니다. 이 파일과 덱, 작품설명서의 원본은 고치지 않습니다.
- 사실 자료는 손으로 고치지 않습니다. 값이 필요하거나 틀렸다고 보면 PR 글의 "데이터 요청"에 적습니다. 생성 스크립트(`scripts/export_presentation_facts.py`), 설정(`src/postlife/config.py`), 테스트는 Claude가 고칩니다.

## 1. 바뀐 것

| 항목 | 이전(2026-11-26, 3개사) | 지금(2026-12-07, 8개사) |
| --- | --- | --- |
| `snapshot_at` | 2026-11-26T10:04:31+09:00 | 2026-12-07T07:03:44+09:00 |
| `site_orgs`, `site_org_count` | EPOST, HANWHALIFE, SAMSUNGFIRE(3) | EPOST, HANWHALIFE, SAMSUNGFIRE, MERITZ, SAMSUNGLIFE, KBLIFE, KYOBO, HYUNDAI(8) |
| `variant_count_site` | 35 | 95 |
| `rider_count_site` | 2,811 | 5,334 |
| `benefit_count_site` | 6,913 | 12,148 |
| `mapping_status_site` | 자동확정 4,455, 대상외 2,321, 대기 137 | 자동확정 11,903, 대상외 81, 대기 164 |
| `standard_coverage_in_use` | 86 | 415(사전 전체. 화면과 관계 그래프의 표준담보는 86개에서 190개: `graph_nodes_by_kind.표준담보`) |
| `market_news_count` | 27 | 47 |

- 값이 바뀐 항목은 220개 가운데 71개입니다. 전체 비교는 `git diff ad2bd78 -- presentation_animation/facts.json`으로 봅니다.
- 회사별 값(`benefits_by_org`, `mapping_status_by_org`, `org_names`, `peer_held_coverage` 등)은 회사가 8곳이 됐습니다. `mapping_status_by_org`는 건수가 0인 상태의 키가 없습니다(예: 한화생명에는 `대상외` 키가 없음).
- 예시의 회사 순서는 `site_orgs` 순서(우체국이 처음)입니다: `example_cancer_surgery.orgs`, `.pairs`, `example_split_rider.peers`.
- `example_split_rider`: `peers`는 넓은 담보(뇌·심장질환 수술비) 하나로만 가진 타사입니다(지금 한화생명, 삼성화재, 삼성생명). 그 밖의 타사는 새 하위 항목 `peers_excluded`에 기관코드와 이유로 적었습니다(메리츠화재: 넓은 담보 없음. KB라이프생명, 교보생명, 현대해상: 좁은 담보도 따로 보유).
- `example_cancer_surgery.missing_treatment_both_peers`: 이름은 그대로이고 뜻은 "화면에 올린 타사 일곱 곳이 모두 가진 담보"입니다(13개에서 5개).
- `example_pending_case`: 삼성화재의 암 수술비 건 그대로입니다(근거 쪽은 113쪽에서 112쪽).
- `lead_strengths`: 지금 자료에서는 빈 문자열입니다(이전 값은 "뇌혈관질환 입원일당, 심장질환 입원일당").
- `gate_question_diff_peer_count`: 2에서 4입니다(타사 일곱 곳 모두가 아닙니다).
- `gate_question_diff_peers`(2026-12-08 추가, PR 25의 데이터 요청): 고지 질문 범위가 우체국과 다른 타사의 이름 목록입니다(지금 한화생명, 교보생명, 메리츠화재, 삼성화재). 화면이 처음 여는 기준 종형의 값이고, 다른 기준 종형의 값은 전부터 있던 `briefing_by_base_variant.<기준 종형 이름>.gate.question_diff_peers`에 있습니다. 이 항목을 더해 사실 자료의 항목은 221개가 됐습니다.

## 2. 영상 코드에서 고칠 곳 (`presentation_animation/`)

1. `part4_ontology_impact.py` 616~621행: `sector_angles`, `sector_z_bias`가 길이 3인 목록이고 회사 번호로 읽습니다. 회사가 8곳이면 범위를 벗어나 멈춥니다. 회사 수에서 계산하게 합니다.
2. `part4_ontology_impact.py` 943행과 1009~1011행: `site_orgs`의 타사를 모두 이어 "통합특약 보유" 배지에 씁니다. 대상을 `example_split_rider.peers`의 키(지금 세 회사)로 바꿉니다. 이름이 늘어도 배지 폭(`max_w=2.56`)에 들어가는지 봅니다.
3. `part1_service.py` 269행: 타사를 모두 "입원 또는 수술"로 묶어 적습니다. 타사 일곱 곳 모두에 맞는 말이 아니므로(`gate_question_diff_peer_count`는 4) 회사별 사실(`simple_uw_questions_by_org` 등)에 맞게 대상을 좁히거나 문장을 바꿉니다. 근거가 되는 값이 사실 자료에 없으면 "데이터 요청"에 적습니다.
4. `part4_ontology_impact.py` 1495행 부근: `lead_strengths`가 빈 문자열일 때 "대표 담보:" 뒤가 비지 않게 처리합니다.
5. `part4_ontology_impact.py` 57행, 66행: `peer_held_coverage`는 첫 항목(한화생명)만, `mapping_status_by_org`는 한화생명의 `대기`만 읽습니다. 지금 값이 있으므로 그대로 동작하지만, 건수가 0이면 키가 없어지는 구조라는 점을 고려합니다.
6. 회사 수를 글에 쓰는 곳(`site_org_count`, `product_org_count`)은 숫자만 바뀝니다. 회사 이름을 나열하는 글은 8곳이 들어갈 폭인지 확인합니다.

행 번호는 `origin/main`(`ad2bd78`)의 파일 기준이고, Claude가 코드를 읽어 확인한 것입니다(영상 렌더링은 실행하지 않았습니다).
