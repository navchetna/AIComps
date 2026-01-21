#!/bin/bash

# Quick Start Script for Knowledge Graph Framework

echo "==================================="
echo "Knowledge Graph Framework - Quick Start"
echo "==================================="
echo ""

# Check if Docker is installed
if ! command -v docker &> /dev/null; then
    echo "❌ Error: Docker is not installed"
    echo "Please install Docker: https://docs.docker.com/get-docker/"
    exit 1
fi

# Check if Docker Compose is installed
if ! command -v docker-compose &> /dev/null; then
    echo "❌ Error: Docker Compose is not installed"
    echo "Please install Docker Compose: https://docs.docker.com/compose/install/"
    exit 1
fi

# Check if .env file exists
if [ ! -f .env ]; then
    echo "📝 Creating .env file from template..."
    cp .env.example .env
    echo ""
    echo "⚠️  IMPORTANT: Please edit .env and add your GROQ_API_KEY"
    echo ""
    read -p "Press Enter after you've updated the .env file..."
fi

# Check if GROQ_API_KEY is set
source .env
if [ -z "$GROQ_API_KEY" ] || [ "$GROQ_API_KEY" = "your_groq_api_key" ]; then
    echo "⚠️  Warning: GROQ_API_KEY is not set in .env file"
    echo "The application may not work properly without a valid API key"
    echo ""
    read -p "Continue anyway? (y/N) " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        exit 1
    fi
fi

echo "🚀 Starting services with Docker Compose..."
echo ""

# Start services
docker-compose up -d

# Wait for services to be healthy
echo ""
echo "⏳ Waiting for services to start..."
sleep 5

# Check service status
echo ""
echo "📊 Service Status:"
docker-compose ps

echo ""
echo "✅ Knowledge Graph Framework is running!"
echo ""
echo "📚 Available endpoints:"
echo "  - API:          http://localhost:6000"
echo "  - API Docs:     http://localhost:6000/docs"
echo "  - Neo4j:        http://localhost:7474"
echo ""
echo "📖 Commands:"
echo "  - View logs:    docker-compose logs -f"
echo "  - Stop:         docker-compose down"
echo "  - Restart:      docker-compose restart"
echo ""
echo "💡 Try the example:"
echo "  python example_usage.py"
echo ""
