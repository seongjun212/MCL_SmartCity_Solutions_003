# Security Notes

비밀값은 저장소·로그·fixture에 넣지 않는다. 구성에는 vault 등의 `secret_ref`만 허용한다. `.env`, `backend/.env`, `infra/.env.local`, `.env.local`은 Git ignore 대상이다.

Phase 1은 개발자/admin 헤더만 사용하는 개발용 역할 경계다. 실제 OIDC, operator/zone scope, key rotation, secret manager, audit retention은 Phase 2에서 구현·검증한다. Mock payload는 최소 coordination 증거만 포함하며 타 운영사 상세 경로와 제어 명령을 제외한다.
