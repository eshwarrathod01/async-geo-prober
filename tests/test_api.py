"""
Integration tests for the REST API.

Tests cover all API endpoints, request validation,
job management, and error handling.
"""

import pytest
from fastapi.testclient import TestClient
from src.api import app, settings, active_jobs, location_cache
from src.prober import ProbeResult


@pytest.fixture
def client():
    """Create a test client for the API."""
    return TestClient(app)


@pytest.fixture(autouse=True)
def reset_state():
    """Reset global state before each test."""
    active_jobs.clear()
    location_cache.clear()
    yield
    active_jobs.clear()
    location_cache.clear()


class TestRootEndpoints:
    """Test root and utility endpoints."""

    def test_root_endpoint(self, client):
        """Test the root endpoint returns API information."""
        response = client.get("/")
        
        assert response.status_code == 200
        data = response.json()
        assert data["service"] == settings.app_name
        assert data["version"] == settings.version
        assert "endpoints" in data

    def test_health_check(self, client):
        """Test health check endpoint."""
        response = client.get("/health")
        
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert "timestamp" in data
        assert data["version"] == settings.version

    def test_docs_available(self, client):
        """Test that API documentation is accessible."""
        response = client.get("/docs")
        assert response.status_code == 200


class TestProbeEndpoint:
    """Test probe job triggering endpoint."""

    def test_trigger_probe_default_config(self, client):
        """Test triggering a probe with default configuration."""
        response = client.post(
            "/probe",
            json={
                "probe_type": "icmp",
                "timeout_ms": 5000,
                "retry_count": 3,
                "concurrent_probes": 50
            }
        )
        
        assert response.status_code == 202
        data = response.json()
        assert "job_id" in data
        assert data["status"] == "queued"
        assert "timestamp" in data
        assert "estimated_duration_sec" in data

    def test_trigger_probe_custom_targets(self, client):
        """Test triggering a probe with custom IP targets."""
        response = client.post(
            "/probe",
            json={
                "probe_type": "icmp",
                "timeout_ms": 3000,
                "retry_count": 2,
                "concurrent_probes": 10,
                "target_ips": ["8.8.8.8", "1.1.1.1"]
            }
        )
        
        assert response.status_code == 202
        data = response.json()
        assert data["status"] == "queued"

    def test_invalid_probe_type(self, client):
        """Test validation of invalid probe type."""
        response = client.post(
            "/probe",
            json={
                "probe_type": "invalid_type",
                "timeout_ms": 5000
            }
        )
        
        assert response.status_code == 422  # Validation error

    def test_timeout_validation(self, client):
        """Test timeout value validation."""
        # Too small
        response = client.post(
            "/probe",
            json={
                "probe_type": "icmp",
                "timeout_ms": 50  # Below minimum of 100
            }
        )
        assert response.status_code == 422

        # Too large
        response = client.post(
            "/probe",
            json={
                "probe_type": "icmp",
                "timeout_ms": 50000  # Above maximum of 30000
            }
        )
        assert response.status_code == 422


class TestLocationEndpoint:
    """Test location data query endpoint."""

    def test_get_location_exists(self, client):
        """Test querying location data for an existing IP."""
        from src.api import LocationData
        
        # Populate cache with test data
        location_cache["8.8.8.8"] = LocationData(
            ip="8.8.8.8",
            avg_latency_ms=12.34,
            min_latency_ms=10.0,
            max_latency_ms=15.0,
            success_rate=100.0,
            city="Mountain View",
            country="US",
            latitude=37.386,
            longitude=-122.084,
            isp="Google LLC",
            last_probe_timestamp="2025-10-29T12:00:00.000Z",
            total_probes=10
        )
        
        response = client.get("/location/8.8.8.8")
        
        assert response.status_code == 200
        data = response.json()
        assert data["ip"] == "8.8.8.8"
        assert data["avg_latency_ms"] == 12.34
        assert data["city"] == "Mountain View"
        assert data["country"] == "US"

    def test_get_location_not_found(self, client):
        """Test querying location data for a non-existent IP."""
        response = client.get("/location/192.0.2.1")
        
        assert response.status_code == 404
        data = response.json()
        assert "detail" in data
        assert "error" in data["detail"]


class TestJobManagement:
    """Test job tracking and management endpoints."""

    def test_list_jobs_empty(self, client):
        """Test listing jobs when none exist."""
        response = client.get("/jobs")
        
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 0
        assert data["jobs"] == []

    def test_list_jobs_with_data(self, client):
        """Test listing jobs with existing data."""
        # Add test jobs
        active_jobs["job1"] = {
            "status": "completed",
            "created_at": "2025-10-29T12:00:00.000Z"
        }
        active_jobs["job2"] = {
            "status": "running",
            "created_at": "2025-10-29T12:01:00.000Z"
        }
        
        response = client.get("/jobs")
        
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 2
        assert len(data["jobs"]) == 2

    def test_list_jobs_with_filter(self, client):
        """Test filtering jobs by status."""
        active_jobs["job1"] = {"status": "completed", "created_at": "2025-10-29T12:00:00"}
        active_jobs["job2"] = {"status": "running", "created_at": "2025-10-29T12:01:00"}
        active_jobs["job3"] = {"status": "completed", "created_at": "2025-10-29T12:02:00"}
        
        response = client.get("/jobs?status_filter=completed")
        
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 2

    def test_get_job_status_exists(self, client):
        """Test getting status of an existing job."""
        active_jobs["test_job"] = {
            "status": "completed",
            "created_at": "2025-10-29T12:00:00.000Z",
            "probe_type": "icmp"
        }
        
        response = client.get("/jobs/test_job")
        
        assert response.status_code == 200
        data = response.json()
        assert data["job_id"] == "test_job"
        assert data["status"] == "completed"

    def test_get_job_status_not_found(self, client):
        """Test getting status of a non-existent job."""
        response = client.get("/jobs/nonexistent_job")
        
        assert response.status_code == 404

    def test_delete_job_completed(self, client):
        """Test deleting a completed job."""
        active_jobs["test_job"] = {
            "status": "completed",
            "created_at": "2025-10-29T12:00:00.000Z"
        }
        
        response = client.delete("/jobs/test_job")
        
        assert response.status_code == 204
        assert "test_job" not in active_jobs

    def test_delete_job_running(self, client):
        """Test that running jobs cannot be deleted."""
        active_jobs["test_job"] = {
            "status": "running",
            "created_at": "2025-10-29T12:00:00.000Z"
        }
        
        response = client.delete("/jobs/test_job")
        
        assert response.status_code == 400
        assert "test_job" in active_jobs

    def test_delete_job_not_found(self, client):
        """Test deleting a non-existent job."""
        response = client.delete("/jobs/nonexistent_job")
        
        assert response.status_code == 404


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
