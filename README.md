# Ebook Download REST API Service

This is a minimal FastAPI-based service to list and download ebooks from a file store.

## Quick start

1. Install dependencies:

```bash
pip install -r requirements.txt
```

2. Configure local models (no API keys required for summarization/review):

`transformers` with LLaMA 3 (`meta-llama/Llama-3-7b-hf`) is used for summarization and review generation.

3. Run the API server:

```bash
uvicorn app:app --reload --host 0.0.0.0 --port 8000
```

3. Run the MCP gateway server (wraps the API):

```bash
uvicorn mcp_server:mcp_app --reload --host 0.0.0.0 --port 8000
```

4. API endpoints:
- `GET /ebooks` - list all ebooks
- `GET /ebooks/{ebook_id}` - details for a single ebook
- `GET /ebooks/{ebook_id}/download` - download an ebook file
- `POST /ebooks/upload?file_name=yourbook.epub` - create placeholder file
- `GET /agent/book_finder?book_name=Your+Book` - auto-find and download best match
- `GET /agent/book_summarizer?ebook_name=yourbook.txt` - summarize ebook content (max 1000 words)
- `GET /agent/book_summarizer?text=<your text>` - summarize provided text input (max 1000 words)

## book_reviewer.py orchestrator

`book_reviewer.py` calls the finder + summarizer as a pipeline and writes a final review using OpenAI LLM:

```bash
python book_reviewer.py --book "sample" --url http://127.0.0.1:8000 --out downloads
```

- `--book` partial or full title
- downloads best match
- summarizes via `/agent/book_summarizer`
- generates review text with `openai`

4. Place your ebooks in `ebooks/` directory (e.g. `.epub`, `.pdf`).

## agent_book_finder.py helper

`agent_book_finder.py` now performs a smart partial + fuzzy search, then downloads the best match and returns text content when available.

```bash
pip install requests
python agent_book_finder.py --book "sample" --url http://127.0.0.1:8000 --out downloads
```

- `--book` accepts partial titles and uses `difflib` fallback
- `--out` is target download directory

4. Place your ebooks in `ebooks/` directory (e.g. `.epub`, `.pdf`).

## Streamlit chatbot front-end

Run the Streamlit app:

```bash
streamlit run streamlit_chatbot.py
```

Make sure your server is running:

```bash
uvicorn mcp_server:mcp_app --reload --host 0.0.0.0 --port 8000
```

In the bot UI, enter a book name and click **Start Review**. It will automatically use the full agent pipeline and return a written review.

Open docs at: http://127.0.0.1:8000/docs
