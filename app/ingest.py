import csv
import uuid
from pathlib import Path
from pypdf import PdfReader
from sentence_transformers import SentenceTransformer
import chromadb
from app.chunker import recursive_chunk

CSV_PATH = "data/ipc_sections.csv"
PDF_SOURCE = "data/punishment_pdf"
PERSIST_DIR = "chroma_store"
COLLECTION_NAME = "punishments"

embedder = SentenceTransformer("all-MiniLM-L6-v2")


def load_csv_as_chunks() -> list[str]:
    chunks = []
    with open(CSV_PATH, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            chunk_text = (
                f"Section: {row['Section'].strip()}\n"
                f"Offense: {row['Offense'].strip()}\n"
                f"Punishment: {row['Punishment'].strip()}\n"
                f"Description: {row['Description'].strip()}"
            )
            chunks.append(chunk_text)
    return chunks


def find_pdf_files(source: str) -> list[Path]:
    path = Path(source)
    if path.is_file() and path.suffix.lower() == ".pdf":
        return [path]
    if path.is_dir():
        return list(path.glob("*.pdf"))
    return []


def load_pdfs_as_chunks() -> list[str]:
    pdf_files = find_pdf_files(PDF_SOURCE)
    if not pdf_files:
        print(f"No PDF found at {PDF_SOURCE} — skipping PDF ingestion.")
        return []

    all_chunks = []
    for pdf_file in pdf_files:
        if pdf_file.stat().st_size == 0:
            print(f"Skipping {pdf_file.name} — file is empty (0 bytes).")
            continue
        try:
            reader = PdfReader(str(pdf_file))
        except Exception as e:
            print(f"Skipping {pdf_file.name} — failed to read: {e}")
            continue

        full_text = ""
        for page in reader.pages:
            text = page.extract_text()
            if text:
                full_text += text + "\n"

        if not full_text.strip():
            print(f"Skipping {pdf_file.name} — no extractable text.")
            continue

        chunks = recursive_chunk(full_text, chunk_size=800, overlap=100)
        print(f"{pdf_file.name}: {len(chunks)} chunks")
        all_chunks.extend(chunks)

    return all_chunks


def build_vector_store():
    csv_chunks = load_csv_as_chunks()
    print(f"Loaded {len(csv_chunks)} IPC CSV chunks")

    pdf_chunks = load_pdfs_as_chunks()

    all_chunks = csv_chunks + pdf_chunks
    print(f"Total chunks to embed: {len(all_chunks)}")

    embeddings = embedder.encode(all_chunks, show_progress_bar=True).tolist()

    client = chromadb.PersistentClient(path=PERSIST_DIR)
    collection = client.get_or_create_collection(name=COLLECTION_NAME)

    ids = [str(uuid.uuid4()) for _ in all_chunks]
    collection.add(ids=ids, documents=all_chunks, embeddings=embeddings)
    print("Vector store built and persisted.")


if __name__ == "__main__":
    build_vector_store()