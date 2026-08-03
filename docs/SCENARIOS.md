# Scenarios

## 기본 가상 상황

`ZONE-A`, `ZONE-B`, `ZONE-C`; `OP-A`, `OP-B`, `OP-C`; 15대 이상 fixture aircraft를 사용한다. 정상 시나리오의 publish interval은 1초다.

## A-B-C 재검증 시연

1. Backend와 Frontend를 실행하고 `POST /scenarios/abc-revalidation/start`를 호출한다.
2. `GET /overlap-candidates?zone_id=ZONE-A`에서 초기 A-B 중첩을 확인한다.
3. `POST /flight-intents/OP-B-FLIGHT-B/revalidate` body `{"delay_minutes":2}`를 호출한다. B-C 신규 중첩 때문에 `REJECTED_BY_REVALIDATION`, `visible_to_operator=false`여야 한다.
4. `GET /coordination-requests/CR-A-B-001/revalidation`에서 차단 근거를 확인한다.
5. Mock 응답 `REFLECT_PLANNED`만 제출한다. 상태가 RESOLVED로 바뀌면 안 된다.
6. B의 +4분 revision을 Mock webhook으로 제출한다. revision 수신과 전체 재검증 통과 뒤에만 RESOLVED인지 audit으로 확인한다.

이 시나리오는 권고의 반영 여부를 운영사에 표시하는 구조일 뿐, 운항 지시나 경로 생성을 하지 않는다.
