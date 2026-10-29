from unittest.mock import patch, MagicMock
import uuid
from app.models.institution import Institution
from app.core.storage import ensure_bucket_exists


def test_health_healthy(client):
    """Test /api/v1/health when both DB and storage are healthy."""
    with patch("app.api.v1.health.check_db_connection", return_value=True), \
         patch("app.api.v1.health.check_storage_connection", return_value=True):
        response = client.get("/api/v1/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert data["database"] == "connected"
        assert data["storage"] == "connected"


def test_health_database_failure(client):
    """Test /api/v1/health when database is unreachable."""
    with patch("app.api.v1.health.check_db_connection", return_value=False), \
         patch("app.api.v1.health.check_storage_connection", return_value=True):
        response = client.get("/api/v1/health")
        assert response.status_code == 503
        data = response.json()
        assert data["status"] == "degraded"
        assert data["database"] == "disconnected"
        assert data["storage"] == "connected"


def test_health_storage_failure(client):
    """Test /api/v1/health when storage is unreachable."""
    with patch("app.api.v1.health.check_db_connection", return_value=True), \
         patch("app.api.v1.health.check_storage_connection", return_value=False):
        response = client.get("/api/v1/health")
        assert response.status_code == 503
        data = response.json()
        assert data["status"] == "degraded"
        assert data["database"] == "connected"
        assert data["storage"] == "disconnected"


def test_institution_model_crud(db_session):
    """Test Institution model persistence and retrieval."""
    test_id = uuid.uuid4()
    inst = Institution(
        id=test_id,
        name="MIT Pune",
        code="MITP-01",
    )
    db_session.add(inst)
    db_session.commit()

    retrieved = db_session.query(Institution).filter_by(code="MITP-01").first()
    assert retrieved is not None
    assert retrieved.id == test_id
    assert retrieved.name == "MIT Pune"
    assert retrieved.created_at is not None


def test_minio_bucket_creation():
    """Test bucket creation helper logic."""
    mock_s3 = MagicMock()
    mock_s3.list_buckets.return_value = {"Buckets": [{"Name": "existing-bucket"}]}

    with patch("app.core.storage.get_s3_client", return_value=mock_s3):
        # Already exists
        result_existing = ensure_bucket_exists("existing-bucket")
        assert result_existing is True
        mock_s3.create_bucket.assert_not_called()

        # Needs creation
        result_new = ensure_bucket_exists("new-bucket")
        assert result_new is True
        mock_s3.create_bucket.assert_called_once_with(Bucket="new-bucket")


def test_alembic_migration_script():
    """Verify that Alembic migration script defines upgrade and downgrade."""
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "migration_001",
        "alembic/versions/001_create_institutions_table.py",
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.revision == "001_create_institutions_table"
    assert hasattr(module, "upgrade")
    assert hasattr(module, "downgrade")

