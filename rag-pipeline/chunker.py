from langchain_text_splitters import RecursiveCharacterTextSplitter
from config import CHUNK_SIZE, CHUNK_OVERLAP


def parse(item: dict) -> dict:
    t = item["type"]

    if t == "source_file":
        return {
            "text": f"File: {item['path']}\n\n{item['content']}",
            "metadata": {
                "type":   "source_file",
                "path":   item["path"],
                "source": item["path"],
            }
        }

    elif t == "pull_request":
        text = f"PR #{item['number']}: {item['title']}\n\n{item['body']}"
        return {
            "text": text,
            "metadata": {
                "type":   "pull_request",
                "number": str(item["number"]),
                "title":  item["title"],
                "state":  item["state"],
                "source": f"PR #{item['number']}",
            }
        }

    elif t == "issue":
        text = f"Issue #{item['number']}: {item['title']}\n\n{item['body']}"
        return {
            "text": text,
            "metadata": {
                "type":   "issue",
                "number": str(item["number"]),
                "title":  item["title"],
                "state":  item["state"],
                "source": f"Issue #{item['number']}",
            }
        }

    elif t == "commit":
        text = f"Commit {item['sha']} by {item['author']}:\n{item['message']}"
        return {
            "text": text,
            "metadata": {
                "type":   "commit",
                "sha":    item["sha"],
                "author": item["author"],
                "source": f"Commit {item['sha']}",
            }
        }

    raise ValueError(f"Unknown item type: {t}")


def chunk(parsed_item: dict) -> list[dict]:
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
    )

    pieces = splitter.split_text(parsed_item["text"])
    return [
        {
            "text":     piece,
            "metadata": parsed_item["metadata"],
        }
        for piece in pieces
        if piece.strip()    # skip empty chunks
    ]


def parse_and_chunk(items: list[dict]) -> list[dict]:
    all_chunks = []
    for item in items:
        try:
            parsed = parse(item)
            all_chunks.extend(chunk(parsed))
        except Exception as e:
            print(f"  Skipping item ({item.get('type')}) — {e}")
    return all_chunks