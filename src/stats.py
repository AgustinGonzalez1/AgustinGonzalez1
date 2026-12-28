"""Profile-level numbers: which repos exist, stars, followers, account age."""
import calendar
import datetime as dt

PROFILE_QUERY = """
query {
  viewer {
    id
    login
    createdAt
    followers { totalCount }
    pullRequests { totalCount }
    mergedPullRequests: pullRequests(states: MERGED) { totalCount }
    repositories(ownerAffiliations: [OWNER]) { totalCount }
  }
}
"""

CONTRIBUTIONS_QUERY = """
query ($from: DateTime!, $to: DateTime!) {
  viewer { contributionsCollection(from: $from, to: $to) {
    contributionCalendar { totalContributions }
  } }
}
"""

_REPO_FIELDS = """
  pageInfo { hasNextPage endCursor }
  nodes {
    id
    nameWithOwner
    isFork
    stargazerCount
    owner { login }
    defaultBranchRef { target { ... on Commit {
      oid
      history(first: 1, author: {id: $author}) { totalCount nodes { oid } }
    } } }
  }
"""

# Own repos plus every org/collaborator repo the token can see.
MEMBER_REPOS_QUERY = """
query ($author: ID!, $after: String) {
  viewer {
    repos: repositories(
      first: 25, after: $after
      affiliations: [OWNER, COLLABORATOR, ORGANIZATION_MEMBER]
      ownerAffiliations: [OWNER, COLLABORATOR, ORGANIZATION_MEMBER]
    ) { %s }
  }
}
""" % _REPO_FIELDS

# Repos of other people with recent commits (e.g. open source).
CONTRIBUTED_REPOS_QUERY = """
query ($author: ID!, $after: String) {
  viewer {
    repos: repositoriesContributedTo(first: 25, after: $after, contributionTypes: [COMMIT]) { %s }
  }
}
""" % _REPO_FIELDS


def collect_repos(api, author_id):
    """Every repo the user may have committed to, with how many of its commits
    are theirs and which one is the latest."""
    repos = {}
    for query in (MEMBER_REPOS_QUERY, CONTRIBUTED_REPOS_QUERY):
        after = None
        while True:
            block = api.graphql(query, {"author": author_id, "after": after})["viewer"]["repos"]
            for node in block["nodes"]:
                target = (node["defaultBranchRef"] or {}).get("target") or {}
                history = target.get("history") or {"totalCount": 0, "nodes": []}
                repos[node["id"]] = {
                    "id": node["id"],
                    "nameWithOwner": node["nameWithOwner"],
                    "owner": node["owner"]["login"],
                    "isFork": node["isFork"],
                    "stars": node["stargazerCount"],
                    "branch_oid": target.get("oid"),
                    "count": history["totalCount"],
                    "head": history["nodes"][0]["oid"] if history["nodes"] else None,
                }
            if not block["pageInfo"]["hasNextPage"]:
                break
            after = block["pageInfo"]["endCursor"]
    return list(repos.values())


def collect_contributions(api, created, now):
    """(all time, last 12 months), the same numbers as the green calendar:
    commits, pull requests, reviews and issues, private ones included."""

    def count(start, end):
        data = api.graphql(CONTRIBUTIONS_QUERY, {"from": start.isoformat(), "to": end.isoformat()})
        return data["viewer"]["contributionsCollection"]["contributionCalendar"]["totalContributions"]

    # The API accepts at most one year per request.
    total = sum(
        count(
            dt.datetime(year, 1, 1, tzinfo=dt.timezone.utc),
            min(now, dt.datetime(year, 12, 31, 23, 59, 59, tzinfo=dt.timezone.utc)),
        )
        for year in range(created.year, now.year + 1)
    )
    return total, count(now - dt.timedelta(days=365), now)


def account_age(created, today):
    """Calendar-accurate '4 years, 13 days' between two dates."""
    months = (today.year - created.year) * 12 + today.month - created.month
    if today.day < created.day:
        months -= 1
    year, month = divmod(created.year * 12 + created.month - 1 + months, 12)
    month += 1
    anniversary = created.replace(
        year=year, month=month, day=min(created.day, calendar.monthrange(year, month)[1])
    )
    amounts = [(months // 12, "year"), (months % 12, "month"), ((today - anniversary).days, "day")]
    return ", ".join(f"{n} {unit}{'' if n == 1 else 's'}" for n, unit in amounts if n) or "0 days"
