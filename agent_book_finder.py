import argparse
import difflib
import requests
from pathlib import Path


def get_ebooks(base_url: str):
    urls = [
        f"{base_url.rstrip('/')}/ebooks",
        f"{base_url.rstrip('/')}/api/ebooks",
    ]
    last_exception = None
    for url in urls:
        try:
            resp = requests.get(url)
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            last_exception = e
    raise last_exception


def find_best_book(base_url: str, query: str):
    ebooks = get_ebooks(base_url)
    normalized = query.strip().lower()

    # direct partial substring match
    partial = [e['filename'] for e in ebooks if normalized in e['filename'].lower()]
    if partial:
        return partial[0]

    # fallback fuzzy similarity
    filenames = [e['filename'] for e in ebooks]
    candidates = difflib.get_close_matches(query, filenames, n=1, cutoff=0.4)
    if candidates:
        return candidates[0]

    raise FileNotFoundError(f"No matching ebook found for '{query}'")


def _resolve_agent_urls(base_url: str):
    base = base_url.rstrip('/')
    return [f"{base}/agent/book_finder", f"{base}/api/agent/book_finder"]


def download_book(base_url: str, book_name: str, output_dir: str = "."):
    """Download ebook and return local path plus decoded text if text content."""
    params = {"book_name": book_name, "inline": "true"}

    resp = None
    for url in _resolve_agent_urls(base_url):
        try:
            temp = requests.get(url, params=params, stream=True)
            if temp.status_code == 200:
                resp = temp
                break
            if temp.status_code != 404:
                temp.raise_for_status()
        except requests.RequestException:
            continue

    if resp is None or resp.status_code != 200:
        raise RuntimeError(f"API error: no agent/book_finder endpoint available at {base_url}")

    content_disp = resp.headers.get("content-disposition", "")
    filename = None
    if "filename=" in content_disp:
        filename = content_disp.split("filename=")[-1].strip('"')

    if not filename:
        filename = f"{book_name.replace(' ', '_')}.bin"

    out_path = Path(output_dir) / filename
    out_path.parent.mkdir(parents=True, exist_ok=True)

    raw_data = bytearray()
    for chunk in resp.iter_content(chunk_size=8192):
        if chunk:
            raw_data.extend(chunk)

    with out_path.open("wb") as f:
        f.write(raw_data)

    text_content = None
    try:
        text_content = raw_data.decode("utf-8")
    except UnicodeDecodeError:
        # attempt latin-1 fallback and if still fails, leave None
        try:
            text_content = raw_data.decode("latin-1")
        except UnicodeDecodeError:
            text_content = None

    return str(out_path), text_content


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Agent to find a book by name and download it.")
    parser.add_argument("--book", required=True, help="Partial or full book name to search")
    parser.add_argument("--url", default="http://127.0.0.1:8000", help="Base URL of the MCP server")
    parser.add_argument("--out", default=".", help="Output directory")
    args = parser.parse_args()

    try:
        best_match = find_best_book(args.url, args.book)
        print(f"Best match found: {best_match}")
        saved_path, text_content = download_book(args.url, best_match, args.out)
        print(f"Downloaded book to: {saved_path}")
        if text_content is not None:
            print("\n--- Text content preview (first 500 chars) ---")
            print(text_content[:500])
            print("\n--- End preview ---")
        else:
            print("Text content not available (binary/non-text file or cannot decode).")
    except Exception as e:
        print(f"Failed: {e}")
        raise
