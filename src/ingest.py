import os
import time
from pathlib import Path
from uuid import uuid4

import certifi
import truststore
from dotenv import load_dotenv
from langchain_community.document_loaders import PyPDFLoader
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_openai import OpenAIEmbeddings
from langchain_postgres import PGVector
from langchain_text_splitters import RecursiveCharacterTextSplitter


CHUNK_SIZE = 1000
CHUNK_OVERLAP = 150
DEFAULT_INGEST_BATCH_SIZE = 5
DEFAULT_INGEST_BATCH_DELAY_SECONDS = 5.0


def configure_ssl_certificates() -> None:
    truststore.inject_into_ssl()
    cert_path = os.getenv("SSL_CERT_FILE", certifi.where())
    os.environ.setdefault("SSL_CERT_FILE", cert_path)
    os.environ.setdefault("REQUESTS_CA_BUNDLE", cert_path)
    os.environ.setdefault("GRPC_DEFAULT_SSL_ROOTS_FILE_PATH", cert_path)


def get_bool_env(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "y", "sim"}


def get_int_env(name: str, default: int) -> int:
    value = os.getenv(name)
    if not value:
        return default
    return int(value)


def get_float_env(name: str, default: float) -> float:
    value = os.getenv(name)
    if not value:
        return default
    return float(value)


def build_embeddings():
    provider = os.getenv("EMBEDDINGS_PROVIDER", os.getenv("LLM_PROVIDER", "google")).lower()

    if provider == "openai":
        return OpenAIEmbeddings(
            model=os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small")
        )

    if provider == "google":
        return GoogleGenerativeAIEmbeddings(
            model=os.getenv("GOOGLE_EMBEDDING_MODEL", "models/embedding-001"),
            transport=os.getenv("GOOGLE_API_TRANSPORT", "rest"),
        )

    raise ValueError("EMBEDDINGS_PROVIDER invalido. Use 'google' ou 'openai'.")


def load_and_split_pdf(pdf_path: Path):
    if not pdf_path.exists():
        raise FileNotFoundError(
            f"PDF nao encontrado em '{pdf_path}'. Coloque o arquivo document.pdf na raiz "
            "ou ajuste PDF_PATH no arquivo .env."
        )

    loader = PyPDFLoader(str(pdf_path))
    documents = loader.load()

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
    )
    chunks = splitter.split_documents(documents)

    for index, chunk in enumerate(chunks):
        chunk.metadata["chunk_index"] = index
        chunk.metadata["source"] = str(pdf_path)

    return chunks


def ingest() -> int:
    load_dotenv()
    configure_ssl_certificates()

    pdf_path = Path(os.getenv("PDF_PATH", "document.pdf"))
    connection = os.getenv(
        "DATABASE_URL",
        os.getenv(
            "PGVECTOR_CONNECTION",
            "postgresql+psycopg://postgres:postgres@localhost:5432/rag",
        ),
    )
    collection_name = os.getenv(
        "PG_VECTOR_COLLECTION_NAME",
        os.getenv("PGVECTOR_COLLECTION", "pdf_documents"),
    )
    reset_collection = get_bool_env("RESET_COLLECTION", True)
    batch_size = get_int_env("INGEST_BATCH_SIZE", DEFAULT_INGEST_BATCH_SIZE)
    batch_delay = get_float_env(
        "INGEST_BATCH_DELAY_SECONDS",
        DEFAULT_INGEST_BATCH_DELAY_SECONDS,
    )

    print(f"Lendo PDF: {pdf_path}")
    chunks = load_and_split_pdf(pdf_path)

    if not chunks:
        raise RuntimeError("Nenhum conteudo foi extraido do PDF.")

    print(f"Total de chunks gerados: {len(chunks)}")
    print("Gerando embeddings e salvando no PostgreSQL/pgVector...")

    vector_store = PGVector(
        embeddings=build_embeddings(),
        connection=connection,
        collection_name=collection_name,
        pre_delete_collection=reset_collection,
        use_jsonb=True,
    )

    for start in range(0, len(chunks), batch_size):
        batch = chunks[start : start + batch_size]
        batch_ids = [str(uuid4()) for _ in batch]
        batch_number = (start // batch_size) + 1
        total_batches = (len(chunks) + batch_size - 1) // batch_size

        print(f"Salvando lote {batch_number}/{total_batches} ({len(batch)} chunks)...")
        vector_store.add_documents(batch, ids=batch_ids)

        if start + batch_size < len(chunks) and batch_delay > 0:
            time.sleep(batch_delay)

    print("Ingestao concluida com sucesso.")
    return len(chunks)


if __name__ == "__main__":
    ingest()
