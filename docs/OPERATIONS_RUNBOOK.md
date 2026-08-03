# Operations Runbook

## Runtime smoke fleet criterion

Run `scripts/runtime-window.ps1 -DurationSeconds 300` after the backend is available. Its `minimum_total_aircraft_count` is the minimum per-sample union of unique `aircraft_id` values from ZONE-A, ZONE-B, and ZONE-C. A result below 15 exits with code 1; `zone_aircraft_observations` is diagnostic only.

시작 전 `py -3.11 --version`, `docker --version`, Node 버전을 확인한다. 환경파일을 생성하고 Compose를 시작한 다음 migration, Backend, Frontend 순서로 실행한다. 상태는 `/health`, `/sources/health`, `/zones/ZONE-A/snapshot`으로 확인한다.

장애 시 source 오류는 quarantine과 quality event를 확인한다. WebSocket 단절은 Snapshot-first 재동기화가 정상 동작하는지 cursor와 `stream.hello`를 확인한다. MQTT/PostGIS는 `scripts/verify-infra.ps1`으로 health와 publish/subscribe를 검사한다.

종료는 Frontend/Backend 프로세스를 중지하고 `docker compose --env-file infra\.env.local -f infra\docker-compose.yml down`을 실행한다. 볼륨 삭제는 본 runbook 범위가 아니다.
