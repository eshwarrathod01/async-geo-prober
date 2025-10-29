# Quick Start Guide

Get up and running with Async Geo Prober in 5 minutes!

## 🚀 Quick Start (Local)

### 1. Install Dependencies

```bash
cd async-geo-prober
pip install -r requirements.txt
```

### 2. Run Your First Probe

```bash
cd src
python prober.py
```

This will probe the targets defined in `config/targets.json` and save results to the `results/` directory.

### 3. Start the API

```bash
cd src
python api.py
```

Visit http://localhost:8000/docs for the interactive API documentation.

### 4. Trigger a Probe via API

```bash
curl -X POST "http://localhost:8000/probe" \
  -H "Content-Type: application/json" \
  -d '{"probe_type": "icmp", "timeout_ms": 5000}'
```

### 5. Query Location Data

```bash
curl "http://localhost:8000/location/8.8.8.8"
```

## 🐳 Quick Start (Docker)

### Option 1: Docker Compose (Recommended)

```bash
# Start the service
docker-compose up -d

# View logs
docker-compose logs -f api

# Check health
curl http://localhost:8000/health
```

### Option 2: Docker CLI

```bash
# Build
docker build -t async-geo-prober .

# Run
docker run -d \
  -p 8000:8000 \
  -v $(pwd)/results:/app/results \
  --name geoprober \
  async-geo-prober
```

## 📊 Process Data with PySpark

```bash
cd src
python process_data.py
```

This will:
1. Read probe results from `results/`
2. Aggregate and enrich with geolocation
3. Anonymize IPs for privacy
4. Save to `data/processed/` as Parquet

## 🧪 Run Tests

```bash
# Install dev dependencies
pip install pytest pytest-asyncio httpx

# Run tests
pytest tests/ -v

# With coverage
pytest --cov=src --cov-report=html
```

## 🔧 Configuration

Edit `config/targets.json` to customize probe targets:

```json
{
  "targets": [
    {
      "ip": "8.8.8.8",
      "description": "Google DNS",
      "region": "us-west"
    }
  ],
  "probe_config": {
    "timeout_ms": 5000,
    "retry_count": 3,
    "concurrent_probes": 50
  }
}
```

## 📖 Next Steps

- Read the full [README.md](../README.md)
- Explore the [API Documentation](http://localhost:8000/docs)
- Review [Privacy Policy](PRIVACY.md)
- Check out the [Architecture Overview](../README.md#architecture)

## ❓ Common Issues

### ICMP Permission Error

On Linux, you may need to run with sudo or set capabilities:

```bash
sudo setcap cap_net_raw+ep $(which python)
```

### Port Already in Use

Change the port in `src/api.py` or set environment variable:

```bash
export GEOPROBER_PORT=8080
```

### Module Import Errors

Make sure you're in the correct directory:

```bash
cd async-geo-prober/src
python api.py
```

## 🎉 You're All Set!

Visit http://localhost:8000/docs to explore the API and start measuring network latency!
