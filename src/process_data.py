"""
PySpark data processing pipeline for network probe results.

This module processes raw probe results, aggregates latency metrics,
enriches data with geolocation information, and implements privacy-preserving
IP address anonymization for compliance with data protection requirements.
"""

import ipaddress
import logging
from pathlib import Path
from typing import Optional

from pyspark.sql import SparkSession, DataFrame
from pyspark.sql import functions as F
from pyspark.sql.types import (
    StructType, StructField, StringType, DoubleType,
    BooleanType, IntegerType, TimestampType
)


# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class GeoProbeProcessor:
    """
    Processes network probe results with geolocation enrichment and privacy protection.
    
    This processor aggregates latency data, enriches it with geographic information,
    and implements IP anonymization to ensure privacy compliance (GDPR, CCPA).
    """

    def __init__(self, spark: Optional[SparkSession] = None):
        """
        Initialize the processor with a Spark session.

        Args:
            spark: Optional SparkSession. If not provided, a new session is created.
        """
        if spark is None:
            self.spark = (
                SparkSession.builder
                .appName("AsyncGeoProber-DataProcessor")
                .config("spark.sql.adaptive.enabled", "true")
                .config("spark.sql.adaptive.coalescePartitions.enabled", "true")
                .config("spark.serializer", "org.apache.spark.serializer.KryoSerializer")
                .getOrCreate()
            )
        else:
            self.spark = spark

        logger.info(f"Spark session initialized: {self.spark.sparkContext.applicationId}")

    def anonymize_ip_address(self, ip_address: str) -> str:
        """
        Anonymize an IP address by zeroing out the last octet.
        
        PRIVACY NOTICE: This anonymization technique helps protect user privacy
        by removing the host-specific portion of IPv4 addresses, making it harder
        to identify individual users or devices while preserving network-level
        geolocation capability. This is critical for:
        
        1. GDPR Compliance: IP addresses are considered personal data under GDPR.
           Anonymization reduces the risk of identifying individuals.
        
        2. CCPA Compliance: California Consumer Privacy Act requires reasonable
           security measures for personal information.
        
        3. Netflix Privacy Standards: Aligns with Netflix's commitment to user
           privacy and data minimization principles.
        
        4. Data Retention: Anonymized data can be retained longer for analytics
           without violating data protection regulations.
        
        Example: 192.168.1.123 -> 192.168.1.0
        
        For IPv6, we zero out the last 64 bits (interface identifier), preserving
        only the network prefix.
        
        Args:
            ip_address: The IP address to anonymize
            
        Returns:
            Anonymized IP address string
        """
        try:
            ip_obj = ipaddress.ip_address(ip_address)
            
            if ip_obj.version == 4:
                # For IPv4: Zero out last octet (host portion)
                # This preserves the /24 network while removing host identity
                octets = ip_address.split('.')
                octets[-1] = '0'
                anonymized = '.'.join(octets)
                
            else:  # IPv6
                # For IPv6: Zero out the last 64 bits (interface identifier)
                # This preserves the /64 network prefix
                ip_int = int(ip_obj)
                # Mask to clear last 64 bits
                network_mask = (0xFFFFFFFFFFFFFFFF << 64)
                anonymized_int = ip_int & network_mask
                anonymized = str(ipaddress.IPv6Address(anonymized_int))
            
            return anonymized
            
        except ValueError as e:
            logger.warning(f"Invalid IP address format: {ip_address}, error: {e}")
            return ip_address  # Return original if parsing fails

    def read_probe_results(self, input_path: str) -> DataFrame:
        """
        Read raw probe results from S3 or local storage.

        Args:
            input_path: S3 path or local path to JSON results
                       e.g., "s3://results-bucket/probe_results_*.json"
                       or "file:///path/to/results/*.json"

        Returns:
            DataFrame containing raw probe results
        """
        logger.info(f"Reading probe results from: {input_path}")
        
        # Define schema for probe results
        schema = StructType([
            StructField("ip", StringType(), False),
            StructField("probe_type", StringType(), False),
            StructField("latency_ms", DoubleType(), True),
            StructField("success", BooleanType(), False),
            StructField("timestamp", TimestampType(), False),
            StructField("error", StringType(), True),
            StructField("retry_count", IntegerType(), True),
            StructField("region", StringType(), True),
            StructField("description", StringType(), True)
        ])

        # Read JSON files
        df = self.spark.read.schema(schema).json(input_path)
        
        record_count = df.count()
        logger.info(f"Loaded {record_count} probe result records")
        
        return df

    def read_geo_database(self, geo_db_path: str) -> DataFrame:
        """
        Read geolocation database from CSV.

        Args:
            geo_db_path: Path to geolocation database CSV file

        Returns:
            DataFrame containing geolocation mappings
        """
        logger.info(f"Reading geo database from: {geo_db_path}")
        
        df = (
            self.spark.read
            .option("header", "true")
            .option("inferSchema", "true")
            .csv(geo_db_path)
        )
        
        record_count = df.count()
        logger.info(f"Loaded {record_count} geolocation records")
        
        return df

    def extract_network_prefix(self, ip_address: str, prefix_length: int = 24) -> str:
        """
        Extract network prefix from IP address.
        
        Args:
            ip_address: IP address string
            prefix_length: CIDR prefix length (default: 24 for /24 networks)
            
        Returns:
            Network prefix in CIDR notation
        """
        try:
            ip_obj = ipaddress.ip_address(ip_address)
            network = ipaddress.ip_network(f"{ip_address}/{prefix_length}", strict=False)
            return str(network)
        except ValueError:
            return None

    def aggregate_latency_data(self, probe_df: DataFrame) -> DataFrame:
        """
        Aggregate latency measurements by IP address.

        Computes statistical metrics including:
        - Average latency
        - Minimum latency
        - Maximum latency
        - Standard deviation
        - Success rate
        - Total probe count

        Args:
            probe_df: DataFrame containing raw probe results

        Returns:
            DataFrame with aggregated latency metrics per IP
        """
        logger.info("Aggregating latency data by IP address")
        
        aggregated = (
            probe_df
            .groupBy("ip")
            .agg(
                F.avg("latency_ms").alias("avg_latency_ms"),
                F.min("latency_ms").alias("min_latency_ms"),
                F.max("latency_ms").alias("max_latency_ms"),
                F.stddev("latency_ms").alias("stddev_latency_ms"),
                F.count("*").alias("total_probes"),
                F.sum(F.when(F.col("success") == True, 1).otherwise(0)).alias("successful_probes"),
                F.max("timestamp").alias("last_probe_timestamp"),
                F.first("region").alias("region"),
                F.first("description").alias("description")
            )
        )
        
        # Calculate success rate
        aggregated = aggregated.withColumn(
            "success_rate",
            (F.col("successful_probes") / F.col("total_probes") * 100).cast(DoubleType())
        )
        
        # Round numeric values for readability
        aggregated = aggregated.withColumn(
            "avg_latency_ms", F.round(F.col("avg_latency_ms"), 2)
        ).withColumn(
            "min_latency_ms", F.round(F.col("min_latency_ms"), 2)
        ).withColumn(
            "max_latency_ms", F.round(F.col("max_latency_ms"), 2)
        ).withColumn(
            "stddev_latency_ms", F.round(F.col("stddev_latency_ms"), 2)
        ).withColumn(
            "success_rate", F.round(F.col("success_rate"), 2)
        )
        
        logger.info(f"Aggregation complete: {aggregated.count()} unique IPs")
        
        return aggregated

    def enrich_with_geolocation(
        self,
        probe_df: DataFrame,
        geo_df: DataFrame
    ) -> DataFrame:
        """
        Enrich probe data with geolocation information.

        Matches IP addresses to geographic locations using network prefix matching.

        Args:
            probe_df: Aggregated probe results
            geo_df: Geolocation database

        Returns:
            DataFrame enriched with city, country, coordinates, and ISP info
        """
        logger.info("Enriching data with geolocation information")
        
        # Register UDF for network prefix extraction
        extract_prefix_udf = F.udf(self.extract_network_prefix, StringType())
        
        # Add network prefix to probe data
        probe_with_prefix = probe_df.withColumn(
            "ip_prefix",
            extract_prefix_udf(F.col("ip"))
        )
        
        # Join with geo database
        enriched = probe_with_prefix.join(
            geo_df,
            probe_with_prefix.ip_prefix == geo_df.ip_prefix,
            "left"
        )
        
        # Select and rename columns
        enriched = enriched.select(
            probe_with_prefix.ip,
            probe_with_prefix.avg_latency_ms,
            probe_with_prefix.min_latency_ms,
            probe_with_prefix.max_latency_ms,
            probe_with_prefix.stddev_latency_ms,
            probe_with_prefix.success_rate,
            probe_with_prefix.total_probes,
            probe_with_prefix.successful_probes,
            probe_with_prefix.last_probe_timestamp,
            probe_with_prefix.region,
            probe_with_prefix.description,
            geo_df.city.alias("geo_city"),
            geo_df.country.alias("geo_country"),
            geo_df.latitude.alias("geo_latitude"),
            geo_df.longitude.alias("geo_longitude"),
            geo_df.asn.alias("geo_asn"),
            geo_df.isp.alias("geo_isp")
        )
        
        logger.info("Geolocation enrichment complete")
        
        return enriched

    def apply_privacy_anonymization(self, df: DataFrame) -> DataFrame:
        """
        Apply privacy-preserving IP anonymization to the dataset.

        This method implements IP address anonymization to comply with
        privacy regulations and Netflix data protection standards.

        Args:
            df: DataFrame containing IP addresses

        Returns:
            DataFrame with anonymized IP addresses
        """
        logger.info("Applying privacy-preserving IP anonymization")
        
        # Register anonymization UDF
        anonymize_udf = F.udf(self.anonymize_ip_address, StringType())
        
        # Apply anonymization and create new column
        anonymized_df = df.withColumn(
            "anonymized_ip",
            anonymize_udf(F.col("ip"))
        )
        
        # Drop original IP and rename anonymized IP
        anonymized_df = (
            anonymized_df
            .drop("ip")
            .withColumnRenamed("anonymized_ip", "ip")
        )
        
        # Reorder columns to put IP first
        columns = ["ip"] + [col for col in anonymized_df.columns if col != "ip"]
        anonymized_df = anonymized_df.select(*columns)
        
        logger.info("IP anonymization complete - dataset is now privacy-compliant")
        
        return anonymized_df

    def save_to_parquet(self, df: DataFrame, output_path: str) -> None:
        """
        Save processed data to Parquet format.

        Parquet provides:
        - Columnar storage for efficient analytics
        - Built-in compression
        - Schema preservation
        - Fast query performance

        Args:
            df: DataFrame to save
            output_path: S3 or local path for output
                        e.g., "s3://results-bucket/processed/probe_data.parquet"
        """
        logger.info(f"Saving processed data to: {output_path}")
        
        (
            df
            .repartition(4)  # Optimize partition count for downstream processing
            .write
            .mode("overwrite")
            .option("compression", "snappy")
            .parquet(output_path)
        )
        
        logger.info(f"Data successfully saved to {output_path}")

    def process_pipeline(
        self,
        probe_results_path: str,
        geo_db_path: str,
        output_path: str,
        apply_anonymization: bool = True
    ) -> DataFrame:
        """
        Execute the complete data processing pipeline.

        Pipeline stages:
        1. Read raw probe results
        2. Read geolocation database
        3. Aggregate latency metrics
        4. Enrich with geolocation data
        5. Apply privacy anonymization (optional)
        6. Save to Parquet

        Args:
            probe_results_path: Path to raw probe results
            geo_db_path: Path to geolocation database
            output_path: Path for output Parquet file
            apply_anonymization: Whether to anonymize IP addresses (default: True)

        Returns:
            Final processed DataFrame
        """
        logger.info("="*60)
        logger.info("Starting GeoProbe Data Processing Pipeline")
        logger.info("="*60)
        
        # Stage 1: Read raw data
        probe_df = self.read_probe_results(probe_results_path)
        geo_df = self.read_geo_database(geo_db_path)
        
        # Stage 2: Aggregate latency data
        aggregated_df = self.aggregate_latency_data(probe_df)
        
        # Stage 3: Enrich with geolocation
        enriched_df = self.enrich_with_geolocation(aggregated_df, geo_df)
        
        # Stage 4: Apply privacy anonymization
        if apply_anonymization:
            final_df = self.apply_privacy_anonymization(enriched_df)
        else:
            final_df = enriched_df
            logger.warning("Privacy anonymization DISABLED - use with caution!")
        
        # Stage 5: Save to Parquet
        self.save_to_parquet(final_df, output_path)
        
        # Show sample results
        logger.info("\nSample of processed data:")
        final_df.show(10, truncate=False)
        
        logger.info("="*60)
        logger.info("Pipeline execution complete!")
        logger.info("="*60)
        
        return final_df

    def stop(self) -> None:
        """Stop the Spark session."""
        self.spark.stop()
        logger.info("Spark session stopped")


def main() -> None:
    """Main entry point for the data processing script."""
    # Initialize processor
    processor = GeoProbeProcessor()
    
    try:
        # Configure paths
        # For local development
        probe_results_path = "file:///d:/Netflix/Network Measurement&IP Geoloaction/async-geo-prober/results/*.json"
        geo_db_path = "file:///d:/Netflix/Network Measurement&IP Geoloaction/async-geo-prober/data/geo_database.csv"
        output_path = "file:///d:/Netflix/Network Measurement&IP Geoloaction/async-geo-prober/data/processed/probe_data.parquet"
        
        # For production with S3
        # probe_results_path = "s3://results-bucket/raw/probe_results_*.json"
        # geo_db_path = "s3://geo-data-bucket/geo_database.csv"
        # output_path = "s3://results-bucket/processed/probe_data.parquet"
        
        # Execute pipeline
        processor.process_pipeline(
            probe_results_path=probe_results_path,
            geo_db_path=geo_db_path,
            output_path=output_path,
            apply_anonymization=True  # Enable privacy protection
        )
        
    finally:
        processor.stop()


if __name__ == "__main__":
    main()
