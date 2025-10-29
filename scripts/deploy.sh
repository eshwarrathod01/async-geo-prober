#!/bin/bash

# Deployment script for Async Geo Prober
# This script automates the deployment process for different environments

set -e  # Exit on error

# Color codes for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Configuration
PROJECT_NAME="async-geo-prober"
DOCKER_REGISTRY="your-registry.com"
VERSION=${VERSION:-"1.0.0"}
ENVIRONMENT=${ENVIRONMENT:-"development"}

echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}Async Geo Prober Deployment Script${NC}"
echo -e "${GREEN}========================================${NC}"
echo ""
echo "Project: $PROJECT_NAME"
echo "Version: $VERSION"
echo "Environment: $ENVIRONMENT"
echo ""

# Function to print status
print_status() {
    echo -e "${GREEN}[✓]${NC} $1"
}

print_error() {
    echo -e "${RED}[✗]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[!]${NC} $1"
}

# Check prerequisites
check_prerequisites() {
    print_status "Checking prerequisites..."
    
    if ! command -v docker &> /dev/null; then
        print_error "Docker is not installed"
        exit 1
    fi
    
    if ! command -v docker-compose &> /dev/null; then
        print_warning "Docker Compose is not installed (optional)"
    fi
    
    print_status "Prerequisites OK"
}

# Build Docker image
build_image() {
    print_status "Building Docker image..."
    
    docker build \
        --tag ${PROJECT_NAME}:${VERSION} \
        --tag ${PROJECT_NAME}:latest \
        --build-arg VERSION=${VERSION} \
        .
    
    print_status "Docker image built successfully"
}

# Run tests
run_tests() {
    print_status "Running tests..."
    
    docker run --rm \
        -v $(pwd)/tests:/app/tests \
        ${PROJECT_NAME}:${VERSION} \
        pytest tests/ -v
    
    print_status "Tests passed"
}

# Push to registry
push_image() {
    if [ "$ENVIRONMENT" != "development" ]; then
        print_status "Pushing image to registry..."
        
        docker tag ${PROJECT_NAME}:${VERSION} ${DOCKER_REGISTRY}/${PROJECT_NAME}:${VERSION}
        docker push ${DOCKER_REGISTRY}/${PROJECT_NAME}:${VERSION}
        
        print_status "Image pushed to registry"
    else
        print_warning "Skipping push in development environment"
    fi
}

# Deploy with Docker Compose
deploy_compose() {
    print_status "Deploying with Docker Compose..."
    
    docker-compose down
    docker-compose up -d
    
    print_status "Deployment complete"
}

# Health check
health_check() {
    print_status "Performing health check..."
    
    sleep 5  # Wait for service to start
    
    if curl -f http://localhost:8000/health > /dev/null 2>&1; then
        print_status "Service is healthy"
    else
        print_error "Health check failed"
        exit 1
    fi
}

# Main deployment flow
main() {
    check_prerequisites
    build_image
    
    if [ "$ENVIRONMENT" != "production" ]; then
        run_tests
    fi
    
    push_image
    deploy_compose
    health_check
    
    echo ""
    echo -e "${GREEN}========================================${NC}"
    echo -e "${GREEN}Deployment Complete!${NC}"
    echo -e "${GREEN}========================================${NC}"
    echo ""
    echo "API URL: http://localhost:8000"
    echo "API Docs: http://localhost:8000/docs"
    echo ""
    echo "To view logs: docker-compose logs -f api"
    echo "To stop: docker-compose down"
}

# Run main function
main
