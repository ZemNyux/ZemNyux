import os
import re
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
import requests

TOKEN = os.environ["GH_TOKEN"]
USERNAME = os.environ["GH_USERNAME"]
README_PATH = "README.md"

START_MARKER = "<!--START_SECTION:repo_langs-->"
END_MARKER = "<!--END_SECTION:repo_langs-->"

HEADERS = {
    "Authorization": f"Bearer {TOKEN}",
    "Accept": "application/vnd.github+json",
    "X-GitHub-Api-Version": "2022-11-28",
}


def get_all_repos() -> list[dict]:
    repos = []
    page = 1
    while True:
        resp = requests.get(
            "https://api.github.com/user/repos",
            headers=HEADERS,
            params={"per_page": 100, "page": page, "affiliation": "owner,collaborator,organization_member"},
            timeout=30,
        )
        resp.raise_for_status()
        batch = resp.json()
        if not batch:
            break
        repos.extend(batch)
        page += 1
    return repos


def get_repo_languages(full_name: str) -> dict[str, int]:
    resp = requests.get(
        f"https://api.github.com/repos/{full_name}/languages",
        headers=HEADERS,
        timeout=30,
    )
    if resp.status_code in (403, 404):
        return {}
    resp.raise_for_status()
    return resp.json()


def format_size(num_bytes: int) -> str:
    if num_bytes >= 1024 * 1024:
        return f"{num_bytes / (1024 * 1024):.2f} MiB"
    return f"{num_bytes / 1024:.2f} KiB"


def make_bar(share: float, width: int = 24) -> str:
    filled = round((share / 100.0) * width)
    filled = max(0, min(width, filled))
    return "█" * filled + "░" * (width - filled)


def main() -> None:
    repos = get_all_repos()

    lang_bytes: dict[str, int] = {}
    lang_repos: dict[str, int] = {}

    repos_with_lang_data = 0
    private_count = 0
    forks_count = 0

    for repo in repos:
        if repo.get("private"):
            private_count += 1
        if repo.get("fork"):
            forks_count += 1

        full_name = repo["full_name"]
        langs = get_repo_languages(full_name)
        if langs:
            repos_with_lang_data += 1
            for lang, count in langs.items():
                lang_bytes[lang] = lang_bytes.get(lang, 0) + count
                lang_repos[lang] = lang_repos.get(lang, 0) + 1

    total_bytes = sum(lang_bytes.values())
    sorted_langs = sorted(lang_bytes.items(), key=lambda x: x[1], reverse=True)
    top_10 = sorted_langs[:10]
    other_langs = sorted_langs[10:]
    other_bytes = sum(b for _, b in other_langs)

    lines = [
        "## 🧬 Languages Across My GitHub Repositories",
        "",
        "Top 10 languages across all my GitHub repositories",
        "",
        "| # | Language | Share of code | Distribution | Repositories | Detected size |",
        "|---:|:---|---:|:---|---:|---:|",
    ]

    for idx, (lang, size_bytes) in enumerate(top_10, start=1):
        share = (size_bytes / total_bytes * 100.0) if total_bytes else 0.0
        bar = make_bar(share)
        lines.append(
            f"| {idx} | {lang} | **{share:.2f}%** | `{bar}` | {lang_repos[lang]} | {format_size(size_bytes)} |"
        )

    now_utc = datetime.now(timezone.utc)
    now_sofia = now_utc.astimezone(ZoneInfo("Europe/Sofia"))
    other_share = (other_bytes / total_bytes * 100.0) if total_bytes else 0.0

    lines.extend([
        "",
        f"**Languages/formats found:** {len(sorted_langs)} · "
        f"**Repositories scanned:** {len(repos)} ({repos_with_lang_data} with language data, "
        f"{private_count} private, {forks_count} forks) · "
        f"**Detected code:** {format_size(total_bytes)}. "
        f"**Other {len(other_langs)} languages:** {other_share:.2f}% of detected code.",
        "",
        f"**Last successful refresh:** {now_utc.strftime('%d %b %Y, %H:%M:%S UTC')} · "
        f"{now_sofia.strftime('%d %b %Y, %H:%M:%S %Z')} (Sofia)",
    ])

    block = "\n".join(lines)

    with open(README_PATH, "r", encoding="utf-8") as f:
        readme = f.read()

    pattern = re.compile(
        rf"{re.escape(START_MARKER)}.*?{re.escape(END_MARKER)}",
        re.DOTALL,
    )
    replacement = f"{START_MARKER}\n{block}\n{END_MARKER}"

    if pattern.search(readme):
        new_readme = pattern.sub(replacement, readme)
    else:
        new_readme = readme.rstrip() + f"\n\n{replacement}\n"

    with open(README_PATH, "w", encoding="utf-8") as f:
        f.write(new_readme)


if __name__ == "__main__":
    main()
