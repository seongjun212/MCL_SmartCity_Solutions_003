param([ValidateSet('local','validation')][string]$EnvironmentName = 'local')
$ErrorActionPreference = 'Stop'
$envFile = if ($EnvironmentName -eq 'validation') { 'infra/.env.validation' } else { 'infra/.env.local' }
if (-not (Test-Path $envFile)) { throw "Create $envFile from its .example file; never commit it." }
docker compose --env-file $envFile -f infra/docker-compose.yml config --quiet
docker compose --env-file $envFile -f infra/docker-compose.yml up -d
docker compose --env-file $envFile -f infra/docker-compose.yml ps
docker compose --env-file $envFile -f infra/docker-compose.yml exec -T postgres psql -U $env:POSTGRES_USER -d $env:POSTGRES_DB -c "SELECT PostGIS_Version();"
Push-Location backend
try { alembic upgrade head; alembic downgrade -1; alembic upgrade head; alembic current } finally { Pop-Location }
docker compose --env-file $envFile -f infra/docker-compose.yml exec -T postgres psql -U $env:POSTGRES_USER -d $env:POSTGRES_DB -c "SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename;"
docker compose --env-file $envFile -f infra/docker-compose.yml exec -T mosquitto sh -c "mosquitto_sub -h localhost -t mcl/smoke -C 1 -W 5 >/tmp/mcl-smoke & sleep 1; mosquitto_pub -h localhost -t mcl/smoke -m ok; wait"
