"""Phase 1 PostGIS storage baseline.

Revision ID: 20260731_01
Revises:
"""
from alembic import op

revision = "20260731_01"
down_revision = None
branch_labels = None
depends_on = None

CORE_TABLES = {
    "zones": "id bigserial primary key, zone_id varchar(80) not null unique, name varchar(200) not null, boundary geometry(Polygon,4326)",
    "operators": "id bigserial primary key, operator_id varchar(80) not null unique, name varchar(200) not null, secret_ref varchar(500)",
    "aircraft": "id bigserial primary key, aircraft_id varchar(120) not null unique, operator_id varchar(80) not null",
    "missions": "id bigserial primary key, mission_id varchar(120) not null unique, operator_id varchar(80) not null, payload jsonb not null default '{}'::jsonb",
    "operations": "id bigserial primary key, operation_id varchar(120) not null unique, operator_id varchar(80) not null, aircraft_id varchar(120) not null, mission_id varchar(120)",
    "identity_registry": "id bigserial primary key, source_id varchar(120) not null, raw_identity varchar(255) not null, entity_type varchar(40) not null, canonical_id varchar(120) not null, unique(source_id,raw_identity,entity_type)",
    "raw_events": "id bigserial primary key, message_id varchar(120), operation_id varchar(120), observed_at_utc timestamptz, received_at_utc timestamptz not null default now(), payload jsonb not null",
    "canonical_events": "id bigserial primary key, message_id varchar(120), operation_id varchar(120), observed_at_utc timestamptz, received_at_utc timestamptz not null default now(), payload jsonb not null",
    "quality_events": "id bigserial primary key, message_id varchar(120), operation_id varchar(120), observed_at_utc timestamptz, received_at_utc timestamptz not null default now(), payload jsonb not null",
    "quarantine_events": "id bigserial primary key, message_id varchar(120), operation_id varchar(120), observed_at_utc timestamptz, received_at_utc timestamptz not null default now(), reason_code varchar(80) not null, payload jsonb not null",
    "latest_state": "aircraft_id varchar(120) primary key, operation_id varchar(120), zone_id varchar(80), position geometry(Point,4326), altitude_value_m double precision, altitude_reference varchar(20), observed_at_utc timestamptz, payload jsonb not null",
    "flight_intents": "id bigserial primary key, operation_id varchar(120) not null, plan_id varchar(120) not null, revision_id varchar(120) not null unique, previous_revision_id varchar(120), status varchar(30) not null, valid_from_utc timestamptz not null, valid_to_utc timestamptz not null, unique(operation_id,revision_id)",
    "flight_intent_segments": "id bigserial primary key, flight_intent_id bigint not null references flight_intents(id), sequence integer not null, geometry geometry(LineString,4326) not null, corridor_width_m double precision not null, min_altitude_m double precision not null, max_altitude_m double precision not null, altitude_reference varchar(20) not null, entry_time_utc timestamptz not null, exit_time_utc timestamptz not null, unique(flight_intent_id,sequence)",
    "operation_volumes": "id bigserial primary key, flight_intent_segment_id bigint not null references flight_intent_segments(id), geometry geometry(Geometry,4326) not null, volume_type varchar(20) not null, buffer_m double precision not null, min_altitude_m double precision not null, max_altitude_m double precision not null, altitude_reference varchar(20) not null, start_time_utc timestamptz not null, end_time_utc timestamptz not null",
    "dynamic_constraints": "id bigserial primary key, record_id varchar(120) not null unique, geometry geometry(Geometry,4326), min_altitude_m double precision, max_altitude_m double precision, altitude_reference varchar(20), valid_from_utc timestamptz, valid_to_utc timestamptz, payload jsonb not null, created_at timestamptz not null default now()",
    "conformance_snapshots": "id bigserial primary key, record_id varchar(120) not null unique, operation_id varchar(120), payload jsonb not null, created_at timestamptz not null default now()",
    "overlap_candidates": "id bigserial primary key, record_id varchar(120) not null unique, payload jsonb not null, created_at timestamptz not null default now()",
    "recommendation_candidates": "id bigserial primary key, record_id varchar(120) not null unique, payload jsonb not null, created_at timestamptz not null default now()",
    "revalidation_snapshots": "id bigserial primary key, record_id varchar(120) not null unique, payload jsonb not null, created_at timestamptz not null default now()",
    "revalidation_results": "id bigserial primary key, record_id varchar(120) not null unique, payload jsonb not null, created_at timestamptz not null default now()",
    "coordination_requests": "id bigserial primary key, record_id varchar(120) not null unique, payload jsonb not null, created_at timestamptz not null default now()",
    "coordination_responses": "id bigserial primary key, record_id varchar(120) not null unique, payload jsonb not null, created_at timestamptz not null default now()",
    "outbound_outbox": "id bigserial primary key, record_id varchar(120) not null unique, delivery_status varchar(30) not null default 'PENDING', delivery_attempts integer not null default 0, next_attempt_at timestamptz, acknowledged_at timestamptz, last_error varchar(80), secret_ref varchar(500), payload jsonb not null, created_at timestamptz not null default now()",
}

def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS postgis")
    for name, columns in CORE_TABLES.items(): op.execute(f"CREATE TABLE {name} ({columns})")
    for table, column in [("zones","boundary"),("latest_state","position"),("flight_intent_segments","geometry"),("operation_volumes","geometry"),("dynamic_constraints","geometry")]: op.execute(f"CREATE INDEX ix_{table}_{column}_gist ON {table} USING gist ({column})")
    for table in ["raw_events","canonical_events","quality_events","quarantine_events"]: op.execute(f"CREATE INDEX ix_{table}_message_id ON {table}(message_id); CREATE INDEX ix_{table}_operation_id ON {table}(operation_id)")
    op.execute("CREATE INDEX ix_flight_intents_operation_id ON flight_intents(operation_id)")

def downgrade() -> None:
    for name in reversed(list(CORE_TABLES)): op.execute(f"DROP TABLE IF EXISTS {name} CASCADE")
    op.execute("DROP EXTENSION IF EXISTS postgis")
