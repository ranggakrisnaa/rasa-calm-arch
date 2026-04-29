# type: ignore
import hashlib
import json
import logging
import os
import time
from pathlib import Path

from dotenv import load_dotenv
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_community.document_loaders import DirectoryLoader, TextLoader
from langchain_community.vectorstores.qdrant import Qdrant
from langchain_openai import OpenAIEmbeddings
from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    ScalarQuantization,
    ScalarQuantizationConfig,
    ScalarType,
    VectorParams,
)

load_dotenv(Path(__file__).parent / ".env")

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)

# ── Config ────────────────────────────────────────────────────────────────────
DOCS_DIR       = "./docs"
QDRANT_HOST    = os.getenv("QDRANT_HOST", "localhost")
QDRANT_PORT    = int(os.getenv("QDRANT_PORT", "6333"))
COLLECTION     = os.getenv("QDRANT_COLLECTION", "rasa_docs")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "nomic-embed-text")
EMBEDDING_BASE  = os.getenv("EMBEDDING_BASE", "http://localhost:11434/v1")
VECTOR_SIZE    = 768        # nomic-embed-text
CHUNK_SIZE     = 500
CHUNK_OVERLAP  = 50
BATCH_SIZE     = 32         # upload ke Qdrant per batch
CHECKSUM_FILE  = ".ingest_checksum.json"


# ── Checksum — skip ingest kalau docs tidak berubah ───────────────────────────

def _compute_checksum(docs_dir: str) -> str:
    h = hashlib.md5()
    for path in sorted(Path(docs_dir).rglob("*.txt")):
        h.update(path.read_bytes())
    return h.hexdigest()


def _load_checksum() -> str:
    if Path(CHECKSUM_FILE).exists():
        return json.loads(Path(CHECKSUM_FILE).read_text()).get("checksum", "")
    return ""


def _save_checksum(checksum: str):
    Path(CHECKSUM_FILE).write_text(json.dumps({"checksum": checksum}))


# ── Main ──────────────────────────────────────────────────────────────────────

def main(force: bool = False):
    # 1. Cek apakah docs berubah
    checksum = _compute_checksum(DOCS_DIR)
    if not force and checksum == _load_checksum():
        log.info("Dokumen tidak berubah — ingest dilewati. Gunakan --force untuk ingest ulang.")
        return

    # 2. Load dokumen
    log.info(f"Loading dokumen dari {DOCS_DIR}...")
    loader = DirectoryLoader(
        DOCS_DIR,
        glob="**/*.txt",
        loader_cls=TextLoader,
        loader_kwargs={"encoding": "utf-8"},
        show_progress=True,
        use_multithreading=True,
    )
    docs = loader.load()
    if not docs:
        log.warning("Tidak ada dokumen ditemukan. Periksa folder docs/")
        return
    log.info(f"Loaded {len(docs)} dokumen")

    # 3. Split dokumen
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
        separators=["\n\n", "\n", ". ", " ", ""],
    )
    chunks = splitter.split_documents(docs)
    log.info(f"Split menjadi {len(chunks)} chunks")

    # 4. Setup embeddings
    log.info(f"Menggunakan embedding model: {EMBEDDING_MODEL}")
    embeddings = OpenAIEmbeddings(
        model=EMBEDDING_MODEL,
        openai_api_base=EMBEDDING_BASE,
        openai_api_key="ollama",
        check_embedding_ctx_length=False,
    )

    # 5. Setup Qdrant client
    client = QdrantClient(host=QDRANT_HOST, port=QDRANT_PORT, timeout=30)

    # 6. Recreate collection
    existing = [c.name for c in client.get_collections().collections]
    if COLLECTION in existing:
        log.info(f"Menghapus collection lama: {COLLECTION}")
        client.delete_collection(COLLECTION)

    log.info(f"Membuat collection baru: {COLLECTION}")
    client.create_collection(
        collection_name=COLLECTION,
        vectors_config=VectorParams(size=VECTOR_SIZE, distance=Distance.COSINE),
        quantization_config=ScalarQuantization(
            scalar=ScalarQuantizationConfig(
                type=ScalarType.INT8,
                quantile=0.99,
                always_ram=True,
            )
        ),
    )

    # 7. Upload per batch dengan retry
    log.info(f"Mengupload {len(chunks)} chunks ke Qdrant (batch size: {BATCH_SIZE})...")
    total_uploaded = 0
    for i in range(0, len(chunks), BATCH_SIZE):
        batch = chunks[i:i + BATCH_SIZE]
        for attempt in range(3):
            try:
                Qdrant.from_documents(
                    batch,
                    embeddings,
                    host=QDRANT_HOST,
                    port=QDRANT_PORT,
                    collection_name=COLLECTION,
                )
                total_uploaded += len(batch)
                log.info(f"  Upload batch {i // BATCH_SIZE + 1}: {total_uploaded}/{len(chunks)} chunks")
                break
            except Exception as e:
                if attempt == 2:
                    log.error(f"Batch {i // BATCH_SIZE + 1} gagal setelah 3 percobaan: {e}")
                    raise
                log.warning(f"Batch gagal, retry {attempt + 1}/3: {e}")
                time.sleep(2)

    # 8. Verifikasi
    count = client.get_collection(COLLECTION).points_count
    log.info(f"Selesai! {count} vectors tersimpan di collection '{COLLECTION}'")

    # 9. Simpan checksum
    _save_checksum(checksum)


if __name__ == "__main__":
    import sys
    force = "--force" in sys.argv
    main(force=force)
