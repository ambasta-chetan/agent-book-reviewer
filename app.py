import os
from pathlib import Path
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel
from transformers import pipeline
import threading

# Lazy singleton for local summarizer
_summarizer = None
_summarizer_lock = threading.Lock()

def get_summarizer():
    global _summarizer
    with _summarizer_lock:
        if _summarizer is None:
            # CPU fallback model to avoid accelerate dependency for users without GPU
            _summarizer = pipeline(
                "summarization",
                model="sshleifer/distilbart-cnn-12-6",
                device_map={"": "cpu"},
                torch_dtype="float32",
            )
        return _summarizer

BASE_DIR = Path(__file__).parent
EBOOKS_DIR = BASE_DIR / "ebooks"
EBOOKS_DIR.mkdir(exist_ok=True)

app = FastAPI(
    title="Ebook Download Service",
    description="A simple REST API to browse and download ebooks.",
    version="0.1.0",
)

class Ebook(BaseModel):
    id: str
    filename: str
    size_bytes: int


def list_ebooks() -> list[Ebook]:
    files = []
    for file_path in sorted(EBOOKS_DIR.iterdir()):
        if file_path.is_file():
            files.append(
                Ebook(
                    id=file_path.name,
                    filename=file_path.name,
                    size_bytes=file_path.stat().st_size,
                )
            )
    return files


@app.get("/ebooks", response_model=list[Ebook])
async def get_ebooks():
    """List available ebook files."""
    return list_ebooks()


@app.get("/ebooks/{ebook_id}", response_model=Ebook)
async def get_ebook(ebook_id: str):
    """Get ebook details by file name."""
    target = EBOOKS_DIR / ebook_id
    if not target.exists() or not target.is_file():
        raise HTTPException(status_code=404, detail="Ebook not found")
    return Ebook(id=ebook_id, filename=ebook_id, size_bytes=target.stat().st_size)


@app.get("/ebooks/{ebook_id}/download")
async def download_ebook(ebook_id: str, inline: bool = Query(False, description="If true, content-disposition is inline")):
    """Download ebook file by id."""
    target = EBOOKS_DIR / ebook_id
    if not target.exists() or not target.is_file():
        raise HTTPException(status_code=404, detail="Ebook not found")

    headers = {"content-disposition": f"{'inline' if inline else 'attachment'}; filename=\"{target.name}\""}
    return FileResponse(path=target, media_type="application/octet-stream", headers=headers)


@app.post("/ebooks/upload")
async def upload_ebook(file_name: str = Query(..., description="Target filename e.g. book.epub")):
    """Create a placeholder file for demo purposes. (Replace with proper upload in production.)"""
    target = EBOOKS_DIR / file_name
    if target.exists():
        raise HTTPException(status_code=409, detail="Ebook with same name already exists")

    target.write_text("This is a placeholder ebook file. Replace with real content.")
    return {"detail": "Created placeholder ebook", "file": file_name}


@app.get("/agent/book_finder")
async def book_finder(book_name: str = Query(..., description="Partial or full ebook file name"), inline: bool = Query(False, description="If true, content-disposition is inline")):
    """Find ebook by name and download the best match."""
    normalized_query = book_name.strip().lower()
    matches = [e for e in list_ebooks() if normalized_query in e.filename.lower()]
    if not matches:
        raise HTTPException(status_code=404, detail="No ebook found matching query")

    best = matches[0]
    target = EBOOKS_DIR / best.filename
    headers = {"content-disposition": f"{'inline' if inline else 'attachment'}; filename=\"{target.name}\""}
    return FileResponse(path=target, media_type="application/octet-stream", headers=headers)


def read_book_text(ebook_name: str) -> str:
    target = EBOOKS_DIR / ebook_name
    if not target.exists() or not target.is_file():
        raise FileNotFoundError(f"Ebook not found: {ebook_name}")

    text = target.read_text(encoding="utf-8", errors="ignore")
    return text



def summarize_text(text: str, max_words: int = 1000) -> str:
    words = text.split()
    if len(words) <= max_words:
        return text.strip()

    return " ".join(words[:max_words]).strip()


def llm_summarize_text(text: str, max_words: int = 1000) -> str:
    """Use local LLaMA-3 style summarization and chunking to avoid max length errors."""
    # Some transformers LLaMA models support text2text-generation interface.
    try:
        summarizer = pipeline(
            "text2text-generation",
            model="meta-llama/Llama-3-7b-hf",
            trust_remote_code=True,
            device_map={"": "cpu"},
            torch_dtype="float32",
        )
    except Exception:
        # fallback to a lighter CPU-friendly summarizer
        summarizer = get_summarizer()

    words = text.split()
    if len(words) > 2048:
        # chunk processing: each 1000 words to avoid 1024 token limit
        chunks = [" ".join(words[i:i+1000]) for i in range(0, len(words), 1000)]
    else:
        chunks = [text]

    summaries = []
    for chunk in chunks:
        prompt = f"Summarize the following text in no more than {max_words} words:\n\n{chunk}"
        safe_chunk = " ".join(chunk.split()[:1024])
        result = summarizer(prompt, max_new_tokens=300, do_sample=False)

        if not result or not isinstance(result, list) or not result[0]:
            summary_part = ""
        else:
            summary_part = result[0].get("generated_text", "").strip()

        summaries.append(summary_part)

    summary = " ".join(filter(None, summaries)).strip()
    summary_tokens = summary.split()
    if len(summary_tokens) > max_words:
        summary = " ".join(summary_tokens[:max_words])
    return summary


@app.get("/agent/book_summarizer")
async def book_summarizer(ebook_name: str = Query(None, description="Exact ebook filename to summarize"), text: str = Query(None, description="Direct text input to summarize")):
    """Summarize ebook content or direct text using an LLM."""
    if not text and not ebook_name:
        raise HTTPException(status_code=422, detail="Provide either ebook_name or text")

    if text:
        content = text
        source = "inline text"
    else:
        try:
            content = read_book_text(ebook_name)
        except FileNotFoundError as e:
            raise HTTPException(status_code=404, detail=str(e))
        source = ebook_name

    if not content.strip():
        raise HTTPException(status_code=400, detail="Ebook or text is empty")

    try:
        summary = llm_summarize_text(content, max_words=1000)
    except Exception as err:
        # fallback to local truncation if LLM failed
        summary = summarize_text(content, max_words=1000)

    return {
        "source": source,
        "summary_words": len(summary.split()),
        "max_words": 1000,
        "summary": summary,
    }
