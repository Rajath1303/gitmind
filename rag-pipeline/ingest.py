from fetcher import fetch_all
from chunker import parse_and_chunk
from vectorstore import store, clear_table


def ingest(owner: str, repo: str, clear: bool = False) -> dict:

    print(f"\nIngesting {owner}/{repo}")

    if clear:
        print("Clearing existing collection...")
        clear_table()
    print("\n[1/3] Fetching from GitHub...")
    raw_items = fetch_all(owner, repo)
    print(f"  Total raw items: {len(raw_items)}")
    print("\n[2/3] Parsing and chunking...")
    chunks = parse_and_chunk(raw_items)
    print(chunks[:5])
    print(f"  Total chunks: {len(chunks)}")
    print("\n[3/3] Embedding and storing...")
    stored = store(chunks)

    summary = {
        "repo":         f"{owner}/{repo}",
        "raw_items":    len(raw_items),
        "chunks_stored": stored,
    }

    print(f"\n=== Done! {stored} chunks indexed for {owner}/{repo} ===\n")
    return summary


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 3:
        print("Usage: python ingest.py <owner> <repo> [--clear]")
        sys.exit(1)

    owner = sys.argv[1]
    repo  = sys.argv[2]
    clear = "--clear" in sys.argv

    result = ingest(owner, repo, clear=clear)
    print(result)