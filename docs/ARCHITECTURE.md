# Architecture

Phase 1은 Source Profile Adapter → MQTT 수집 경계 → 원본/정규화/품질 분리 → REST Snapshot 및 WebSocket Delta → Next.js 상황판으로 이어지는 가상 데이터 PoC다.

`Repository`는 message ID 중복, sequence 역순, 관측시각 후퇴, 위치 유효성을 판정해 최신 상태를 보호한다. 원본·정규화·품질 이벤트는 보존하지만 INVALID/QUARANTINED는 지도용 `latest_state`에 넣지 않는다. 시나리오는 권역별 1초 주기로 Delta를 발행한다.

재연결은 항상 Snapshot-first다. WebSocket의 `stream.hello` 이후 클라이언트가 Snapshot을 재취득하고, 그 뒤 새 cursor의 Delta만 반영한다. Adapter 콜백은 예외를 격리해 한 source의 malformed payload가 다른 Adapter를 중단시키지 않게 한다.

4D 엔진은 시간·2D·고도·회랑 폭을 사용하는 Prototype이다. 결정에는 revision, rule version, snapshot fingerprint를 남긴다. 이는 비행안전 판단 시스템이 아니다.
