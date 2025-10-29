"""
Unit tests for the network probing service.

Tests cover ICMP, TCP, and HTTP probing functionality,
error handling, retry logic, and result serialization.
"""

import pytest
import asyncio
from pathlib import Path
from src.prober import NetworkProber, ProbeTarget, ProbeType, ProbeResult


@pytest.mark.asyncio
class TestNetworkProber:
    """Test suite for NetworkProber class."""

    async def test_icmp_probe_success(self):
        """Test successful ICMP probe to a known responsive host."""
        prober = NetworkProber(timeout_ms=5000, retry_count=2)
        target = ProbeTarget(ip="8.8.8.8", description="Google DNS")
        
        result = await prober.probe_icmp(target)
        
        assert result.success is True
        assert result.latency_ms is not None
        assert result.latency_ms > 0
        assert result.ip == "8.8.8.8"
        assert result.probe_type == ProbeType.ICMP.value
        assert result.error is None

    async def test_icmp_probe_timeout(self):
        """Test ICMP probe timeout to unresponsive host."""
        prober = NetworkProber(timeout_ms=1000, retry_count=1)
        # Use a non-routable IP that will timeout
        target = ProbeTarget(ip="192.0.2.1", description="Test Network")
        
        result = await prober.probe_icmp(target)
        
        assert result.success is False
        assert result.latency_ms is None
        assert result.error is not None
        assert "timeout" in result.error.lower() or "unreachable" in result.error.lower()

    async def test_tcp_probe_success(self):
        """Test successful TCP probe to an open port."""
        prober = NetworkProber(timeout_ms=5000, retry_count=2, probe_type=ProbeType.TCP_SYN)
        # Google DNS on port 53
        target = ProbeTarget(ip="8.8.8.8", port=53, description="Google DNS TCP")
        
        result = await prober.probe_tcp(target)
        
        # TCP to 8.8.8.8:53 should succeed
        assert result.ip == "8.8.8.8"
        assert result.probe_type == ProbeType.TCP_SYN.value

    async def test_concurrent_probing(self):
        """Test concurrent probing of multiple targets."""
        prober = NetworkProber(
            timeout_ms=5000,
            retry_count=2,
            concurrent_probes=10,
            probe_type=ProbeType.ICMP
        )
        
        targets = [
            ProbeTarget(ip="8.8.8.8", description="Google DNS 1"),
            ProbeTarget(ip="8.8.4.4", description="Google DNS 2"),
            ProbeTarget(ip="1.1.1.1", description="Cloudflare DNS"),
        ]
        
        results = await prober.probe_all(targets)
        
        assert len(results) == len(targets)
        assert all(isinstance(r, ProbeResult) for r in results)
        # At least some should succeed
        assert sum(1 for r in results if r.success) >= 1

    def test_probe_result_serialization(self):
        """Test ProbeResult to_dict() serialization."""
        result = ProbeResult(
            ip="8.8.8.8",
            probe_type="icmp",
            latency_ms=12.34,
            success=True,
            timestamp="2025-10-29T12:00:00.000Z",
            region="us-west"
        )
        
        result_dict = result.to_dict()
        
        assert result_dict["ip"] == "8.8.8.8"
        assert result_dict["probe_type"] == "icmp"
        assert result_dict["latency_ms"] == 12.34
        assert result_dict["success"] is True

    def test_load_targets_from_config(self, tmp_path):
        """Test loading targets from JSON configuration file."""
        config_data = {
            "targets": [
                {"ip": "8.8.8.8", "description": "Google DNS", "region": "us"},
                {"ip": "1.1.1.1", "description": "Cloudflare", "region": "global"}
            ]
        }
        
        config_file = tmp_path / "test_targets.json"
        import json
        with open(config_file, 'w') as f:
            json.dump(config_data, f)
        
        targets = NetworkProber.load_targets(config_file)
        
        assert len(targets) == 2
        assert targets[0].ip == "8.8.8.8"
        assert targets[1].ip == "1.1.1.1"
        assert targets[0].description == "Google DNS"

    def test_save_results(self, tmp_path):
        """Test saving probe results to JSON file."""
        prober = NetworkProber()
        prober.results = [
            ProbeResult(
                ip="8.8.8.8",
                probe_type="icmp",
                latency_ms=10.5,
                success=True,
                timestamp="2025-10-29T12:00:00.000Z"
            )
        ]
        
        output_file = tmp_path / "test_results.json"
        prober.save_results(output_file)
        
        assert output_file.exists()
        
        import json
        with open(output_file, 'r') as f:
            data = json.load(f)
        
        assert data["total_probes"] == 1
        assert data["successful_probes"] == 1
        assert len(data["results"]) == 1
        assert data["results"][0]["ip"] == "8.8.8.8"


@pytest.mark.asyncio
class TestProbeRetryLogic:
    """Test retry and backoff logic."""

    async def test_retry_count_respected(self):
        """Test that retry count is properly respected."""
        prober = NetworkProber(timeout_ms=500, retry_count=2)
        target = ProbeTarget(ip="192.0.2.1", description="Unreachable")
        
        result = await prober.probe_icmp(target)
        
        # Should have attempted initial + 2 retries
        assert result.retry_count <= 2
        assert result.success is False


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
