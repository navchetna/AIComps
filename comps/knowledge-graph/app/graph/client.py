"""Neo4j Graph Database Client"""
import os
from neo4j import GraphDatabase
from typing import Dict, List, Optional
from dotenv import load_dotenv
import logging

load_dotenv()

logger = logging.getLogger(__name__)


class Neo4jClient:
    """Client for Neo4j graph database operations"""
    
    def __init__(self):
        self.uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
        self.username = os.getenv("NEO4J_USERNAME", "neo4j")
        self.password = os.getenv("NEO4J_PASSWORD", "password")
        # print('password:', self.password)
        
        logger.info(f"Connecting to Neo4j at: {self.uri}")
        logger.info(f"Using username: {self.username}")
        
        try:
            self.driver = GraphDatabase.driver(self.uri, auth=(self.username, self.password))
            # Test connection
            with self.driver.session() as session:
                session.run("RETURN 1")
            logger.info("Successfully connected to Neo4j")
        except Exception as e:
            logger.error(f"Failed to connect to Neo4j: {str(e)}")
            raise
    
    def close(self):
        """Close the driver connection"""
        if self.driver:
            self.driver.close()
    
    def create_document_node(self, document_id: str, version: str, doc_type: str, text: str) -> str:
        """Create or update a Document node"""
        query = """
        MERGE (d:Document {id: $document_id})
        SET d.version = $version,
            d.type = $doc_type,
            d.text = $text
        RETURN d.id as id
        """
        with self.driver.session() as session:
            result = session.run(query, document_id=document_id, version=version, 
                               doc_type=doc_type, text=text)
            record = result.single()
            return record["id"] if record else document_id
    
    def create_base_station_type_node(self, name: str) -> str:
        """Create or update a BaseStationType node"""
        query = """
        MERGE (bs:BaseStationType {id: $name})
        SET bs.name = $name
        RETURN bs.id as id
        """
        with self.driver.session() as session:
            result = session.run(query, name=name)
            record = result.single()
            return record["id"] if record else name
    
    def create_standard_node(self, name: str) -> str:
        """Create or update a Standard node"""
        query = """
        MERGE (s:Standard {id: $name})
        SET s.name = $name
        RETURN s.id as id
        """
        with self.driver.session() as session:
            result = session.run(query, name=name)
            record = result.single()
            return record["id"] if record else name
    
    def create_test_type_node(self, name: str) -> str:
        """Create or update a TestType node"""
        query = """
        MERGE (t:TestType {id: $name})
        SET t.name = $name
        RETURN t.id as id
        """
        with self.driver.session() as session:
            result = session.run(query, name=name)
            record = result.single()
            return record["id"] if record else name
    
    def create_entity_node(self, name: str) -> str:
        """Create or update a generic Entity node"""
        query = """
        MERGE (e:Entity {id: $name})
        SET e.name = $name
        RETURN e.id as id
        """
        with self.driver.session() as session:
            result = session.run(query, name=name)
            record = result.single()
            return record["id"] if record else name
    
    def create_category_node(self, name: str) -> str:
        """Create or update a Category node"""
        query = """
        MERGE (c:Category {id: $name})
        SET c.name = $name
        RETURN c.id as id
        """
        with self.driver.session() as session:
            result = session.run(query, name=name)
            record = result.single()
            return record["id"] if record else name
    
    def create_tag_node(self, name: str) -> str:
        """Create or update a Tag node"""
        query = """
        MERGE (t:Tag {id: $name})
        SET t.name = $name
        RETURN t.id as id
        """
        with self.driver.session() as session:
            result = session.run(query, name=name)
            record = result.single()
            return record["id"] if record else name
    
    def create_relationship(self, source_id: str, target_id: str, rel_type: str):
        """Create a relationship between two nodes by their IDs"""
        query = f"""
        MATCH (s {{id: $source_id}})
        MATCH (t {{id: $target_id}})
        MERGE (s)-[r:{rel_type}]->(t)
        RETURN r
        """
        with self.driver.session() as session:
            result = session.run(query, source_id=source_id, target_id=target_id)
            return result.single()
    
    def create_version_relationship(self, new_doc_id: str, old_doc_id: str):
        """Create a VERSION_OF relationship between documents"""
        query = """
        MATCH (new:Document {id: $new_id})
        MATCH (old:Document {id: $old_id})
        MERGE (new)-[:VERSION_OF]->(old)
        """
        with self.driver.session() as session:
            session.run(query, new_id=new_doc_id, old_id=old_doc_id)
    
    def find_documents_by_base_station_type(self, bs_type: str, limit: int = 5) -> List[Dict]:
        """Find documents that apply to a specific base station type"""
        query = """
        MATCH (d:Document)-[:APPLIES_TO]->(bs:BaseStationType)
        WHERE bs.name = $bs_type
        RETURN d.id as document_id, d.version as version, d.type as type
        ORDER BY d.version DESC
        LIMIT $limit
        """
        with self.driver.session() as session:
            result = session.run(query, bs_type=bs_type, limit=limit)
            return [dict(record) for record in result]
    
    def find_documents_by_standard(self, standard: str, limit: int = 5) -> List[Dict]:
        """Find documents that reference a specific standard"""
        query = """
        MATCH (d:Document)-[:REFERENCES]->(s:Standard)
        WHERE s.name = $standard
        RETURN d.id as document_id, d.version as version, d.type as type
        ORDER BY d.version DESC
        LIMIT $limit
        """
        with self.driver.session() as session:
            result = session.run(query, standard=standard, limit=limit)
            return [dict(record) for record in result]
    
    def find_documents_by_test_type(self, test_type: str, limit: int = 5) -> List[Dict]:
        """Find documents that cover a specific test type"""
        query = """
        MATCH (d:Document)-[:COVERS_TEST]->(t:TestType)
        WHERE t.name = $test_type
        RETURN d.id as document_id, d.version as version, d.type as type
        ORDER BY d.version DESC
        LIMIT $limit
        """
        with self.driver.session() as session:
            result = session.run(query, test_type=test_type, limit=limit)
            return [dict(record) for record in result]
    
    def find_documents_by_entity(self, entity: str, limit: int = 5) -> List[Dict]:
        """Find documents that relate to a specific entity"""
        query = """
        MATCH (d:Document)-[:RELATES_TO]->(e:Entity)
        WHERE e.name = $entity
        RETURN d.id as document_id, d.version as version, d.type as type
        ORDER BY d.version DESC
        LIMIT $limit
        """
        with self.driver.session() as session:
            result = session.run(query, entity=entity, limit=limit)
            return [dict(record) for record in result]
    
    def find_documents_by_category(self, category: str, limit: int = 5) -> List[Dict]:
        """Find documents that belong to a specific category"""
        query = """
        MATCH (d:Document)-[:BELONGS_TO]->(c:Category)
        WHERE c.name = $category
        RETURN d.id as document_id, d.version as version, d.type as type
        ORDER BY d.version DESC
        LIMIT $limit
        """
        with self.driver.session() as session:
            result = session.run(query, category=category, limit=limit)
            return [dict(record) for record in result]
    
    def find_documents_by_tag(self, tag: str, limit: int = 5) -> List[Dict]:
        """Find documents that have a specific tag"""
        query = """
        MATCH (d:Document)-[:TAGGED_WITH]->(t:Tag)
        WHERE t.name = $tag
        RETURN d.id as document_id, d.version as version, d.type as type
        ORDER BY d.version DESC
        LIMIT $limit
        """
        with self.driver.session() as session:
            result = session.run(query, tag=tag, limit=limit)
            return [dict(record) for record in result]
    
    def get_latest_document_versions(self, document_ids: List[str]) -> List[str]:
        """Get the latest versions of documents"""
        query = """
        UNWIND $doc_ids as doc_id
        MATCH (d:Document {id: doc_id})
        OPTIONAL MATCH (newer:Document)-[:VERSION_OF*]->(d)
        WITH d, newer
        WHERE newer IS NULL OR NOT EXISTS((newer)<-[:VERSION_OF]-())
        RETURN COALESCE(newer.id, d.id) as latest_id
        """
        with self.driver.session() as session:
            result = session.run(query, doc_ids=document_ids)
            return [record["latest_id"] for record in result]
    
    def get_subgraph(self, depth: int = 2) -> Dict:
        """Get a subgraph for visualization"""
        query = f"""
        MATCH path = (n)-[r*1..{depth}]-(m)
        WITH nodes(path) as path_nodes, relationships(path) as path_rels
        LIMIT 100
        UNWIND path_nodes as node
        UNWIND path_rels as rel
        RETURN COLLECT(DISTINCT {{id: id(node), labels: labels(node), properties: properties(node)}}) as nodes,
               COLLECT(DISTINCT {{source: id(startNode(rel)), target: id(endNode(rel)), type: type(rel)}}) as relationships
        """
        with self.driver.session() as session:
            result = session.run(query)
            record = result.single()
            if record:
                return {
                    "nodes": record["nodes"],
                    "relationships": record["relationships"]
                }
            return {"nodes": [], "relationships": []}
    
    def get_statistics(self) -> Dict:
        """Get graph statistics"""
        query = """
        MATCH (d:Document) WITH count(d) as docs
        MATCH (bs:BaseStationType) WITH docs, count(bs) as bs_types
        MATCH (s:Standard) WITH docs, bs_types, count(s) as standards
        MATCH (t:TestType) WITH docs, bs_types, standards, count(t) as tests
        MATCH ()-[r]->() WITH docs, bs_types, standards, tests, count(r) as rels
        RETURN docs, bs_types, standards, tests, rels
        """
        with self.driver.session() as session:
            result = session.run(query)
            record = result.single()
            return dict(record) if record else {}

