"""Cypher queries for Neo4j operations"""

# Create document with relationships
CREATE_DOCUMENT_WITH_RELATIONSHIPS = """
MERGE (d:Document {id: $document_id})
SET d.version = $version, d.type = $type, d.text = $text
RETURN d
"""

# Find documents by entity
FIND_BY_BASE_STATION = """
MATCH (d:Document)-[:APPLIES_TO]->(bs:BaseStationType {name: $entity})
RETURN DISTINCT d.id as document_id, d.version as version
ORDER BY d.version DESC
LIMIT $limit
"""

FIND_BY_STANDARD = """
MATCH (d:Document)-[:REFERENCES]->(s:Standard {name: $entity})
RETURN DISTINCT d.id as document_id, d.version as version
ORDER BY d.version DESC
LIMIT $limit
"""

FIND_BY_TEST_TYPE = """
MATCH (d:Document)-[:COVERS_TEST]->(t:TestType {name: $entity})
RETURN DISTINCT d.id as document_id, d.version as version
ORDER BY d.version DESC
LIMIT $limit
"""

# Get latest versions
GET_LATEST_VERSIONS = """
UNWIND $doc_ids as doc_id
MATCH (d:Document {id: doc_id})
OPTIONAL MATCH (newer:Document)-[:VERSION_OF*]->(d)
WHERE NOT EXISTS((newer)<-[:VERSION_OF]-())
RETURN COALESCE(newer.id, d.id) as latest_id
"""

# Graph exploration
EXPLORE_GRAPH = """
MATCH (n)
OPTIONAL MATCH (n)-[r]->(m)
RETURN n, r, m
LIMIT $limit
"""
