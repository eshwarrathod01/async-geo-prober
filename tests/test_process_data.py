"""
Unit tests for the data processing pipeline.

Tests cover IP anonymization, geolocation enrichment,
aggregation logic, and privacy compliance.
"""

import pytest
from pyspark.sql import SparkSession
from src.process_data import GeoProbeProcessor


@pytest.fixture(scope="module")
def spark():
    """Create a Spark session for testing."""
    spark = (
        SparkSession.builder
        .appName("TestGeoProbeProcessor")
        .master("local[2]")
        .getOrCreate()
    )
    yield spark
    spark.stop()


class TestIPAnonymization:
    """Test suite for IP address anonymization."""

    def test_ipv4_anonymization(self):
        """Test IPv4 address anonymization."""
        processor = GeoProbeProcessor()
        
        test_cases = [
            ("192.168.1.123", "192.168.1.0"),
            ("10.0.0.255", "10.0.0.0"),
            ("8.8.8.8", "8.8.8.0"),
            ("172.16.254.1", "172.16.254.0"),
        ]
        
        for original, expected in test_cases:
            anonymized = processor.anonymize_ip_address(original)
            assert anonymized == expected, f"Failed for {original}"

    def test_ipv6_anonymization(self):
        """Test IPv6 address anonymization."""
        processor = GeoProbeProcessor()
        
        # IPv6 should zero out the last 64 bits
        original = "2001:0db8:85a3:0000:0000:8a2e:0370:7334"
        anonymized = processor.anonymize_ip_address(original)
        
        # Should preserve network prefix
        assert anonymized.startswith("2001:db8:85a3::")

    def test_invalid_ip_handling(self):
        """Test handling of invalid IP addresses."""
        processor = GeoProbeProcessor()
        
        invalid_ips = [
            "not.an.ip.address",
            "256.256.256.256",
            "",
            "incomplete",
        ]
        
        for invalid_ip in invalid_ips:
            # Should return original value on error
            result = processor.anonymize_ip_address(invalid_ip)
            assert result == invalid_ip


class TestNetworkPrefixExtraction:
    """Test network prefix extraction."""

    def test_ipv4_prefix_extraction(self):
        """Test extracting /24 prefix from IPv4."""
        processor = GeoProbeProcessor()
        
        test_cases = [
            ("192.168.1.123", "192.168.1.0/24"),
            ("10.0.0.255", "10.0.0.0/24"),
            ("8.8.8.8", "8.8.8.0/24"),
        ]
        
        for ip, expected_prefix in test_cases:
            prefix = processor.extract_network_prefix(ip, prefix_length=24)
            assert prefix == expected_prefix


class TestDataProcessingPipeline:
    """Test the complete data processing pipeline."""

    def test_aggregation_logic(self, spark, tmp_path):
        """Test latency aggregation by IP address."""
        processor = GeoProbeProcessor(spark=spark)
        
        # Create test data
        test_data = [
            ("8.8.8.8", "icmp", 10.5, True, "2025-10-29T12:00:00", None, 0, "us", "Google DNS"),
            ("8.8.8.8", "icmp", 12.3, True, "2025-10-29T12:00:01", None, 0, "us", "Google DNS"),
            ("8.8.8.8", "icmp", 11.1, True, "2025-10-29T12:00:02", None, 0, "us", "Google DNS"),
            ("1.1.1.1", "icmp", 20.0, True, "2025-10-29T12:00:00", None, 0, "us", "Cloudflare"),
        ]
        
        columns = ["ip", "probe_type", "latency_ms", "success", "timestamp", 
                   "error", "retry_count", "region", "description"]
        
        df = spark.createDataFrame(test_data, schema=columns)
        
        # Test aggregation
        aggregated = processor.aggregate_latency_data(df)
        
        # Should have 2 unique IPs
        assert aggregated.count() == 2
        
        # Check aggregated values for 8.8.8.8
        result = aggregated.filter(aggregated.ip == "8.8.8.8").collect()[0]
        assert result.total_probes == 3
        assert result.successful_probes == 3
        assert result.success_rate == 100.0
        assert 10.0 <= result.avg_latency_ms <= 13.0
        assert result.min_latency_ms == 10.5
        assert result.max_latency_ms == 12.3

    def test_privacy_anonymization_applied(self, spark):
        """Test that privacy anonymization is correctly applied."""
        processor = GeoProbeProcessor(spark=spark)
        
        # Create test data with identifiable IPs
        test_data = [
            ("192.168.1.123", 10.5, "2025-10-29T12:00:00"),
            ("10.0.0.255", 20.0, "2025-10-29T12:00:01"),
        ]
        
        columns = ["ip", "avg_latency_ms", "last_probe_timestamp"]
        df = spark.createDataFrame(test_data, schema=columns)
        
        # Apply anonymization
        anonymized_df = processor.apply_privacy_anonymization(df)
        
        # Collect results
        results = anonymized_df.collect()
        
        # Check that IPs are anonymized
        assert results[0].ip == "192.168.1.0"
        assert results[1].ip == "10.0.0.0"
        
        # Other columns should be preserved
        assert results[0].avg_latency_ms == 10.5
        assert results[1].avg_latency_ms == 20.0


class TestGeoEnrichment:
    """Test geolocation enrichment functionality."""

    def test_geo_database_join(self, spark):
        """Test joining probe data with geo database."""
        processor = GeoProbeProcessor(spark=spark)
        
        # Create mock probe data
        probe_data = [
            ("8.8.8.8", 10.5, "8.8.8.0/24"),
        ]
        probe_columns = ["ip", "avg_latency_ms", "ip_prefix"]
        probe_df = spark.createDataFrame(probe_data, schema=probe_columns)
        
        # Create mock geo database
        geo_data = [
            ("8.8.8.0/24", "Mountain View", "US", 37.386, -122.084, 15169, "Google LLC"),
        ]
        geo_columns = ["ip_prefix", "city", "country", "latitude", "longitude", "asn", "isp"]
        geo_df = spark.createDataFrame(geo_data, schema=geo_columns)
        
        # Perform enrichment (simplified version)
        enriched = probe_df.join(geo_df, "ip_prefix", "left")
        
        result = enriched.collect()[0]
        assert result.city == "Mountain View"
        assert result.country == "US"
        assert result.isp == "Google LLC"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
