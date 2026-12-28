"""Counts the lines the user wrote, commit by commit and file by file.

Only commits authored by the user are read, and every commit is fetched once:
the result is cached by hash, so a daily run only downloads what is new.

The cache is committed to a public repo and Actions logs are public too, so
repos are identified by their opaque GitHub id and names are never printed.
"""
import base64
import json
from concurrent.futures import ThreadPoolExecutor

import requests

from .classify import GENERATED, TEXT, FrameworkMap, is_ignored, language_of, node_frameworks, python_frameworks
from .github_api import GitHubAPIError

# Bump when classify.py changes, so that old commits get counted again.
CACHE_VERSION = 1
WORKERS = 6  # GitHub asks to stay under ~15 requests/second
MAX_FILE_PAGES = 10

HISTORY_QUERY = """
query ($id: ID!, $author: ID!, $after: String) {
  node(id: $id) {
    ... on Repository {
      defaultBranchRef { target { ... on Commit {
        history(first: 100, after: $after, author: {id: $author}) {
          pageInfo { hasNextPage endCursor }
          nodes { oid parents { totalCount } }
        }
      } } }
    }
  }
}
"""


def _authored_commits(api, repo_id, author_id):
    """Hashes of the user's commits, without merges (they repeat other commits)."""
    oids, after = [], None
    while True:
        data = api.graphql(HISTORY_QUERY, {"id": repo_id, "author": author_id, "after": after})
        history = data["node"]["defaultBranchRef"]["target"]["history"]
        oids += [n["oid"] for n in history["nodes"] if n["parents"]["totalCount"] < 2]
        if not history["pageInfo"]["hasNextPage"]:
            return oids
        after = history["pageInfo"]["endCursor"]


def _framework_map(api, full_name, branch_oid):
    tree = api.rest_get(f"/repos/{full_name}/git/trees/{branch_oid}", params={"recursive": "1"}) or {}
    node, python = {}, {}
    is_frappe = False
    for entry in tree.get("tree", []):
        path = entry["path"]
        folder, _, filename = path.rpartition("/")
        if entry["type"] != "blob" or is_ignored(path):
            continue
        if filename == "modules.txt" and folder.count("/") == 0:
            is_frappe = True  # every Frappe app ships <app>/modules.txt
        if filename not in ("package.json", "requirements.txt", "pyproject.toml"):
            continue
        blob = api.rest_get(f"/repos/{full_name}/git/blobs/{entry['sha']}")
        text = base64.b64decode(blob["content"]).decode("utf-8", "replace") if blob else ""
        if filename == "package.json":
            try:
                node[folder] = node_frameworks(json.loads(text))
            except ValueError:
                continue
        else:
            python[folder] = python.get(folder, []) + python_frameworks(text)
    return FrameworkMap(node, python, is_frappe)


def _commit_files(api, full_name, oid):
    files = []
    for page in range(1, MAX_FILE_PAGES + 1):
        commit = api.rest_get(f"/repos/{full_name}/commits/{oid}", params={"per_page": 300, "page": page})
        if commit is None:
            raise GitHubAPIError("commit not found")
        batch = commit.get("files", [])
        files += [(f["filename"], f["additions"], f["deletions"]) for f in batch]
        if len(batch) < 300:
            break
    return files


def count_lines(files, frameworks):
    """[(path, added, deleted)] -> {"Language|Framework": [added, deleted]}

    Lines without a language are kept under their own bucket, so changing what
    the totals include doesn't require downloading every commit again."""
    counts = {}
    for path, added, deleted in files:
        language = language_of(path)
        if not (added or deleted):
            continue
        framework = "" if language in (TEXT, GENERATED) else frameworks.framework_of(path) or ""
        entry = counts.setdefault(f"{language}|{framework}", [0, 0])
        entry[0] += added
        entry[1] += deleted
    return counts


def _scan_repo(api, repo, author_id, known, pool):
    oids = _authored_commits(api, repo["id"], author_id)
    commits = {oid: known[oid] for oid in oids if oid in known}
    missing = [oid for oid in oids if oid not in known]
    if missing:
        name = repo["nameWithOwner"]
        frameworks = _framework_map(api, name, repo["branch_oid"])
        results = pool.map(lambda oid: count_lines(_commit_files(api, name, oid), frameworks), missing)
        commits.update(zip(missing, results))
    return commits, len(missing)


def scan_commits(api, author_id, repos, cached, save):
    """Returns {repo id: {"head", "count", "commits"}}. `save` is called after
    each updated repo, so an interrupted run resumes where it stopped."""
    known_repos = cached.get("repos", {}) if cached.get("_version") == CACHE_VERSION else {}
    # A repo we can no longer see keeps its last counts: the work was still done.
    result = dict(known_repos)
    pending = []
    for repo in repos:
        old = known_repos.get(repo["id"])
        if not repo["count"]:
            result.pop(repo["id"], None)
        elif not old or (old["head"], old["count"]) != (repo["head"], repo["count"]):
            pending.append(repo)
    print(f"[scan] {len(repos)} repos, {len(pending)} with new commits")

    failed = 0
    with ThreadPoolExecutor(WORKERS) as pool:
        for repo in pending:
            known = known_repos.get(repo["id"], {}).get("commits", {})
            try:
                commits, new = _scan_repo(api, repo, author_id, known, pool)
            except (GitHubAPIError, requests.RequestException) as exc:
                failed += 1
                # Error messages carry the repo URL, so only log their type.
                print(f"[scan] WARNING: a repo could not be read ({type(exc).__name__}), keeping old data")
                continue
            result[repo["id"]] = {"head": repo["head"], "count": repo["count"], "commits": commits}
            save({"_version": CACHE_VERSION, "repos": result})
            print(f"[scan] {new} new commits counted")

    if failed and any(r["id"] not in result for r in pending):
        raise GitHubAPIError("some repos have never been read; not publishing incomplete numbers")
    return result


def _shares(weights, top_n):
    """The `top_n` biggest as percentages with one decimal, plus "Other" for
    the rest. They always add up to exactly 100."""
    total = sum(weights.values())
    if not total:
        return []
    ranked = sorted(weights.items(), key=lambda kv: (-kv[1], kv[0]))
    rows = [{"name": name, "percent": round(lines * 100 / total, 1)} for name, lines in ranked[:top_n]]
    rest = round(100 - sum(r["percent"] for r in rows), 1)
    if len(ranked) > top_n and rest > 0:
        rows.append({"name": "Other", "percent": rest})
    else:
        rows[0]["percent"] = round(rows[0]["percent"] + rest, 1)
    return [r for r in rows if r["percent"] > 0]


def summarize(scanned, excluded_commits=(), count_generated=False, top_technologies=9):
    """Adds everything up, counting a commit once even if several repos have it.

    Languages and frameworks share one ranking without overlapping: a line
    counts for its framework if it has one, and for its language otherwise. So
    a .vue file is Vue.js, and JavaScript means JavaScript without a framework.
    """
    technologies = {}
    added = deleted = 0
    seen = set()
    for repo_id in sorted(scanned):
        for oid, counts in scanned[repo_id]["commits"].items():
            if oid in seen:
                continue
            seen.add(oid)
            if oid in excluded_commits:
                continue
            for key, (plus, minus) in counts.items():
                language, framework = key.split("|")
                if language == GENERATED and not count_generated:
                    continue
                added += plus
                deleted += minus
                if language not in (TEXT, GENERATED):
                    name = framework or language
                    technologies[name] = technologies.get(name, 0) + plus
    return {
        "commits": len(seen),
        "loc_added": added,
        "loc_deleted": deleted,
        "technologies": _shares(technologies, top_technologies),
    }
