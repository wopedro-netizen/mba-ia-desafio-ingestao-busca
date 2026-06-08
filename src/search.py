import os
import sys
from typing import Iterable

import certifi
import truststore
from dotenv import load_dotenv
from langchain_core.documents import Document
from langchain_google_genai import ChatGoogleGenerativeAI, GoogleGenerativeAIEmbeddings
from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from langchain_postgres import PGVector


OUT_OF_CONTEXT_RESPONSE = "Não tenho informações necessárias para responder sua pergunta."


def configure_ssl_certificates() -> None:
    truststore.inject_into_ssl()
    cert_path = os.getenv("SSL_CERT_FILE", certifi.where())
    os.environ.setdefault("SSL_CERT_FILE", cert_path)
    os.environ.setdefault("REQUESTS_CA_BUNDLE", cert_path)
    os.environ.setdefault("GRPC_DEFAULT_SSL_ROOTS_FILE_PATH", cert_path)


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


def build_llm():
    provider = os.getenv("LLM_PROVIDER", "google").lower()

    if provider == "openai":
        return ChatOpenAI(
            model=os.getenv("OPENAI_CHAT_MODEL", "gpt-4o-mini"),
            temperature=0,
        )

    if provider == "google":
        return ChatGoogleGenerativeAI(
            model=os.getenv("GOOGLE_CHAT_MODEL", "gemini-2.5-flash-lite"),
            temperature=0,
            transport=os.getenv("GOOGLE_API_TRANSPORT", "rest"),
        )

    raise ValueError("LLM_PROVIDER invalido. Use 'google' ou 'openai'.")


def get_vector_store() -> PGVector:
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

    return PGVector(
        embeddings=build_embeddings(),
        connection=connection,
        collection_name=collection_name,
        use_jsonb=True,
    )


def format_context(documents: Iterable[Document]) -> str:
    return "\n\n---\n\n".join(
        document.page_content.strip()
        for document in documents
        if document.page_content and document.page_content.strip()
    )


def build_prompt(question: str, context: str) -> str:
    return f"""CONTEXTO:
{context}

REGRAS:
- Responda somente com base no CONTEXTO.
- Se a informação não estiver explicitamente no CONTEXTO, responda:
  "{OUT_OF_CONTEXT_RESPONSE}"
- Nunca invente ou use conhecimento externo.
- Nunca produza opiniões ou interpretações além do que está escrito.

EXEMPLOS DE PERGUNTAS FORA DO CONTEXTO:

Pergunta: "Qual é a capital da França?"
Resposta: "{OUT_OF_CONTEXT_RESPONSE}"

Pergunta: "Quantos clientes temos em 2024?"
Resposta: "{OUT_OF_CONTEXT_RESPONSE}"

Pergunta: "Você acha isso bom ou ruim?"
Resposta: "{OUT_OF_CONTEXT_RESPONSE}"

PERGUNTA DO USUÁRIO:
{question}

RESPONDA A "PERGUNTA DO USUÁRIO"
"""


def search_documents(question: str, k: int = 10):
    vector_store = get_vector_store()
    return vector_store.similarity_search_with_score(question, k=k)


def answer_question(question: str, k: int = 10) -> str:
    load_dotenv()
    configure_ssl_certificates()

    results = search_documents(question, k=k)
    documents = [document for document, _score in results]
    context = format_context(documents)

    if not context:
        return OUT_OF_CONTEXT_RESPONSE

    prompt = build_prompt(question=question, context=context)
    response = build_llm().invoke(prompt)
    answer = getattr(response, "content", str(response)).strip()

    return answer or OUT_OF_CONTEXT_RESPONSE


def main() -> None:
    load_dotenv()
    configure_ssl_certificates()

    if len(sys.argv) < 2:
        print('Uso: python src/search.py "sua pergunta"')
        raise SystemExit(1)

    question = " ".join(sys.argv[1:]).strip()
    print(answer_question(question))


if __name__ == "__main__":
    main()
