# Test Plan

## Runtime smoke fleet aggregation

`runtime-window.ps1` samples ZONE-A, ZONE-B, and ZONE-C during each sample window. It deduplicates `aircraft_id` values only within that window, records `minimum_total_aircraft_count`, and exits 1 when that minimum is below 15. Per-zone counts are diagnostic output only; counts from different sample windows are never combined.

정적 계약: `validate-schemas.mjs`와 `validate-profile-fixtures.mjs`로 Canonical, WebSocket, Integration Contract 정상/오류 fixture와 4개 Source Profile Golden fixture를 검사한다.

Backend: pytest는 3권역·3운영사·15대, 중복/역순/INVALID 차단, Snapshot/Delta 재동기화, DELAYED/OFFLINE, Adapter 격리, A-B-C full revalidation과 Mock idempotency를 검사한다.

Frontend: Vitest는 Snapshot, Delta, zone/filter, freshness, 계획 경로/실제 항적 범례 및 rendered_at 표시를 검사한다. 화면은 최근 120건의 observed_at→rendered_at으로 P95와 2초 이내 비율을 측정한다.

런타임 smoke는 `scripts/runtime-window.ps1 -DurationSeconds 300`으로 300초(권장)로 한정한다. 장시간 재현 명령은 `-DurationSeconds 3600` 또는 `28800`이지만 이 단계에서 실행하지 않는다.
