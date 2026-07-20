import chromadb
from sentence_transformers import SentenceTransformer

PERSIST_DIR = "chroma_store"
COLLECTION_NAME = "punishments"

embedder = SentenceTransformer("all-MiniLM-L6-v2")


def get_collection():
    client = chromadb.PersistentClient(path=PERSIST_DIR)
    return client.get_or_create_collection(name=COLLECTION_NAME)


def retrieve_punishment_for_cause(cause: str, k: int = 1) -> list[str]:
    collection = get_collection()
    query_embedding = embedder.encode([cause]).tolist()
    results = collection.query(query_embeddings=query_embedding, n_results=k)
    return results["documents"][0] if results["documents"] else []