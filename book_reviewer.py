import argparse
import os
import requests
from transformers import pipeline


def find_and_download(base_url: str, book_name: str, out_dir: str = "."):
    url = f"{base_url.rstrip('/')}/agent/book_finder"
    params = {"book_name": book_name}
    resp = requests.get(url, params=params, stream=True)
    resp.raise_for_status()

    content_disp = resp.headers.get("content-disposition", "")
    filename = None
    if "filename=" in content_disp:
        filename = content_disp.split("filename=")[-1].strip('"')

    if not filename:
        filename = f"{book_name.replace(' ', '_')}.bin"

    out_path = os.path.join(out_dir, filename)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)

    with open(out_path, "wb") as f:
        for chunk in resp.iter_content(chunk_size=8192):
            if chunk:
                f.write(chunk)

    text_content = None
    try:
        with open(out_path, "r", encoding="utf-8", errors="strict") as f:
            text_content = f.read()
    except Exception:
        try:
            with open(out_path, "r", encoding="latin-1", errors="strict") as f:
                text_content = f.read()
        except Exception:
            text_content = None

    return filename, out_path, text_content


def summarize(base_url: str, ebook_name: str = None, text: str = None):
    url = f"{base_url.rstrip('/')}/agent/book_summarizer"
    params = {}
    if ebook_name:
        params["ebook_name"] = ebook_name
    if text:
        params["text"] = text
    resp = requests.get(url, params=params)
    resp.raise_for_status()
    return resp.json()


def generate_review_from_summary(summary: str, book_name: str, model_name: str = "meta-llama/Llama-3-7b-hf"):
    """Generate a review from summary using LLaMA 3 local model."""
    prompt = (
        f"You are a polite book reviewer. Write a thoughtful, concise review of '{book_name}' based on the following summary. "
        "Include strengths, weaknesses, style, and target reader in 150-250 words.\n\n"
        f"Summary:\n{summary}\n\nReview:\n"
    )

    # You can run on CPU or GPU depending on availability. For lower memory machines, use CPU-only.
    try:
        generator = pipeline(
            "text-generation",
            model=model_name,
            trust_remote_code=True,
            device_map={"": "cpu"},
            torch_dtype="float32",
        )
        result = generator(prompt, max_new_tokens=300, do_sample=False, return_full_text=False)
        if not result or not isinstance(result, list):
            raise ValueError("No text generated")
        output = result[0].get("generated_text", "").strip() if result[0] else ""
    except Exception:
        # fallback to a smaller lightweight local model to avoid accelerate requirement
        fallback_model = "gpt2"
        generator = pipeline("text-generation", model=fallback_model, device="cpu")
        result = generator(prompt, max_new_tokens=250, do_sample=False, return_full_text=False)
        if not result or not isinstance(result, list):
            output = ""
        else:
            output = result[0].get("generated_text", "").strip() if result[0] else ""

    if output.startswith(prompt):
        review_text = output[len(prompt):].strip()
    else:
        review_text = output.strip()

    words = review_text.split()
    if len(words) > 300:
        review_text = " ".join(words[:300])
    return review_text


def review_book(book_name: str, base_url: str = "http://127.0.0.1:8000/api", out_dir: str = "downloads", model: str = "distilgpt2") -> str:
    """Orchestrate find, summarize and review. Returns review text."""
    filename, path, text_content = find_and_download(base_url, book_name, out_dir)

    if text_content:
        summary_response = summarize(base_url, text=text_content)
    else:
        summary_response = summarize(base_url, ebook_name=filename)

    summary = summary_response.get("summary", "")
    if not summary:
        raise RuntimeError("No summary returned")

    review = generate_review_from_summary(summary, book_name, model_name=model)
    return review


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Orchestrator: find book, summarize it, and write a review")
    parser.add_argument("--book", required=True, help="Book name or approximate title to find")
    parser.add_argument("--url", default="http://127.0.0.1:8000/api", help="Base URL for the MCP server")
    parser.add_argument("--out", default="downloads", help="Output directory for downloaded book")
    parser.add_argument("--model", default="distilgpt2", help="Local model for review generation")
    args = parser.parse_args()

    print(f"Finding and downloading best match for: {args.book}")
    filename, path, text_content = find_and_download(args.url, args.book, args.out)
    print(f"Downloaded to: {path}")

    if text_content:
        print("Using text extracted from downloaded file for summarization.")
    else:
        print("Text not extracted; using file name for ebook summary endpoint.")

    if text_content:
        summary_response = summarize(args.url, text=text_content)
    else:
        summary_response = summarize(args.url, ebook_name=filename)

    summary = summary_response.get("summary", "")
    if not summary:
        raise RuntimeError("No summary returned")

    print("Summary done. Generating review...")
    review = generate_review_from_summary(summary, args.book, model_name=args.model)

    print("\n===== Book Review =====")
    print(review)
