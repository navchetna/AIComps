# Knowledge Graph Framework

Docker deployment files for the Knowledge Graph Framework.

## Quick Start with Docker

### Prerequisites
- Docker
- Docker Compose
- Groq API Key

### Running with Docker Compose

1. **Set up environment variables**
   ```bash
   cp .env.example .env
   # Edit .env and add your GROQ_API_KEY
   ```

2. **Start all services**
   ```bash
   docker-compose up -d
   ```

3. **Check service health**
   ```bash
   docker-compose ps
   docker-compose logs -f app
   ```

4. **Access the API**
   - API: http://localhost:6000
   - API Docs: http://localhost:6000/docs
   - Neo4j Browser: http://localhost:7474

### Environment Variables

Create a `.env` file with:

```env
# Neo4j Configuration
NEO4J_URI=bolt://neo4j:7687  # Use service name in Docker
NEO4J_USERNAME=neo4j
NEO4J_PASSWORD=your_secure_password

# Groq API Configuration
GROQ_API_KEY=your_groq_api_key
GROQ_MODEL=mixtral-8x7b-32768
```

### Docker Commands

```bash
# Start services
docker-compose up -d

# View logs
docker-compose logs -f

# Stop services
docker-compose down

# Rebuild and restart
docker-compose up -d --build

# Remove all data (including Neo4j database)
docker-compose down -v
```

### Building Individual Images

```bash
# Build the API image
docker build -t knowledge-graph-api .

# Run standalone (Neo4j must be running separately)
docker run -p 6000:6000 \
  -e NEO4J_URI=bolt://host.docker.internal:7687 \
  -e NEO4J_USERNAME=neo4j \
  -e NEO4J_PASSWORD=password \
  -e GROQ_API_KEY=your_key \
  knowledge-graph-api
```

## Services

### Neo4j Database
- **Ports**: 7474 (HTTP), 7687 (Bolt)
- **Username**: Set via `NEO4J_USERNAME` (default: neo4j)
- **Password**: Set via `NEO4J_PASSWORD`
- **Data persistence**: Stored in Docker volume `neo4j_data`

### Knowledge Graph API
- **Port**: 6000
- **Health check**: http://localhost:6000/health
- **API documentation**: http://localhost:6000/docs

## Troubleshooting

### Cannot connect to Neo4j
- Wait for Neo4j to fully start (check logs: `docker-compose logs neo4j`)
- Verify Neo4j health: `docker-compose ps`

### Port conflicts
Edit `docker-compose.yml` to change port mappings:
```yaml
ports:
  - "6001:6000"  # Change host port
```

### View application logs
```bash
docker-compose logs -f app
```

### Reset database
```bash
docker-compose down -v
docker-compose up -d
```
