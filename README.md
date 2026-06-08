# Ingestão e Busca Semântica com LangChain e PostgreSQL/pgVector

Projeto em Python para ingerir um PDF em PostgreSQL com pgVector e responder perguntas via CLI usando RAG com LangChain. As respostas são geradas somente a partir dos trechos recuperados do PDF.

## Estrutura

```text
.
|-- docker-compose.yml
|-- requirements.txt
|-- .env.example
|-- src/
|   |-- ingest.py
|   |-- search.py
|   `-- chat.py
|-- document.pdf
`-- README.md
```

O arquivo `document.pdf` veio do repositório base do desafio. Substitua-o apenas se a entrega exigir outro PDF.

## Requisitos

- Python 3.11+
- Docker Desktop, que inclui o comando `docker compose`
- Chave de API Google Gemini ou OpenAI

No Windows, se o comando `docker` não for reconhecido, instale o Docker Desktop e abra um novo terminal depois da instalação. Com o `winget`, use:

```powershell
winget install Docker.DockerDesktop
```

Depois confirme:

```powershell
docker --version
docker compose version
```

## Configuração

### Windows PowerShell

Crie e ative o ambiente virtual:

```powershell
py -3.13 -m venv venv
.\venv\Scripts\Activate.ps1
```

Se o PowerShell bloquear a ativação por política de execução, rode:

```powershell
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
.\venv\Scripts\Activate.ps1
```

### Linux/macOS

Crie e ative o ambiente virtual:

```bash
python3 -m venv venv
source venv/bin/activate
```

## Instalação

Instale as dependências:

```bash
pip install -r requirements.txt
```

Crie o arquivo `.env`:

```bash
cp .env.example .env
```

No Windows PowerShell:

```powershell
Copy-Item .env.example .env
```

Edite o `.env` e informe a chave do provedor escolhido.

### Gemini

```env
LLM_PROVIDER=google
EMBEDDINGS_PROVIDER=google
GOOGLE_API_KEY=sua_chave_google_aqui
GOOGLE_EMBEDDING_MODEL=models/gemini-embedding-001
GOOGLE_CHAT_MODEL=gemini-2.5-flash-lite
GOOGLE_API_TRANSPORT=rest
```

### OpenAI

```env
LLM_PROVIDER=openai
EMBEDDINGS_PROVIDER=openai
OPENAI_API_KEY=sua_chave_openai_aqui
OPENAI_EMBEDDING_MODEL=text-embedding-3-small
OPENAI_CHAT_MODEL=gpt-4o-mini
```

## Execução

Suba o PostgreSQL com pgVector:

```bash
docker compose up -d
```

Execute a ingestão do PDF:

```bash
python src/ingest.py
```

Inicie o chat:

```bash
python src/chat.py
```

Exemplo:

```text
PERGUNTA: Qual o faturamento da Empresa SuperTechIABrazil?
RESPOSTA: O faturamento foi de 10 milhões de reais.
```

Para perguntas sem resposta explícita no PDF, o sistema deve retornar:

```text
Não tenho informações necessárias para responder sua pergunta.
```

## Como funciona

1. `src/ingest.py` carrega `document.pdf` com `PyPDFLoader`.
2. O texto é dividido em chunks de 1000 caracteres com overlap de 150.
3. Cada chunk é convertido em embedding.
4. Os vetores são salvos no PostgreSQL usando `langchain_postgres.PGVector`.
5. `src/chat.py` recebe perguntas no terminal.
6. `src/search.py` vetoriza a pergunta, busca os 10 trechos mais relevantes com `similarity_search_with_score(query, k=10)`, monta o prompt obrigatório e chama a LLM.

## Variáveis de ambiente

| Variável | Descrição | Padrão |
| --- | --- | --- |
| `LLM_PROVIDER` | Provedor da LLM: `google` ou `openai` | `google` |
| `EMBEDDINGS_PROVIDER` | Provedor dos embeddings: `google` ou `openai` | `google` |
| `GOOGLE_API_KEY` | Chave da API Google | - |
| `GOOGLE_API_TRANSPORT` | Transporte da API Gemini: `rest` ou `grpc` | `rest` |
| `OPENAI_API_KEY` | Chave da API OpenAI | - |
| `DATABASE_URL` | String de conexão do PostgreSQL | `postgresql+psycopg://postgres:postgres@localhost:5432/rag` |
| `PG_VECTOR_COLLECTION_NAME` | Nome da coleção vetorial | `pdf_documents` |
| `PDF_PATH` | Caminho do PDF | `document.pdf` |
| `RESET_COLLECTION` | Recria a coleção durante a ingestão | `true` |
| `INGEST_BATCH_SIZE` | Quantidade de chunks enviados por lote na ingestão | `5` |
| `INGEST_BATCH_DELAY_SECONDS` | Pausa entre lotes para evitar limite de taxa | `5` |

## Erro de cota ou limite da API

Se aparecer `429 TooManyRequests` durante a ingestão, reduza o tamanho do lote e aumente a pausa:

```env
INGEST_BATCH_SIZE=1
INGEST_BATCH_DELAY_SECONDS=15
```

Depois rode novamente:

```bash
python src/ingest.py
```

## Erro de certificado SSL no Gemini

Se aparecer `CERTIFICATE_VERIFY_FAILED` ou `unable to get local issuer certificate`, mantenha:

```env
GOOGLE_API_TRANSPORT=rest
```

O projeto também configura automaticamente o bundle de certificados do pacote `certifi`. Em redes corporativas com inspeção SSL, pode ser necessário configurar `SSL_CERT_FILE` no `.env` apontando para o certificado raiz da empresa em formato `.pem`.
