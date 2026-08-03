# API and Events

주요 REST는 `GET /health`, `/zones`, `/zones/{zone_id}/snapshot`, `/aircraft/{aircraft_id}/track`, `/sources/health`, `/events`, `/overlap-candidates`다. 수집은 `POST /ingest/{source}`, 시나리오는 `/scenarios/{scenario_id}/{start|stop|reset}`을 사용한다.

브라우저 스트림은 `WS /zones/{zone_id}/stream`이다. hello는 Snapshot 재동기화를 요구하고 Delta에는 observed_at, received_at, processed_at, published_at, cursor가 있다. rendered_at은 브라우저가 기록해 observed_at→rendered_at P95를 계산한다.

Mock 전용 coordination API는 `/mock/operator/webhook`, `/mock/mqtt/{operator_id}/coordination`, `/mock/operators/{operator_id}/flight-intents`다. control endpoint나 route-generation endpoint는 없다. 규격은 `schemas/openapi.yaml`, `schemas/asyncapi.yaml`, `docs/INTEGRATION_CONTRACT.md`에 정의한다.
