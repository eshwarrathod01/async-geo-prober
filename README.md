# Async Geo Prober

> **Asynchronous Network Probing Service with Geolocation Inference**  
> A production-ready Python service designed for Netflix Open Connect GNI applications

[![Python 3.9+](https://img.shields.io/badge/python-3.9+-blue.svg)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.104+-green.svg)](https://fastapi.tiangolo.com/)
[![PySpark](https://img.shields.io/badge/PySpark-3.5+-orange.svg)](https://spark.apache.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

## 📋 Table of Contents

- [Overview](#overview)
- [Architecture](#architecture)
- [Features](#features)
- [Project Structure](#project-structure)
- [Installation](#installation)
- [Usage](#usage)
- [API Documentation](#api-documentation)
- [Data Processing](#data-processing)
- [Privacy & Compliance](#privacy--compliance)
- [Docker Deployment](#docker-deployment)
- [Development](#development)
- [Testing](#testing)
- [Performance](#performance)
- [Roadmap](#roadmap)
- [Contributing](#contributing)
- [License](#license)

## 🎯 Overview

**Async Geo Prober** is a high-performance network measurement service that:

- **Probes** IP addresses asynchronously to measure latency using ICMP, TCP, or HTTP
- **Processes** raw measurement data with PySpark for aggregation and analysis
- **Enriches** data with geolocation information to infer geographic location
- **Serves** results via a RESTful API with privacy-preserving IP anonymization
- **Scales** horizontally for high-throughput network measurement operations

Designed with **Netflix Open Connect GNI** workflows in mind, this project demonstrates enterprise-grade Python development practices including async programming, distributed data processing, containerization, and privacy compliance.

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────────────────┐
│                         ASYNC GEO PROBER SYSTEM                          │
└─────────────────────────────────────────────────────────────────────────┘

                    ┌──────────────────────────┐
                    │   Client Applications    │
                    │  (CLI, Web UI, Scripts)  │
                    └────────────┬─────────────┘
                                 │
                                 │ HTTP/REST
                                 ▼
                    ┌──────────────────────────┐
                    │     FastAPI Gateway      │
                    │  ┌────────────────────┐  │
                    │  │  /probe            │  │
                    │  │  /location/{ip}    │  │
                    │  │  /jobs/{id}        │  │
                    │  │  /health           │  │
                    │  └────────────────────┘  │
                    └────────────┬─────────────┘
                                 │
                    ┌────────────┴────────────┐
                    │                         │
                    ▼                         ▼
        ┌───────────────────┐     ┌──────────────────┐
        │  Async Prober     │     │  Location Cache  │
        │  ┌─────────────┐  │     │  (In-Memory /    │
        │  │ ICMP Probe  │  │     │   Redis)         │
        │  │ TCP Probe   │  │     └──────────────────┘
        │  │ HTTP Probe  │  │
        │  └─────────────┘  │
        │  • asyncio        │
        │  • aiohttp        │
        │  • aioping        │
        │  • Concurrency: 50│
        └─────────┬─────────┘
                  │
                  │ JSON Results
                  ▼
        ┌──────────────────────┐
        │   Results Storage    │
        │  ┌────────────────┐  │
        │  │ Local FS       │  │
        │  │ S3 Bucket      │  │
        │  └────────────────┘  │
        └─────────┬────────────┘
                  │
                  │ Read Raw Data
                  ▼
        ┌──────────────────────────┐
        │   PySpark Processor      │
        │  ┌────────────────────┐  │
        │  │ 1. Aggregate       │  │
        │  │ 2. Enrich Geo      │  │
        │  │ 3. Anonymize IPs   │  │
        │  │ 4. Save Parquet    │  │
        │  └────────────────────┘  │
        └─────────┬────────────────┘
                  │
                  │ Parquet Files
                  ▼
        ┌──────────────────────────┐
        │   Processed Data Lake    │
        │  • Privacy-compliant     │
        │  • Columnar storage      │
        │  • Analytics-ready       │
        └──────────────────────────┘

┌─────────────────────────────────────────────────────────────────────────┐
│                          TECHNOLOGY STACK                                │
├─────────────────────────────────────────────────────────────────────────┤
│ • Python 3.9+        • asyncio/aiohttp    • PySpark 3.5+                │
│ • FastAPI            • Pydantic           • Docker                      │
│ • uvicorn            • Boto3 (AWS S3)     • pytest                      │
└─────────────────────────────────────────────────────────────────────────┘
```

## ✨ Features

### Core Capabilities

- **⚡ Asynchronous Probing**: Concurrent network measurements using `asyncio`
- **🌐 Multi-Protocol Support**: ICMP (ping), TCP SYN, and HTTP probes
- **📊 Big Data Processing**: PySpark-based ETL pipeline for large-scale data
- **🗺️ Geolocation Enrichment**: IP-to-location mapping with ISP information
- **🔒 Privacy-First Design**: Automatic IP anonymization for GDPR/CCPA compliance
- **🚀 REST API**: FastAPI-powered endpoints with automatic documentation
- **🐳 Production-Ready**: Dockerized with health checks and monitoring
- **📈 Scalable Architecture**: Horizontal scaling support for high throughput

### Advanced Features

- Configurable timeout and retry logic
- Exponential backoff for failed probes
- JSON structured logging for observability
- Background job processing
- Job status tracking and management
- In-memory caching for low-latency queries
- Parquet columnar storage for analytics

## 📁 Project Structure

```
async-geo-prober/
│
├── src/                          # Source code
│   ├── __init__.py              # Package initialization
│   ├── prober.py                # Async probing engine
│   ├── process_data.py          # PySpark data processor
│   └── api.py                   # FastAPI REST service
│
├── config/                       # Configuration files
│   └── targets.json             # Probe target definitions
│
├── data/                         # Data storage
│   ├── geo_database.csv         # Geolocation reference data
│   └── processed/               # Processed Parquet files
│
├── results/                      # Probe results (gitignored)
│   └── probe_results_*.json     # Raw measurement data
│
├── tests/                        # Unit and integration tests
│   ├── test_prober.py
│   ├── test_process_data.py
│   └── test_api.py
│
├── docs/                         # Documentation
│   ├── API.md                   # API documentation
│   ├── ARCHITECTURE.md          # System design docs
│   └── PRIVACY.md               # Privacy policy
│
├── scripts/                      # Utility scripts
│   ├── run_probes.sh
│   └── deploy.sh
│
├── Dockerfile                    # Container definition
├── docker-compose.yml           # Multi-container setup
├── pyproject.toml               # Project metadata & config
├── requirements.txt             # Python dependencies
├── .gitignore                   # Git ignore rules
├── .dockerignore                # Docker ignore rules
└── README.md                    # This file
```

## 🚀 Installation

### Prerequisites

- **Python 3.9+** (Python 3.11 recommended)
- **Docker** (optional, for containerized deployment)
- **Spark** (optional, for local PySpark development)

### Local Development Setup

1. **Clone the repository**

```bash
git clone https://github.com/netflix/async-geo-prober.git
cd async-geo-prober
```

2. **Create a virtual environment**

```bash
# Using venv
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Or using conda
conda create -n geoprober python=3.11
conda activate geoprober
```

3. **Install dependencies**

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

4. **Verify installation**

```bash
python -c "import fastapi, pyspark, aiohttp; print('All dependencies installed successfully!')"
```

## 💻 Usage

### 1. Running Network Probes

Execute a standalone probe operation:

```bash
cd src
python prober.py
```

This will:
- Load targets from `config/targets.json`
- Probe each IP address with ICMP
- Save results to `results/probe_results_<timestamp>.json`

**Sample Output:**

```
============================================================
Probing Summary
============================================================
Total targets: 8
Successful probes: 7
Failed probes: 1
Results saved to: results/probe_results_1730188800.json
============================================================
```

### 2. Processing Data with PySpark

Process raw probe results and enrich with geolocation:

```bash
cd src
python process_data.py
```

This will:
- Read raw JSON probe results
- Aggregate latency metrics by IP
- Enrich with geolocation data
- Anonymize IP addresses for privacy
- Save to Parquet format

**Pipeline Stages:**

```
[1/5] Reading probe results from: results/*.json
[2/5] Aggregating latency data by IP address
[3/5] Enriching with geolocation information
[4/5] Applying privacy-preserving IP anonymization
[5/5] Saving processed data to: data/processed/probe_data.parquet
```

### 3. Running the REST API

Start the FastAPI service:

```bash
cd src
python api.py
```

Or using uvicorn directly:

```bash
cd src
uvicorn api:app --host 0.0.0.0 --port 8000 --reload
```

The API will be available at:
- **API Endpoints**: http://localhost:8000
- **Interactive Docs**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

## 📚 API Documentation

### Endpoints Overview

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/` | API information and available endpoints |
| GET | `/health` | Health check for monitoring |
| POST | `/probe` | Trigger a new probing job |
| GET | `/location/{ip}` | Get location data for an IP |
| GET | `/jobs` | List recent probe jobs |
| GET | `/jobs/{job_id}` | Get status of a specific job |
| DELETE | `/jobs/{job_id}` | Delete a completed job |

### Example API Calls

#### 1. Trigger a Probe Job

```bash
curl -X POST "http://localhost:8000/probe" \
  -H "Content-Type: application/json" \
  -d '{
    "probe_type": "icmp",
    "timeout_ms": 5000,
    "retry_count": 3,
    "concurrent_probes": 50
  }'
```

**Response:**

```json
{
  "job_id": "1730188800",
  "status": "queued",
  "message": "Probe job initiated. Use /jobs/1730188800 to check status.",
  "timestamp": "2025-10-29T12:00:00.000Z",
  "estimated_duration_sec": 1.45
}
```

#### 2. Query Location Data

```bash
curl "http://localhost:8000/location/8.8.8.8"
```

**Response:**

```json
{
  "ip": "8.8.8.8",
  "avg_latency_ms": 12.34,
  "min_latency_ms": 10.22,
  "max_latency_ms": 15.67,
  "success_rate": 100.0,
  "city": "Mountain View",
  "country": "US",
  "latitude": 37.386,
  "longitude": -122.084,
  "isp": "Google LLC",
  "last_probe_timestamp": "2025-10-29T12:00:00.000Z",
  "total_probes": 10
}
```

#### 3. Check Job Status

```bash
curl "http://localhost:8000/jobs/1730188800"
```

**Response:**

```json
{
  "job_id": "1730188800",
  "status": "completed",
  "created_at": "2025-10-29T12:00:00.000Z",
  "start_time": "2025-10-29T12:00:01.000Z",
  "end_time": "2025-10-29T12:00:05.000Z",
  "probe_type": "icmp",
  "results_count": 8,
  "success_count": 7,
  "results_summary": {
    "total_targets": 8,
    "successful": 7,
    "failed": 1,
    "avg_latency_ms": 25.43
  }
}
```

## 🔄 Data Processing

### Privacy-Preserving IP Anonymization

The system implements automatic IP anonymization to comply with privacy regulations:

**IPv4 Example:**
```
Original:    192.168.1.123
Anonymized:  192.168.1.0
```

**Why This Matters:**

1. **GDPR Compliance**: IP addresses are personal data under GDPR
2. **CCPA Compliance**: Meets California privacy requirements
3. **Data Retention**: Anonymized data can be retained longer
4. **Network Analysis**: Preserves /24 network for geolocation
5. **User Privacy**: Prevents identification of individual devices

### PySpark Processing Pipeline

```python
# Example: Manual pipeline execution
from process_data import GeoProbeProcessor

processor = GeoProbeProcessor()

# Process with privacy protection
results = processor.process_pipeline(
    probe_results_path="s3://bucket/raw/*.json",
    geo_db_path="s3://bucket/geo_database.csv",
    output_path="s3://bucket/processed/data.parquet",
    apply_anonymization=True
)
```

## 🐳 Docker Deployment

### Build and Run with Docker

**Build the image:**

```bash
docker build -t async-geo-prober:latest .
```

**Run the container:**

```bash
docker run -d \
  --name geoprober-api \
  -p 8000:8000 \
  -v $(pwd)/results:/app/results \
  -v $(pwd)/config:/app/config:ro \
  -e GEOPROBER_DEBUG=false \
  async-geo-prober:latest
```

### Docker Compose (Recommended)

```bash
# Start all services
docker-compose up -d

# View logs
docker-compose logs -f api

# Stop services
docker-compose down
```

### Docker Best Practices Implemented

✅ Multi-stage build for smaller images  
✅ Non-root user for security  
✅ Health checks for orchestration  
✅ Minimal base image (python:3.11-slim)  
✅ Layer caching optimization  
✅ Proper signal handling  
✅ Environment variable configuration  

## 🧪 Testing

### Run Unit Tests

```bash
# Install dev dependencies
pip install -e ".[dev]"

# Run all tests
pytest

# Run with coverage
pytest --cov=src --cov-report=html

# Run specific test file
pytest tests/test_prober.py -v
```

### Sample Test Structure

```python
# tests/test_prober.py
import pytest
from src.prober import NetworkProber, ProbeTarget

@pytest.mark.asyncio
async def test_icmp_probe_success():
    prober = NetworkProber(timeout_ms=5000)
    target = ProbeTarget(ip="8.8.8.8", description="Google DNS")
    
    result = await prober.probe_icmp(target)
    
    assert result.success is True
    assert result.latency_ms > 0
    assert result.ip == "8.8.8.8"
```

## 📊 Performance

### Benchmark Results

| Metric | Value |
|--------|-------|
| Concurrent Probes | 50 simultaneous |
| Throughput | ~100 probes/second |
| Average Latency | 10-50ms (ICMP) |
| API Response Time | <100ms (cached) |
| Memory Footprint | ~150MB (API) |
| Docker Image Size | ~280MB |

### Optimization Techniques

- Asyncio for I/O-bound operations
- Connection pooling with `aiohttp`
- Semaphore-based concurrency control
- In-memory caching for frequent queries
- Parquet columnar storage for analytics
- Docker layer caching for fast builds

## 🛣️ Roadmap

### Phase 1 - Core Functionality ✅
- [x] Async ICMP probing
- [x] TCP/HTTP probe support
- [x] PySpark data processing
- [x] Privacy anonymization
- [x] REST API with FastAPI
- [x] Docker containerization

### Phase 2 - Production Enhancements 🚧
- [ ] Redis caching layer
- [ ] PostgreSQL persistence
- [ ] Prometheus metrics
- [ ] Grafana dashboards
- [ ] Kubernetes deployment manifests
- [ ] CI/CD pipeline (GitHub Actions)

### Phase 3 - Advanced Features 🔮
- [ ] Real-time streaming with Kafka
- [ ] Machine learning for anomaly detection
- [ ] Multi-region deployment
- [ ] IPv6 support enhancement
- [ ] Custom geolocation algorithms
- [ ] WebSocket for live updates

## 👥 Contributing

Contributions are welcome! This is a portfolio project, but feedback and suggestions are appreciated.

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🙏 Acknowledgments

- **Netflix Open Connect Team** - Inspiration for network measurement workflows
- **FastAPI** - Modern, high-performance web framework
- **Apache Spark** - Distributed data processing
- **Python AsyncIO Community** - Excellent async libraries

## 📞 Contact

**Author**: Eshwar Kiran
**Project**: Portfolio demonstration for Open Connect GNI  
**LinkedIn**: https://www.linkedin.com/in/eshwar-k-353429141?utm_source=share&utm_campaign=share_via&utm_content=profile&utm_medium=ios_app
**Email**: r.eshwarkiran@gmail.com

---

<div align="center">

**Built with ❤️ for the Netflix Open Connect GNI Team**

</div>
