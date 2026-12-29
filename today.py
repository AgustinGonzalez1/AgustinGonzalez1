#!/usr/bin/env python3
"""Generate the GitHub stats card (dark_mode.svg / light_mode.svg) and buttons/.

Usage:
    ACCESS_TOKEN=ghp_xxx python today.py
    python today.py --mock          # render sample data, no API calls / no token needed

See SETUP.md for token scopes and local setup instructions.
"""
import argparse
import datetime as dt
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import requests

from src import cache
from src.github_api import GitHubAPI, GitHubAPIError
from src.scan import scan_commits, summarize
from src.stats import PROFILE_QUERY, account_age, collect_contributions, collect_repos
from src.svg_render import render_button, render_svg

ROOT = os.path.dirname(os.path.abspath(__file__))
TIMEZONE = dt.timezone(dt.timedelta(hours=-3))  # Argentina

# --- Personalize this section for your own profile -------------------------
ROLE = "Full Stack Developer"
LOCATION = "Argentina"
OS_LIST = "Linux, Windows"
IDE = "VSCode"
LANGUAGES_REAL = ["Spanish"]
HOBBY_SOFTWARE = "Web Scraping"
HOBBY_REAL = "Making YouTube videos"
CONTACT_EMAIL = "agus.devvv@gmail.com"
CONTACT_LINKEDIN = "linkedin.com/in/ricardoagustingonzalez"
CONTACT_DISCORD = "agustin.dev"
CONTACT_PORTFOLIO = "www.vulcanis.com.ar"

# Also add lockfiles, builds and copied libraries to "Lines of Code".
COUNT_GENERATED = False

# Commits whose lines shouldn't count, e.g. the "init commit" of a repo that
# starts from a copy of another one that is already counted.
EXCLUDED_COMMITS = {"bcfbb1d7d31e29b5fc1b70bd1440520ec2d3a3be"}
# -----------------------------------------------------------------------------


# File name -> (title, text). README.md links each one to its address.
BUTTONS = {
    "portfolio": ("Portfolio", CONTACT_PORTFOLIO),
    "linkedin": ("LinkedIn", CONTACT_LINKEDIN.replace("linkedin.com/", "")),
    "email": ("Email", CONTACT_EMAIL),
}


def personal_info():
    return {
        "role": ROLE,
        "location": LOCATION,
        "os_list": OS_LIST,
        "ide": IDE,
        "languages_real": LANGUAGES_REAL,
        "hobby_software": HOBBY_SOFTWARE,
        "hobby_real": HOBBY_REAL,
        "contact_discord": CONTACT_DISCORD,
    }


def gather_stats(api):
    viewer = api.graphql(PROFILE_QUERY)["viewer"]
    repos = collect_repos(api, viewer["id"])
    owned = [r for r in repos if r["owner"] == viewer["login"]]
    contributed = [r for r in repos if r["owner"] != viewer["login"] and r["count"]]

    scanned = scan_commits(
        api, viewer["id"], repos,
        cache.load("commits_cache.json", {}),
        lambda data: cache.save_commits("commits_cache.json", data),
    )
    created = dt.datetime.fromisoformat(viewer["createdAt"].replace("Z", "+00:00"))
    contributions, contributions_year = collect_contributions(api, created, dt.datetime.now(dt.timezone.utc))

    return {
        **personal_info(),
        **summarize(scanned, EXCLUDED_COMMITS, COUNT_GENERATED),
        "username": viewer["login"],
        "uptime": account_age(created.astimezone(TIMEZONE).date(), dt.datetime.now(TIMEZONE).date()),
        "repos_owned": viewer["repositories"]["totalCount"],
        "repos_contributed": len(contributed),
        "pull_requests": viewer["pullRequests"]["totalCount"],
        "pull_requests_merged": viewer["mergedPullRequests"]["totalCount"],
        "contributions": contributions,
        "contributions_year": contributions_year,
        "stars": sum(r["stars"] for r in owned if not r["isFork"]),
        "followers": viewer["followers"]["totalCount"],
    }


def mock_stats():
    return {
        **personal_info(),
        "username": "AgustinGonzalez1",
        "uptime": "4 years, 3 months, 12 days",
        "technologies": [
            {"name": "React", "percent": 26.3},
            {"name": "Vue.js", "percent": 20.8},
            {"name": "TypeScript", "percent": 14.2},
            {"name": "JavaScript", "percent": 12.0},
            {"name": "Next.js", "percent": 8.5},
            {"name": "Python", "percent": 6.1},
            {"name": "CSS", "percent": 5.2},
            {"name": "Express", "percent": 3.4},
            {"name": "HTML", "percent": 2.1},
            {"name": "Other", "percent": 1.4},
        ],
        "repos_owned": 42,
        "repos_contributed": 17,
        "pull_requests": 310,
        "pull_requests_merged": 287,
        "contributions": 4980,
        "contributions_year": 1210,
        "stars": 128,
        "commits": 3541,
        "followers": 96,
        "loc_added": 184320,
        "loc_deleted": 62110,
    }


def write_if_changed(path, content):
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            if f.read() == content:
                print(f"[today] {os.path.basename(path)} unchanged, skipping write")
                return False
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    print(f"[today] wrote {os.path.basename(path)}")
    return True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mock", action="store_true", help="use sample data instead of calling the GitHub API")
    args = parser.parse_args()

    if args.mock:
        stats = mock_stats()
    else:
        try:
            api = GitHubAPI()
        except RuntimeError as exc:
            print(f"[today] ERROR: {exc}", file=sys.stderr)
            sys.exit(1)
        try:
            stats = gather_stats(api)
        except (GitHubAPIError, requests.RequestException) as exc:
            print(f"[today] ERROR: {exc}", file=sys.stderr)
            sys.exit(1)

    dark_svg = render_svg(stats, mode="dark")
    light_svg = render_svg(stats, mode="light")

    changed = False
    changed |= write_if_changed(os.path.join(ROOT, "dark_mode.svg"), dark_svg)
    changed |= write_if_changed(os.path.join(ROOT, "light_mode.svg"), light_svg)

    os.makedirs(os.path.join(ROOT, "buttons"), exist_ok=True)
    for position, (name, (label, value)) in enumerate(BUTTONS.items()):
        for mode in ("dark", "light"):
            path = os.path.join(ROOT, "buttons", f"{name}_{mode}.svg")
            changed |= write_if_changed(path, render_button(label, value, position, mode))

    if not args.mock:
        cache.save("last_stats.json", stats)

    if not changed:
        print("[today] No changes detected, nothing new to commit.")


if __name__ == "__main__":
    main()
