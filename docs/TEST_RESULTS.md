# Test Results

검증일: 2026-07-31

| 검증 | 결과 | 근거 |
| --- | --- | --- |
| Schema fixture | PASS | `node scripts/validate-schemas.mjs` (20/20) |
| Source Profile Golden fixture | PASS | `node scripts/validate-profile-fixtures.mjs` (5/5) |
| Frontend unit test | PASS | `npm.cmd run test`: 8/8 |
| Frontend production build | PASS | `npm.cmd run build`: 성공 |
| Backend pytest | BLOCKED | 현재 PowerShell에서 Python/py를 찾지 못함 |
| Docker/PostGIS/MQTT smoke | BLOCKED | Python runtime 복구 후 실행 필요 |
| 300초 runtime smoke | BLOCKED | 위 Backend 실행 조건 필요 |

미실행 또는 blocked 항목은 합격으로 간주하지 않는다. Runtime 통합 합격(99%/2초, P95 2초, MQTT 재연결)은 `scripts/integration-smoke.ps1`을 실행한 결과로 갱신해야 한다.
