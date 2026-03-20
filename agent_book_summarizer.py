import argparse
import requests


def summarize_book(base_url: str, ebook_name: str):
    url = f"{base_url.rstrip('/')}/agent/book_summarizer"
    params = {"ebook_name": ebook_name}
    resp = requests.get(url, params=params)
    resp.raise_for_status()
    return resp.json()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Agent to summarize a book from the ebook service.")
    parser.add_argument("--book", required=True, help="Exact filename of the ebook in ebooks/")
    parser.add_argument("--url", default="http://127.0.0.1:8000", help="Base URL of the MCP server")
    args = parser.parse_args()

    try:
        result = summarize_book(args.url, args.book)
        print(f"Book: {result['ebook_name']}")
        print(f"Words in summary: {result['summary_words']}/{result['max_words']}")
        print("--- Summary ---")
        print(result['summary'])
    except requests.HTTPError as e:
        print(f"Request failed: {e.response.status_code} {e.response.text}")
    except Exception as e:
        print(f"Error: {e}")
