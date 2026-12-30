from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

SAMPLE_SQL = """
CREATE TABLE users (
  id UUID PRIMARY KEY,
  email VARCHAR(255) UNIQUE NOT NULL,
  full_name VARCHAR(120) NOT NULL,
  created_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE orders (
  id UUID PRIMARY KEY,
  user_id UUID NOT NULL REFERENCES users(id),
  total_amount NUMERIC(12, 2) NOT NULL,
  status VARCHAR(40) NOT NULL,
  created_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE order_events (
  id BIGINT PRIMARY KEY,
  order_id UUID NOT NULL REFERENCES orders(id),
  event_type VARCHAR(60) NOT NULL,
  payload JSONB,
  created_at TIMESTAMPTZ NOT NULL
);
"""


def test_health_and_databases():
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"

    d = client.get("/api/databases")
    assert d.status_code == 200
    assert len(d.json()["databases"]) == 8


def test_full_polyglot_pipeline_sql():
    r = client.post(
        "/api/analyze",
        json={
            "schema_text": SAMPLE_SQL,
            "schema_format": "auto",
            "selected_databases": ["postgresql", "mongodb", "redis", "clickhouse", "neo4j", "pgvector"],
            "custom_query_intent": "Top users by total order spend",
        },
    )
    assert r.status_code == 200
    data = r.json()
    assert data["parsed_schema"]["format_detected"] == "sql"
    assert len(data["parsed_schema"]["tables"]) == 3
    assert len(data["er_graph"]["nodes"]) == 3
    assert len(data["er_graph"]["edges"]) >= 2
    assert len(data["pipeline_logs"]) == 5
    assert len(data["queries_by_db"]) == 6
    assert data["architecture"]["complexity_tier"] == "Event-Driven Enterprise"


def test_prisma_and_dsl_parsing():
    prisma_text = """
    model Account {
      id String @id
      email String @unique
      posts Post[]
    }
    model Post {
      id String @id
      title String
      accountId String
      account Account @relation(fields: [accountId], references: [id])
    }
    """
    r = client.post(
        "/api/analyze",
        json={
            "schema_text": prisma_text,
            "schema_format": "auto",
            "selected_databases": ["postgresql", "redis"],
        },
    )
    assert r.status_code == 200
    data = r.json()
    assert data["parsed_schema"]["format_detected"] == "prisma"
    assert len(data["parsed_schema"]["tables"]) == 2
    assert data["architecture"]["complexity_tier"] == "Cached OLTP"


def test_dsl_json_and_streaming_endpoint():
    dsl_text = """
    Table accounts {
      id uuid [pk]
      email string [unique]
    }
    Table transfers {
      id uuid [pk]
      account_id uuid -> accounts.id
      amount decimal
    }
    """
    r = client.post(
        "/api/analyze",
        json={
            "schema_text": dsl_text,
            "schema_format": "auto",
            "selected_databases": ["postgresql"],
        },
    )
    assert r.status_code == 200
    assert r.json()["architecture"]["complexity_tier"] == "Single-Node / Simple"

    with client.stream(
        "POST",
        "/api/analyze/stream",
        json={
            "schema_text": dsl_text,
            "schema_format": "dsl",
            "selected_databases": ["postgresql", "neo4j", "redis"],
            "rows_per_table": 4,
        },
    ) as resp:
        assert resp.status_code == 200
        body = "".join(resp.iter_text())
        assert "event: step" in body
        assert "event: result" in body


def test_sql_upload_crewai_and_synthetic_data():
    sql_with_inserts = SAMPLE_SQL + """
    INSERT INTO users (id, email, full_name, created_at)
    VALUES ('11111111-1111-1111-1111-111111111111', 'alice@test.io', 'Alice Rao', '2026-01-01T00:00:00Z');
    """
    up = client.post(
        "/api/upload-sql",
        files={"file": ("ecommerce.sql", sql_with_inserts.encode("utf-8"), "text/sql")},
    )
    assert up.status_code == 200
    up_json = up.json()
    assert up_json["filename"] == "ecommerce.sql"
    assert up_json["uploaded_insert_counts"]["users"] == 1

    res = client.post(
        "/api/upload-and-analyze",
        files={"file": ("ecommerce.sql", sql_with_inserts.encode("utf-8"), "text/sql")},
        data={"selected_databases": "postgresql,mongodb,redis,neo4j,clickhouse", "rows_per_table": "4"},
    )
    assert res.status_code == 200
    payload = res.json()
    assert len(payload["crew_trace"]) == 3
    assert len(payload["generated_data"]["users"]) == 4
    assert len(payload["generated_data"]["orders"]) == 4
    assert payload["uploaded_seed_rows"]["users"][0]["email"] == "alice@test.io"
    assert payload["saved_run_id"]
    for art in payload["queries_by_db"]:
        assert art["seed_query"] != ""
        if art["db_id"] == "clickhouse":
            for q in art["crud_queries"]:
                assert "ALTER TABLE" not in q["query"]

    hist = client.get("/api/history")
    assert hist.status_code == 200
    runs = hist.json()["runs"]
    assert any(r["id"] == payload["saved_run_id"] for r in runs)

    fetched = client.get(f"/api/history/{payload['saved_run_id']}")
    assert fetched.status_code == 200
    assert fetched.json()["source_name"] == "ecommerce.sql"

    deleted = client.delete(f"/api/history/{payload['saved_run_id']}")
    assert deleted.status_code == 200


def test_live_sandbox_db_stats_and_zip_bundle():
    import io
    import zipfile

    stats = client.get("/api/db-stats")
    assert stats.status_code == 200
    sjson = stats.json()
    assert sjson["backend_tables_count"] == 3
    assert set(sjson["backend_tables"]) == {"saved_runs", "schema_entities", "query_executions"}

    sb = client.post(
        "/api/sandbox/execute",
        json={
            "schema_text": SAMPLE_SQL,
            "schema_format": "sql",
            "query_sql": "SELECT u.email, COUNT(o.id) AS orders_count FROM users u LEFT JOIN orders o ON o.user_id = u.id GROUP BY u.id;",
            "rows_per_table": 4,
        },
    )
    assert sb.status_code == 200
    sb_json = sb.json()
    assert sb_json["status"] == "success"
    assert sb_json["rows_returned"] == 4
    assert "email" in sb_json["columns"]

    zip_resp = client.post(
        "/api/export/bundle",
        json={
            "schema_text": SAMPLE_SQL,
            "schema_format": "sql",
            "selected_databases": ["postgresql", "redis", "clickhouse"],
            "rows_per_table": 3,
        },
    )
    assert zip_resp.status_code == 200
    with zipfile.ZipFile(io.BytesIO(zip_resp.content)) as zf:
        names = set(zf.namelist())
        assert "docker-compose.yml" in names
        assert "models_sqlalchemy.py" in names
        assert "schema.prisma" in names
        assert "pipeline_blueprint.yaml" in names
        assert "ARCHITECTURE.md" in names
        assert "databases/postgresql.sql" in names



