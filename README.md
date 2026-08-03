# MCL 기반 스마트도시 솔루션 PoC

MCL 기반 스마트도시 솔루션은 다사업자 드론 운항협업 상황공유를 검증하기 위한 Phase 1 가상데이터 PoC입니다. 3개 권역, 3개 운영자, 15대 이상 기체의 상태를 표준 텔레메트리로 수집하고, REST Snapshot 및 WebSocket Delta 방식으로 브라우저 상황판에 표시합니다.

이 저장소는 실제 드론 제어, 실운항 승인, 법적 분리 기준, 자동 충돌 회피, 실사업자 계정 연동을 제공하지 않습니다. 모든 좌표, 기체, 운항계획, 권고값은 PoC 검증용 가상 데이터입니다.

## 주요 기능

- Next.js 기반 브라우저 상황판
- FastAPI 기반 Snapshot, Delta Stream, 이벤트, 시나리오 API
- Canonical Telemetry v1.2 및 Source Profile 변환 계약
- PostgreSQL/PostGIS 저장소 마이그레이션 정의
- Mosquitto MQTT 수집 인프라 정의
- 4D 운항공간 중첩 후보 및 재검증 프로토타입
- A-B-C 운항협업 시나리오
- 사업자 연계 Outbound Mock, ACK, 재시도, 감사 로그
- 계약 스키마, 테스트 픽스처, 운영 문서

## 기술 스택

- Frontend: Next.js 15, React 19, TypeScript, Tailwind CSS
- Backend: FastAPI, Pydantic, SQLAlchemy, Alembic
- Runtime/Infra: PostgreSQL 16 + PostGIS, Mosquitto MQTT, Docker Compose
- Test/Validation: Vitest, Pytest, JSON/YAML 계약 검증 스크립트

## 디렉터리 구조

```text
app/                         Next.js App Router 진입점
src/components/              상황판 및 지도 UI 컴포넌트
src/lib/                     API, WebSocket, Kakao Maps, 설정 유틸
backend/app/                 FastAPI 앱, 저장소, 어댑터, 이벤트 버스, 4D 엔진
backend/tests/               Backend Pytest 테스트
schemas/                     OpenAPI, AsyncAPI, JSON Schema
fixtures/                    계약 및 Source Profile 테스트 데이터
config/                      품질, 실시간, 권고, Source Profile 정책
infra/                       Docker Compose, Mosquitto 설정
scripts/                     검증 및 런타임 확인 스크립트
docs/                        아키텍처, API, 데이터 모델, 운영, 테스트 문서
```

## 사전 요구사항

- Node.js 20 이상
- npm
- Python 3.11 이상
- Docker Desktop 또는 Docker Engine
- PowerShell
- 선택: Kakao Maps JavaScript Key

버전 확인:

```powershell
node --version
npm --version
py -3.11 --version
docker --version
docker compose version
```

## 환경 설정

Frontend 환경 파일:

```powershell
Copy-Item .env.example .env.local
```

`.env.local`에는 다음 값을 설정합니다.

```env
NEXT_PUBLIC_KAKAO_MAP_JS_KEY=
NEXT_PUBLIC_BACKEND_HTTP_BASE=http://localhost:8000
NEXT_PUBLIC_BACKEND_WS_BASE=ws://localhost:8000
```

Kakao Maps 키가 없으면 지도 영역은 설정 안내 상태로 표시되며, 나머지 목록/상태/시나리오 UI는 사용할 수 있습니다. 키를 사용할 경우 Kakao Developers에 `http://localhost:3000` 또는 `http://127.0.0.1:3000` 도메인을 등록해야 합니다.

Infra 및 Backend 환경 파일:

```powershell
Copy-Item infra\.env.local.example infra\.env.local
Copy-Item backend\.env.example backend\.env
```

`infra\.env.local`의 `POSTGRES_PASSWORD`와 `backend\.env`의 `DATABASE_URL` 비밀번호가 서로 맞아야 합니다. 실제 비밀값은 Git에 커밋하지 않습니다.

## 설치

Frontend 의존성:

```powershell
npm.cmd ci
```

Backend 가상환경:

```powershell
Push-Location backend
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Pop-Location
```

## 로컬 실행

1. PostgreSQL/PostGIS 및 Mosquitto 실행

```powershell
docker compose --env-file infra\.env.local -f infra\docker-compose.yml up -d
docker compose --env-file infra\.env.local -f infra\docker-compose.yml ps
```

2. DB 마이그레이션

```powershell
Push-Location backend
.\.venv\Scripts\Activate.ps1
alembic upgrade head
Pop-Location
```

3. Backend 실행

```powershell
Push-Location backend
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

4. Frontend 실행

별도 PowerShell에서 실행합니다.

```powershell
npm.cmd run dev
```

브라우저에서 `http://127.0.0.1:3000` 또는 `http://localhost:3000`을 엽니다.

## 시나리오 실행

Backend가 실행 중일 때 A-B-C 재검증 시나리오를 시작합니다.

```powershell
Invoke-RestMethod -Method Post -Headers @{ 'x-mcl-role' = 'developer' } http://127.0.0.1:8000/scenarios/abc-revalidation/start
```

시나리오 제어 API:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/scenarios
Invoke-RestMethod -Method Post -Headers @{ 'x-mcl-role' = 'developer' } http://127.0.0.1:8000/scenarios/abc-revalidation/stop
Invoke-RestMethod -Method Post -Headers @{ 'x-mcl-role' = 'developer' } http://127.0.0.1:8000/scenarios/abc-revalidation/reset
```

대표 확인 API:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
Invoke-RestMethod http://127.0.0.1:8000/zones
Invoke-RestMethod http://127.0.0.1:8000/zones/ZONE-A/snapshot
Invoke-RestMethod "http://127.0.0.1:8000/overlap-candidates?zone_id=ZONE-A"
Invoke-RestMethod http://127.0.0.1:8000/coordination-requests
```

## 검증

계약 및 픽스처 검증:

```powershell
node scripts\validate-schemas.mjs
node scripts\validate-profile-fixtures.mjs
```

Frontend 테스트 및 빌드:

```powershell
npm.cmd run test
npm.cmd run build
```

Backend 테스트:

```powershell
Push-Location backend
.\.venv\Scripts\python.exe -m pytest tests -q
Pop-Location
```

Infra 검증:

```powershell
.\scripts\verify-infra.ps1 -EnvironmentName local
```

런타임 스모크:

```powershell
.\scripts\integration-smoke.ps1 -DurationSeconds 300
.\scripts\runtime-window.ps1 -DurationSeconds 300
```

## 문서

- `docs/ARCHITECTURE.md`: 시스템 구성
- `docs/API_AND_EVENTS.md`: API 및 이벤트 흐름
- `docs/DATA_MODEL.md`: 데이터 모델
- `docs/SCENARIOS.md`: A-B-C 시나리오
- `docs/INTEGRATION_CONTRACT.md`: 사업자 Mock 연계 계약
- `docs/OPERATIONS_RUNBOOK.md`: 운영 절차
- `docs/TEST_PLAN.md`: 테스트 계획
- `docs/TEST_RESULTS.md`: 테스트 결과
- `docs/LIMITATIONS.md`: PoC 제한사항
- `docs/PHASE2_TRANSITION.md`: Phase 2 전환 항목

## 종료

```powershell
docker compose --env-file infra\.env.local -f infra\docker-compose.yml down
```

데이터 볼륨까지 삭제해야 할 때만 다음 명령을 사용합니다.

```powershell
docker compose --env-file infra\.env.local -f infra\docker-compose.yml down -v
```
