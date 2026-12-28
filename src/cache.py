"""Small JSON cache helpers used to avoid re-scanning unchanged data on every run."""
import json
import os

CACHE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "cache")


def _path(name):
    return os.path.join(CACHE_DIR, name)


def load(name, default=None):
    path = _path(name)
    if not os.path.exists(path):
        return default
    with open(path, "r", encoding="utf-8") as f:
        try:
            return json.load(f)
        except json.JSONDecodeError:
            return default


def save(name, data):
    os.makedirs(CACHE_DIR, exist_ok=True)
    path = _path(name)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, sort_keys=True, ensure_ascii=False)
        f.write("\n")


def save_commits(name, data):
    """Same as save(), one commit per line: compact, and diffs stay readable."""
    os.makedirs(CACHE_DIR, exist_ok=True)
    repos = []
    for repo_id, repo in sorted(data["repos"].items()):
        commits = ",\n".join(
            f"{json.dumps(oid)}:{json.dumps(counts, sort_keys=True, separators=(',', ':'))}"
            for oid, counts in sorted(repo["commits"].items())
        )
        repos.append(
            f'{json.dumps(repo_id)}:{{"head":{json.dumps(repo["head"])},"count":{repo["count"]},'
            f'"commits":{{\n{commits}\n}}}}'
        )
    tmp = _path(name) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(f'{{"_version":{data["_version"]},"repos":{{\n' + ",\n".join(repos) + "\n}}\n")
    os.replace(tmp, _path(name))  # never leave a half-written cache behind
