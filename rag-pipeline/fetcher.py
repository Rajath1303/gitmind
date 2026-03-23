import base64
import requests
from config import GITHUB_TOKEN, ALL_EXTENSIONS, SKIP_EXTENSIONS, SKIP_PATHS, MAX_FILE_SIZE

HEADERS = {"Authorization": f"Bearer {GITHUB_TOKEN}"}


def should_index(path: str, size: int = 0) -> bool:
    if size > MAX_FILE_SIZE:
        return False
    if any(path.startswith(skip) for skip in SKIP_PATHS):
        return False
    if any(path.endswith(skip) for skip in SKIP_EXTENSIONS):
        return False
    return any(path.endswith(ext) for ext in ALL_EXTENSIONS)


def fetch_source_files(owner: str, repo: str) -> list[dict]:
    print(f"  Fetching file tree for {owner}/{repo}...")
    url = f"https://api.github.com/repos/{owner}/{repo}/git/trees/HEAD?recursive=1"
    resp = requests.get(url, headers=HEADERS)
    resp.raise_for_status()
    tree = resp.json().get("tree", [])

    files = []
    for item in tree:
        if item["type"] != "blob":
            continue
        if not should_index(item["path"], item.get("size", 0)):
            continue

        content_url = f"https://api.github.com/repos/{owner}/{repo}/contents/{item['path']}"
        content_resp = requests.get(content_url, headers=HEADERS)
        if content_resp.status_code != 200:
            continue

        try:
            raw = content_resp.json()
            text = base64.b64decode(raw["content"]).decode("utf-8")
        except (UnicodeDecodeError, KeyError):
            continue  # skip binary or malformed files

        files.append({
            "type":    "source_file",
            "path":    item["path"],
            "content": text,
        })

    print(f"  Found {len(files)} source files.")
    return files


def fetch_prs(owner: str, repo: str) -> list[dict]:
    print("  Fetching PRs...")
    url = f"https://api.github.com/repos/{owner}/{repo}/pulls?state=all&per_page=100"
    resp = requests.get(url, headers=HEADERS)
    resp.raise_for_status()

    prs = []
    for pr in resp.json():
        body = (pr.get("body") or "").strip()
        prs.append({
            "type":   "pull_request",
            "number": pr["number"],
            "title":  pr["title"],
            "body":   body,
            "state":  pr["state"],
            "user":   pr["user"]["login"],
        })

    print(f"  Found {len(prs)} PRs.")
    return prs


def fetch_issues(owner: str, repo: str) -> list[dict]:
    print("  Fetching issues...")
    url = f"https://api.github.com/repos/{owner}/{repo}/issues?state=all&per_page=100"
    resp = requests.get(url, headers=HEADERS)
    resp.raise_for_status()

    issues = []
    for issue in resp.json():
        if "pull_request" in issue:
            continue  # skip PRs that appear in issues endpoint
        body = (issue.get("body") or "").strip()
        issues.append({
            "type":   "issue",
            "number": issue["number"],
            "title":  issue["title"],
            "body":   body,
            "state":  issue["state"],
            "user":   issue["user"]["login"],
        })

    print(f"  Found {len(issues)} issues.")
    return issues


def fetch_commits(owner: str, repo: str) -> list[dict]:
    print("  Fetching commits...")
    url = f"https://api.github.com/repos/{owner}/{repo}/commits?per_page=100"
    resp = requests.get(url, headers=HEADERS)
    resp.raise_for_status()

    commits = []
    for commit in resp.json():
        message = commit["commit"]["message"].strip()
        commits.append({
            "type":    "commit",
            "sha":     commit["sha"][:7],
            "message": message,
            "author":  commit["commit"]["author"]["name"],
        })

    print(f"  Found {len(commits)} commits.")
    return commits


def fetch_all(owner: str, repo: str) -> list[dict]:
    return (
        fetch_source_files(owner, repo) +
        fetch_prs(owner, repo) +
        fetch_issues(owner, repo) +
        fetch_commits(owner, repo)
    )