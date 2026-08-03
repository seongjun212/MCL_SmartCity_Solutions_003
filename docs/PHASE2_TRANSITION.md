# Phase 2 Transition

전환 전 각 운영사별 시험 데이터, Source Profile 매핑, 인증 방식과 secret manager reference, MQTT/HTTPS endpoint, rate limit, 재연결·backfill·ACK 규칙을 Integration Contract로 합의해야 한다.

또한 실제 운영사 sandbox의 정상/오류 fixture, latency/SLO 기준, 개인정보·보존 정책, 권한 모델, 현장 통신 시험 계획, 안전·법무·관제 책임 분리, 장애/rollback 절차가 필요하다. 실제 항공기 제어와 자동 회피는 별도 위험 분석·승인 없이는 범위에 넣지 않는다.
