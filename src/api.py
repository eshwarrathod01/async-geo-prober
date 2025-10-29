"""
REST API service for async-geo-prober.

Provides HTTP endpoints for triggering network probes and querying
aggregated latency and geolocation data. Built with FastAPI for
high performance async operations.
"""

import asyncio
import json
import logging
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Dict, Any
from enum import Enum

from fastapi import FastAPI, HTTPException, BackgroundTasks, Query, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, validator
from pydantic_settings import BaseSettings

from prober import NetworkProber, ProbeTarget, ProbeType, ProbeResult


# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class Settings(BaseSettings):
    """Application settings with environment variable support."""
    
    app_name: str = "Async Geo Prober API"
    version: str = "1.0.0"
    debug: bool = False
    
    # Probe configuration
    default_timeout_ms: int = 5000
    default_retry_count: int = 3
    default_concurrent_probes: int = 50
    
    # Paths
    config_dir: Path = Path(__file__).parent.parent / "config"
    results_dir: Path = Path(__file__).parent.parent / "results"
    data_dir: Path = Path(__file__).parent.parent / "data"
    
    class Config:
        env_prefix = "GEOPROBER_"
        case_sensitive = False


settings = Settings()

# Initialize FastAPI app
app = FastAPI(
    title=settings.app_name,
    version=settings.version,
    description=(
        "Asynchronous network probing service with geolocation inference. "
        "Designed for Netflix Open Connect GNI applications."
    ),
    docs_url="/docs",
    redoc_url="/redoc"
)


# Pydantic models for request/response validation
class ProbeJobRequest(BaseModel):
    """Request model for triggering a probe job."""
    
    probe_type: str = Field(
        default="icmp",
        description="Type of probe: icmp, tcp_syn, or http"
    )
    timeout_ms: int = Field(
        default=5000,
        ge=100,
        le=30000,
        description="Probe timeout in milliseconds (100-30000)"
    )
    retry_count: int = Field(
        default=3,
        ge=0,
        le=10,
        description="Number of retry attempts (0-10)"
    )
    concurrent_probes: int = Field(
        default=50,
        ge=1,
        le=500,
        description="Maximum concurrent probes (1-500)"
    )
    target_ips: Optional[List[str]] = Field(
        default=None,
        description="Optional list of specific IPs to probe. If not provided, uses targets.json"
    )
    
    @validator('probe_type')
    def validate_probe_type(cls, v):
        """Validate probe type."""
        valid_types = ['icmp', 'tcp_syn', 'http']
        if v.lower() not in valid_types:
            raise ValueError(f"probe_type must be one of: {valid_types}")
        return v.lower()


class ProbeJobResponse(BaseModel):
    """Response model for probe job initiation."""
    
    job_id: str
    status: str
    message: str
    timestamp: str
    estimated_duration_sec: float


class LocationData(BaseModel):
    """Response model for IP location data."""
    
    ip: str
    avg_latency_ms: Optional[float] = None
    min_latency_ms: Optional[float] = None
    max_latency_ms: Optional[float] = None
    success_rate: Optional[float] = None
    city: Optional[str] = None
    country: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    isp: Optional[str] = None
    last_probe_timestamp: Optional[str] = None
    total_probes: Optional[int] = None


class HealthResponse(BaseModel):
    """Health check response model."""
    
    status: str
    timestamp: str
    version: str
    uptime_seconds: float


# Global state for job tracking
active_jobs: Dict[str, Dict[str, Any]] = {}
job_results: Dict[str, List[ProbeResult]] = {}


# In-memory cache for location data (in production, use Redis or similar)
location_cache: Dict[str, LocationData] = {}


def load_location_data_from_results() -> None:
    """
    Load the most recent location data from processed results.
    
    In production, this would query a database or read from Parquet files.
    For this demo, we'll load from the most recent probe results.
    """
    global location_cache
    
    results_dir = settings.results_dir
    if not results_dir.exists():
        logger.warning(f"Results directory not found: {results_dir}")
        return
    
    # Find most recent results file
    result_files = sorted(results_dir.glob("probe_results_*.json"))
    if not result_files:
        logger.warning("No probe results found")
        return
    
    latest_file = result_files[-1]
    logger.info(f"Loading location data from: {latest_file}")
    
    try:
        with open(latest_file, 'r') as f:
            data = json.load(f)
        
        # Build location cache from results
        for result in data.get('results', []):
            if result.get('success'):
                ip = result['ip']
                location_cache[ip] = LocationData(
                    ip=ip,
                    avg_latency_ms=result.get('latency_ms'),
                    min_latency_ms=result.get('latency_ms'),
                    max_latency_ms=result.get('latency_ms'),
                    success_rate=100.0,
                    city=None,  # Would be enriched from geo database
                    country=None,
                    latitude=None,
                    longitude=None,
                    isp=None,
                    last_probe_timestamp=result.get('timestamp'),
                    total_probes=1
                )
        
        logger.info(f"Loaded {len(location_cache)} IP locations into cache")
        
    except Exception as e:
        logger.error(f"Error loading location data: {e}")


async def run_probe_job(
    job_id: str,
    probe_request: ProbeJobRequest
) -> None:
    """
    Background task to execute a probe job.
    
    Args:
        job_id: Unique job identifier
        probe_request: Probe configuration
    """
    try:
        # Update job status
        active_jobs[job_id]['status'] = 'running'
        active_jobs[job_id]['start_time'] = datetime.utcnow().isoformat()
        
        logger.info(f"Starting probe job {job_id}")
        
        # Load targets
        if probe_request.target_ips:
            # Use provided IPs
            targets = [
                ProbeTarget(ip=ip, description=f"Custom target {ip}")
                for ip in probe_request.target_ips
            ]
        else:
            # Load from configuration
            config_path = settings.config_dir / "targets.json"
            targets = NetworkProber.load_targets(config_path)
        
        # Map probe type string to enum
        probe_type_map = {
            'icmp': ProbeType.ICMP,
            'tcp_syn': ProbeType.TCP_SYN,
            'http': ProbeType.HTTP
        }
        
        # Initialize prober
        prober = NetworkProber(
            timeout_ms=probe_request.timeout_ms,
            retry_count=probe_request.retry_count,
            concurrent_probes=probe_request.concurrent_probes,
            probe_type=probe_type_map[probe_request.probe_type]
        )
        
        # Execute probing
        results = await prober.probe_all(targets)
        
        # Save results
        output_path = settings.results_dir / f"probe_results_{job_id}.json"
        prober.save_results(output_path)
        
        # Store results in memory
        job_results[job_id] = results
        
        # Update location cache with new data
        for result in results:
            if result.success:
                location_cache[result.ip] = LocationData(
                    ip=result.ip,
                    avg_latency_ms=result.latency_ms,
                    min_latency_ms=result.latency_ms,
                    max_latency_ms=result.latency_ms,
                    success_rate=100.0,
                    city=None,
                    country=None,
                    latitude=None,
                    longitude=None,
                    isp=None,
                    last_probe_timestamp=result.timestamp,
                    total_probes=1
                )
        
        # Update job status
        active_jobs[job_id]['status'] = 'completed'
        active_jobs[job_id]['end_time'] = datetime.utcnow().isoformat()
        active_jobs[job_id]['results_count'] = len(results)
        active_jobs[job_id]['success_count'] = sum(1 for r in results if r.success)
        
        logger.info(f"Probe job {job_id} completed successfully")
        
    except Exception as e:
        logger.error(f"Error in probe job {job_id}: {e}", exc_info=True)
        active_jobs[job_id]['status'] = 'failed'
        active_jobs[job_id]['error'] = str(e)
        active_jobs[job_id]['end_time'] = datetime.utcnow().isoformat()


@app.on_event("startup")
async def startup_event():
    """Initialize application on startup."""
    logger.info("Starting Async Geo Prober API")
    
    # Create necessary directories
    settings.results_dir.mkdir(parents=True, exist_ok=True)
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    
    # Load existing location data
    load_location_data_from_results()
    
    logger.info("Application startup complete")


@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on application shutdown."""
    logger.info("Shutting down Async Geo Prober API")


@app.get("/", response_class=JSONResponse)
async def root():
    """Root endpoint with API information."""
    return {
        "service": settings.app_name,
        "version": settings.version,
        "status": "operational",
        "endpoints": {
            "docs": "/docs",
            "health": "/health",
            "probe": "/probe",
            "location": "/location/{ip_address}",
            "jobs": "/jobs",
            "job_status": "/jobs/{job_id}"
        }
    }


@app.get("/health", response_model=HealthResponse)
async def health_check():
    """
    Health check endpoint for monitoring and load balancers.
    
    Returns:
        Health status information
    """
    # In production, add checks for database connectivity, disk space, etc.
    return HealthResponse(
        status="healthy",
        timestamp=datetime.utcnow().isoformat(),
        version=settings.version,
        uptime_seconds=0.0  # Would track actual uptime in production
    )


@app.post("/probe", response_model=ProbeJobResponse, status_code=status.HTTP_202_ACCEPTED)
async def trigger_probe(
    probe_request: ProbeJobRequest,
    background_tasks: BackgroundTasks
):
    """
    Trigger a new network probing job.
    
    This endpoint initiates an asynchronous probing job that measures
    network latency to configured or specified IP addresses.
    
    Args:
        probe_request: Probe configuration parameters
        background_tasks: FastAPI background task handler
    
    Returns:
        Job information including job_id for status tracking
    """
    # Generate unique job ID
    job_id = f"{int(datetime.utcnow().timestamp())}"
    
    # Estimate duration (rough estimate: 50ms per target + overhead)
    num_targets = len(probe_request.target_ips) if probe_request.target_ips else 8
    estimated_duration = (num_targets * 50 + 1000) / 1000.0  # Convert to seconds
    
    # Initialize job tracking
    active_jobs[job_id] = {
        'status': 'queued',
        'created_at': datetime.utcnow().isoformat(),
        'probe_type': probe_request.probe_type,
        'timeout_ms': probe_request.timeout_ms,
        'retry_count': probe_request.retry_count
    }
    
    # Schedule background task
    background_tasks.add_task(run_probe_job, job_id, probe_request)
    
    logger.info(f"Probe job {job_id} queued")
    
    return ProbeJobResponse(
        job_id=job_id,
        status="queued",
        message=f"Probe job initiated. Use /jobs/{job_id} to check status.",
        timestamp=datetime.utcnow().isoformat(),
        estimated_duration_sec=estimated_duration
    )


@app.get("/location/{ip_address}", response_model=LocationData)
async def get_location(ip_address: str):
    """
    Get aggregated latency and inferred location for an IP address.
    
    Returns the most recent probe data and geographic information
    for the specified IP address.
    
    Args:
        ip_address: Target IP address to query
    
    Returns:
        Location and latency data for the IP
    
    Raises:
        404: If no data found for the IP address
    """
    logger.info(f"Location query for IP: {ip_address}")
    
    # Query location cache
    if ip_address in location_cache:
        return location_cache[ip_address]
    
    # IP not found in cache
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail={
            "error": "IP address not found",
            "ip": ip_address,
            "message": (
                f"No probe data available for {ip_address}. "
                "Trigger a probe job to collect data for this IP."
            )
        }
    )


@app.get("/jobs", response_class=JSONResponse)
async def list_jobs(
    limit: int = Query(default=10, ge=1, le=100, description="Number of jobs to return"),
    status_filter: Optional[str] = Query(default=None, description="Filter by status")
):
    """
    List recent probe jobs.
    
    Args:
        limit: Maximum number of jobs to return
        status_filter: Optional filter by job status
    
    Returns:
        List of job summaries
    """
    jobs = list(active_jobs.items())
    
    # Apply status filter if provided
    if status_filter:
        jobs = [(k, v) for k, v in jobs if v.get('status') == status_filter]
    
    # Sort by creation time (most recent first)
    jobs = sorted(jobs, key=lambda x: x[1].get('created_at', ''), reverse=True)
    
    # Limit results
    jobs = jobs[:limit]
    
    return {
        "total": len(jobs),
        "jobs": [
            {
                "job_id": job_id,
                **job_data
            }
            for job_id, job_data in jobs
        ]
    }


@app.get("/jobs/{job_id}", response_class=JSONResponse)
async def get_job_status(job_id: str):
    """
    Get status and details of a specific probe job.
    
    Args:
        job_id: Unique job identifier
    
    Returns:
        Job status and details
    
    Raises:
        404: If job ID not found
    """
    if job_id not in active_jobs:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job {job_id} not found"
        )
    
    job_data = active_jobs[job_id].copy()
    
    # Add results summary if available
    if job_id in job_results:
        results = job_results[job_id]
        job_data['results_summary'] = {
            'total_targets': len(results),
            'successful': sum(1 for r in results if r.success),
            'failed': sum(1 for r in results if not r.success),
            'avg_latency_ms': round(
                sum(r.latency_ms for r in results if r.success and r.latency_ms) / 
                max(1, sum(1 for r in results if r.success)),
                2
            ) if any(r.success for r in results) else None
        }
    
    return {
        "job_id": job_id,
        **job_data
    }


@app.delete("/jobs/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_job(job_id: str):
    """
    Delete a completed or failed job from tracking.
    
    Args:
        job_id: Unique job identifier
    
    Raises:
        404: If job ID not found
        400: If job is still running
    """
    if job_id not in active_jobs:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job {job_id} not found"
        )
    
    if active_jobs[job_id]['status'] == 'running':
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot delete a running job"
        )
    
    # Remove job data
    del active_jobs[job_id]
    if job_id in job_results:
        del job_results[job_id]
    
    logger.info(f"Job {job_id} deleted")


if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(
        "api:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.debug,
        log_level="info"
    )
