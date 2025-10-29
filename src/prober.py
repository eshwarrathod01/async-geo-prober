"""
Asynchronous network probing service for latency measurement.

This module provides an async probing service that measures network latency
to a list of target IP addresses using ICMP echo requests (ping) and TCP SYN probes.
Implements concurrent probing with configurable timeouts and retry logic.
"""

import asyncio
import json
import logging
import time
from dataclasses import dataclass, asdict
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Optional, Any
from enum import Enum

import aioping
import aiohttp
from pythonjsonlogger import jsonlogger


# Configure JSON logging for production observability
logger = logging.getLogger(__name__)
logHandler = logging.StreamHandler()
formatter = jsonlogger.JsonFormatter(
    '%(timestamp)s %(level)s %(name)s %(message)s %(latency_ms)s %(ip)s'
)
logHandler.setFormatter(formatter)
logger.addHandler(logHandler)
logger.setLevel(logging.INFO)


class ProbeType(Enum):
    """Types of network probes supported."""
    ICMP = "icmp"
    TCP_SYN = "tcp_syn"
    HTTP = "http"


@dataclass
class ProbeTarget:
    """Represents a network probe target."""
    ip: str
    description: str = ""
    region: str = ""
    port: int = 80  # Default port for TCP/HTTP probes


@dataclass
class ProbeResult:
    """Represents the result of a network probe."""
    ip: str
    probe_type: str
    latency_ms: Optional[float]
    success: bool
    timestamp: str
    error: Optional[str] = None
    retry_count: int = 0
    region: str = ""
    description: str = ""

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return asdict(self)


class NetworkProber:
    """
    Asynchronous network probing service for latency measurement.
    
    Uses asyncio to concurrently probe multiple IP addresses with
    configurable timeout and retry settings. Supports ICMP, TCP, and HTTP probes.
    """

    def __init__(
        self,
        timeout_ms: int = 5000,
        retry_count: int = 3,
        concurrent_probes: int = 50,
        probe_type: ProbeType = ProbeType.ICMP
    ):
        """
        Initialize the network prober.

        Args:
            timeout_ms: Probe timeout in milliseconds
            retry_count: Number of retry attempts for failed probes
            concurrent_probes: Maximum number of concurrent probe operations
            probe_type: Type of probe to use (ICMP, TCP_SYN, HTTP)
        """
        self.timeout_ms = timeout_ms
        self.timeout_sec = timeout_ms / 1000.0
        self.retry_count = retry_count
        self.concurrent_probes = concurrent_probes
        self.probe_type = probe_type
        self.semaphore = asyncio.Semaphore(concurrent_probes)
        self.results: List[ProbeResult] = []

    async def probe_icmp(self, target: ProbeTarget) -> ProbeResult:
        """
        Perform ICMP echo request (ping) to measure latency.

        Args:
            target: The probe target containing IP and metadata

        Returns:
            ProbeResult with latency measurement or error information
        """
        async with self.semaphore:
            retries = 0
            last_error = None

            while retries <= self.retry_count:
                try:
                    start_time = time.perf_counter()
                    
                    # Perform async ICMP ping
                    delay = await aioping.ping(
                        target.ip,
                        timeout=self.timeout_sec
                    ) * 1000  # Convert to milliseconds

                    end_time = time.perf_counter()
                    latency_ms = (end_time - start_time) * 1000

                    result = ProbeResult(
                        ip=target.ip,
                        probe_type=ProbeType.ICMP.value,
                        latency_ms=round(latency_ms, 2),
                        success=True,
                        timestamp=datetime.utcnow().isoformat(),
                        retry_count=retries,
                        region=target.region,
                        description=target.description
                    )

                    logger.info(
                        "ICMP probe successful",
                        extra={
                            "ip": target.ip,
                            "latency_ms": result.latency_ms,
                            "timestamp": result.timestamp
                        }
                    )

                    return result

                except (OSError, asyncio.TimeoutError) as e:
                    last_error = str(e)
                    retries += 1
                    
                    if retries <= self.retry_count:
                        # Exponential backoff for retries
                        await asyncio.sleep(0.5 * (2 ** retries))
                    
                    logger.warning(
                        f"ICMP probe attempt {retries} failed for {target.ip}: {last_error}"
                    )

            # All retries exhausted
            result = ProbeResult(
                ip=target.ip,
                probe_type=ProbeType.ICMP.value,
                latency_ms=None,
                success=False,
                timestamp=datetime.utcnow().isoformat(),
                error=f"Timeout or unreachable after {self.retry_count} retries: {last_error}",
                retry_count=retries - 1,
                region=target.region,
                description=target.description
            )

            logger.error(
                "ICMP probe failed",
                extra={
                    "ip": target.ip,
                    "error": result.error,
                    "timestamp": result.timestamp
                }
            )

            return result

    async def probe_tcp(self, target: ProbeTarget) -> ProbeResult:
        """
        Perform TCP connection probe to measure latency.

        Args:
            target: The probe target containing IP, port, and metadata

        Returns:
            ProbeResult with latency measurement or error information
        """
        async with self.semaphore:
            retries = 0
            last_error = None

            while retries <= self.retry_count:
                try:
                    start_time = time.perf_counter()
                    
                    # Attempt TCP connection
                    _, writer = await asyncio.wait_for(
                        asyncio.open_connection(target.ip, target.port),
                        timeout=self.timeout_sec
                    )
                    
                    end_time = time.perf_counter()
                    latency_ms = (end_time - start_time) * 1000

                    # Close the connection gracefully
                    writer.close()
                    await writer.wait_closed()

                    result = ProbeResult(
                        ip=target.ip,
                        probe_type=ProbeType.TCP_SYN.value,
                        latency_ms=round(latency_ms, 2),
                        success=True,
                        timestamp=datetime.utcnow().isoformat(),
                        retry_count=retries,
                        region=target.region,
                        description=target.description
                    )

                    logger.info(
                        "TCP probe successful",
                        extra={
                            "ip": target.ip,
                            "port": target.port,
                            "latency_ms": result.latency_ms,
                            "timestamp": result.timestamp
                        }
                    )

                    return result

                except (OSError, asyncio.TimeoutError, ConnectionRefusedError) as e:
                    last_error = str(e)
                    retries += 1
                    
                    if retries <= self.retry_count:
                        await asyncio.sleep(0.5 * (2 ** retries))
                    
                    logger.warning(
                        f"TCP probe attempt {retries} failed for {target.ip}:{target.port}: {last_error}"
                    )

            # All retries exhausted
            result = ProbeResult(
                ip=target.ip,
                probe_type=ProbeType.TCP_SYN.value,
                latency_ms=None,
                success=False,
                timestamp=datetime.utcnow().isoformat(),
                error=f"Connection failed after {self.retry_count} retries: {last_error}",
                retry_count=retries - 1,
                region=target.region,
                description=target.description
            )

            logger.error(
                "TCP probe failed",
                extra={
                    "ip": target.ip,
                    "port": target.port,
                    "error": result.error,
                    "timestamp": result.timestamp
                }
            )

            return result

    async def probe_http(self, target: ProbeTarget) -> ProbeResult:
        """
        Perform HTTP GET request to measure latency.

        Args:
            target: The probe target containing IP and metadata

        Returns:
            ProbeResult with latency measurement or error information
        """
        async with self.semaphore:
            timeout = aiohttp.ClientTimeout(total=self.timeout_sec)
            
            async with aiohttp.ClientSession(timeout=timeout) as session:
                retries = 0
                last_error = None

                while retries <= self.retry_count:
                    try:
                        start_time = time.perf_counter()
                        
                        async with session.get(f"http://{target.ip}") as response:
                            await response.read()  # Ensure full response is received
                            
                        end_time = time.perf_counter()
                        latency_ms = (end_time - start_time) * 1000

                        result = ProbeResult(
                            ip=target.ip,
                            probe_type=ProbeType.HTTP.value,
                            latency_ms=round(latency_ms, 2),
                            success=True,
                            timestamp=datetime.utcnow().isoformat(),
                            retry_count=retries,
                            region=target.region,
                            description=target.description
                        )

                        logger.info(
                            "HTTP probe successful",
                            extra={
                                "ip": target.ip,
                                "latency_ms": result.latency_ms,
                                "timestamp": result.timestamp
                            }
                        )

                        return result

                    except (aiohttp.ClientError, asyncio.TimeoutError) as e:
                        last_error = str(e)
                        retries += 1
                        
                        if retries <= self.retry_count:
                            await asyncio.sleep(0.5 * (2 ** retries))
                        
                        logger.warning(
                            f"HTTP probe attempt {retries} failed for {target.ip}: {last_error}"
                        )

                # All retries exhausted
                result = ProbeResult(
                    ip=target.ip,
                    probe_type=ProbeType.HTTP.value,
                    latency_ms=None,
                    success=False,
                    timestamp=datetime.utcnow().isoformat(),
                    error=f"HTTP request failed after {self.retry_count} retries: {last_error}",
                    retry_count=retries - 1,
                    region=target.region,
                    description=target.description
                )

                logger.error(
                    "HTTP probe failed",
                    extra={
                        "ip": target.ip,
                        "error": result.error,
                        "timestamp": result.timestamp
                    }
                )

                return result

    async def probe_target(self, target: ProbeTarget) -> ProbeResult:
        """
        Probe a single target based on configured probe type.

        Args:
            target: The probe target

        Returns:
            ProbeResult with measurement data
        """
        if self.probe_type == ProbeType.ICMP:
            return await self.probe_icmp(target)
        elif self.probe_type == ProbeType.TCP_SYN:
            return await self.probe_tcp(target)
        elif self.probe_type == ProbeType.HTTP:
            return await self.probe_http(target)
        else:
            raise ValueError(f"Unsupported probe type: {self.probe_type}")

    async def probe_all(self, targets: List[ProbeTarget]) -> List[ProbeResult]:
        """
        Probe all targets concurrently.

        Args:
            targets: List of probe targets

        Returns:
            List of probe results for all targets
        """
        logger.info(f"Starting probe of {len(targets)} targets")
        start_time = time.perf_counter()

        # Create concurrent tasks for all targets
        tasks = [self.probe_target(target) for target in targets]
        
        # Gather all results
        results = await asyncio.gather(*tasks, return_exceptions=True)

        # Filter out exceptions and convert to ProbeResult list
        self.results = [
            r for r in results 
            if isinstance(r, ProbeResult)
        ]

        end_time = time.perf_counter()
        duration = end_time - start_time

        successful_probes = sum(1 for r in self.results if r.success)
        logger.info(
            f"Completed probing {len(targets)} targets in {duration:.2f}s. "
            f"Success rate: {successful_probes}/{len(targets)}"
        )

        return self.results

    def save_results(self, output_path: Path) -> None:
        """
        Save probe results to a JSON file.

        Args:
            output_path: Path to save the results file
        """
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        results_dict = {
            "timestamp": datetime.utcnow().isoformat(),
            "total_probes": len(self.results),
            "successful_probes": sum(1 for r in self.results if r.success),
            "probe_type": self.probe_type.value,
            "results": [r.to_dict() for r in self.results]
        }

        with open(output_path, 'w') as f:
            json.dump(results_dict, f, indent=2)

        logger.info(f"Results saved to {output_path}")

    @staticmethod
    def load_targets(config_path: Path) -> List[ProbeTarget]:
        """
        Load probe targets from a JSON configuration file.

        Args:
            config_path: Path to the targets configuration file

        Returns:
            List of ProbeTarget objects
        """
        with open(config_path, 'r') as f:
            config = json.load(f)

        targets = [
            ProbeTarget(
                ip=t['ip'],
                description=t.get('description', ''),
                region=t.get('region', ''),
                port=t.get('port', 80)
            )
            for t in config['targets']
        ]

        logger.info(f"Loaded {len(targets)} targets from {config_path}")
        return targets


async def main() -> None:
    """Main entry point for the probing service."""
    # Load configuration
    config_path = Path(__file__).parent.parent / "config" / "targets.json"
    targets = NetworkProber.load_targets(config_path)

    # Initialize prober with configuration
    prober = NetworkProber(
        timeout_ms=5000,
        retry_count=3,
        concurrent_probes=50,
        probe_type=ProbeType.ICMP
    )

    # Execute probing
    results = await prober.probe_all(targets)

    # Save results
    output_path = Path(__file__).parent.parent / "results" / f"probe_results_{int(time.time())}.json"
    prober.save_results(output_path)

    # Print summary
    print(f"\n{'='*60}")
    print(f"Probing Summary")
    print(f"{'='*60}")
    print(f"Total targets: {len(targets)}")
    print(f"Successful probes: {sum(1 for r in results if r.success)}")
    print(f"Failed probes: {sum(1 for r in results if not r.success)}")
    print(f"Results saved to: {output_path}")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    asyncio.run(main())
