# Data Model

Canonical Telemetry v1.2는 envelope(message ID, observed/received time, sequence), source/profile, identity(operator/aircraft/operation/mission/zone), position/altitude reference, motion, status, energy, quality를 가진다.

`latest_state`는 aircraft ID별 최신 VALID 상태만 보관한다. duplicate는 message ID로, 역순은 sequence와 observed_at으로 차단한다. freshness는 LIVE, DELAYED(5초), STALE(15초), OFFLINE(connection 상태)다.

FlightIntent는 immutable revision, 시간 구간, 고도/기준, 경로, corridor 및 volume을 가진다. RevalidationSnapshot은 전체 활성·예정 intent, 품질 맵, 규칙 버전과 fingerprint를 고정한다.

상세 JSON Schema는 `schemas/`, 예시는 `fixtures/`, DB 경계는 `backend/app/storage/models.py`와 Alembic migration에 있다.
