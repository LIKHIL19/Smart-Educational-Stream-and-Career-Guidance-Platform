import pandas as pd
from neo4j import GraphDatabase
from pathlib import Path

# =========================
# CONFIG
# =========================

NEO4J_URI = "neo4j://127.0.0.1:7687"
NEO4J_USER = "neo4j"
NEO4J_PASSWORD = "12345678"

BASE = Path(r"C:\PROJECTS\MINOR PROJECT\career_guidence_code\career-kg\data\02_normalized")
NODES_DIR = BASE / "nodes"
EDGES_DIR = BASE / "edges"

# =========================
# CONNECT
# =========================

driver = GraphDatabase.driver(
    NEO4J_URI,
    auth=(NEO4J_USER, NEO4J_PASSWORD)
)

def run_query(query, params=None):
    with driver.session() as session:
        session.run(query, params or {})

# =========================
# CONSTRAINTS
# =========================

def create_constraints():
    print("Creating constraints...")
    queries = [
        "CREATE CONSTRAINT IF NOT EXISTS FOR (n:Stage) REQUIRE n.stage_id IS UNIQUE",
        "CREATE CONSTRAINT IF NOT EXISTS FOR (n:Stream) REQUIRE n.stream_id IS UNIQUE",
        "CREATE CONSTRAINT IF NOT EXISTS FOR (n:Career) REQUIRE n.career_id IS UNIQUE",
        "CREATE CONSTRAINT IF NOT EXISTS FOR (n:Exam) REQUIRE n.exam_id IS UNIQUE",
        "CREATE CONSTRAINT IF NOT EXISTS FOR (n:GovJob) REQUIRE n.job_id IS UNIQUE",
        "CREATE CONSTRAINT IF NOT EXISTS FOR (n:StreamGroup) REQUIRE n.group_id IS UNIQUE",
        "CREATE CONSTRAINT IF NOT EXISTS FOR (n:Subject) REQUIRE n.subject_name IS UNIQUE",
    ]
    for q in queries:
        run_query(q)

# =========================
# NODE LOADERS
# =========================

def load_stage_nodes():
    df = pd.read_csv(NODES_DIR / "nodes_stage.csv")
    query = """
    UNWIND $rows AS row
    MERGE (n:Stage {stage_id: row.stage_id})
    SET n += row
    """
    run_query(query, {"rows": df.to_dict("records")})

def load_stream_nodes():
    df = pd.read_csv(NODES_DIR / "nodes_stream.csv")
    query = """
    UNWIND $rows AS row
    MERGE (n:Stream {stream_id: row.stream_id})
    SET n += row
    """
    run_query(query, {"rows": df.to_dict("records")})

def load_stream_group_nodes():
    df = pd.read_csv(NODES_DIR / "nodes_stream_group.csv")
    query = """
    UNWIND $rows AS row
    MERGE (n:StreamGroup {group_id: row.group_id})
    SET n.group_name = row.group_name
    """
    run_query(query, {"rows": df.to_dict("records")})

def load_subject_nodes():
    df = pd.read_csv(NODES_DIR / "nodes_subject.csv")
    query = """
    UNWIND $rows AS row
    MERGE (n:Subject {subject_name: row.subject_name})
    """
    run_query(query, {"rows": df.to_dict("records")})

def load_career_nodes():
    df = pd.read_csv(NODES_DIR / "nodes_career.csv")
    query = """
    UNWIND $rows AS row
    MERGE (n:Career {career_id: row.career_id})
    SET n += row
    """
    run_query(query, {"rows": df.to_dict("records")})

def load_exam_nodes():
    df = pd.read_csv(NODES_DIR / "nodes_exam.csv")
    query = """
    UNWIND $rows AS row
    MERGE (n:Exam {exam_id: row.exam_id})
    SET n += row
    """
    run_query(query, {"rows": df.to_dict("records")})

def load_gov_job_nodes():
    df = pd.read_csv(NODES_DIR / "nodes_gov_job.csv")
    query = """
    UNWIND $rows AS row
    MERGE (n:GovJob {job_id: row.job_id})
    SET n += row
    """
    run_query(query, {"rows": df.to_dict("records")})

# =========================
# EDGE LOADERS
# =========================

def load_stage_stream_edges():
    df = pd.read_csv(EDGES_DIR / "edges_stage_has_stream.csv")
    query = """
    UNWIND $rows AS row
    MATCH (s:Stage {stage_id: row.from_stage_id})
    MATCH (st:Stream {stream_id: row.to_stream_id})
    MERGE (s)-[:HAS_STREAM]->(st)
    """
    run_query(query, {"rows": df.to_dict("records")})

def load_stream_group_edges():
    df = pd.read_csv(EDGES_DIR / "edges_stream_in_group.csv")
    query = """
    UNWIND $rows AS row
    MATCH (st:Stream {stream_id: row.from_stream_id})
    MATCH (g:StreamGroup {group_id: row.to_group_id})
    MERGE (st)-[:IN_GROUP]->(g)
    """
    run_query(query, {"rows": df.to_dict("records")})

def load_career_group_edges():
    df = pd.read_csv(EDGES_DIR / "edges_career_related_to_group.csv")
    query = """
    UNWIND $rows AS row
    MATCH (c:Career {career_id: row.from_career_id})
    MATCH (g:StreamGroup {group_id: row.to_group_id})
    MERGE (c)-[:RELATED_TO_GROUP]->(g)
    """
    run_query(query, {"rows": df.to_dict("records")})

def load_stage_exam_edges():
    df = pd.read_csv(EDGES_DIR / "edges_stage_has_exam.csv")
    query = """
    UNWIND $rows AS row
    MATCH (s:Stage {stage_id: row.from_stage_id})
    MATCH (e:Exam {exam_id: row.to_exam_id})
    MERGE (s)-[:HAS_EXAM]->(e)
    """
    run_query(query, {"rows": df.to_dict("records")})

def load_stage_gov_edges():
    df = pd.read_csv(EDGES_DIR / "edges_stage_has_gov_job.csv")
    query = """
    UNWIND $rows AS row
    MATCH (s:Stage {stage_id: row.from_stage_id})
    MATCH (j:GovJob {job_id: row.to_job_id})
    MERGE (s)-[:HAS_GOV_JOB]->(j)
    """
    run_query(query, {"rows": df.to_dict("records")})

def load_stream_subject_edges():
    df = pd.read_csv(EDGES_DIR / "edges_stream_requires_subject.csv")
    query = """
    UNWIND $rows AS row
    MATCH (st:Stream {stream_id: row.from_stream_id})
    MATCH (sub:Subject {subject_name: row.to_subject_name})
    MERGE (st)-[r:REQUIRES_SUBJECT]->(sub)
    SET r.req_id = row.req_id,
        r.requirement_level = row.requirement_level,
        r.min_level = row.min_level,
        r.notes = row.notes,
        r.source_file = row.source_file
    """
    run_query(query, {"rows": df.to_dict("records")})

# =========================
# SANITY CHECK
# =========================

def print_counts():
    with driver.session() as session:
        result = session.run("MATCH (n) RETURN labels(n) AS label, count(*) AS count")
        print("\nNode Counts:")
        for record in result:
            print(record["label"], record["count"])

        result = session.run("MATCH ()-[r]->() RETURN type(r) AS type, count(*) AS count")
        print("\nRelationship Counts:")
        for record in result:
            print(record["type"], record["count"])

# =========================
# MAIN
# =========================

def main():
    print("Connected to Neo4j")
    create_constraints()

    print("Loading nodes...")
    load_stage_nodes()
    load_stream_nodes()
    load_stream_group_nodes()
    load_subject_nodes()
    load_career_nodes()
    load_exam_nodes()
    load_gov_job_nodes()

    print("Loading edges...")
    load_stage_stream_edges()
    load_stream_group_edges()
    load_career_group_edges()
    load_stage_exam_edges()
    load_stage_gov_edges()
    load_stream_subject_edges()

    print("Finished loading.")
    print_counts()

    driver.close()

if __name__ == "__main__":
    main()