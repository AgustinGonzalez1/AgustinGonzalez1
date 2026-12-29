# Setup

Steps to get the stats card generating for real, both locally and in CI.

## 1. Create a Personal Access Token (PAT)

The script needs a token with access to your commit/contribution history,
including private repos (to count private commits and private LOC), stars,
followers, etc. Repos the token can't see are not counted.

1. Go to **GitHub → Settings → Developer settings → Personal access tokens**.
2. You can use either type:
   - **Fine-grained token** (recommended): under *Repository access* choose
     "All repositories" (or at least all repos you want counted), and grant
     these **Repository permissions**:
     - `Contents: Read-only`
     - `Metadata: Read-only`
     And this **Account permission**:
     - `Followers: Read-only` (if offered; otherwise a classic token is
       simpler, see below)
   - **Classic token** (simplest, works reliably with the GraphQL API used
     here): scopes needed:
     - `repo` — full control of private repositories (needed to read
       private repo languages, pushed dates and contributor stats for LOC)
     - `read:user` — read profile info (follower count)
     - `read:org` — needed to count your commits in organization repos

   Classic tokens are the ones documented to work with all the GraphQL
   fields used here (`contributionsCollection`, `repositoriesContributedTo`,
   etc.), so if you hit permission errors with a fine-grained token, switch
   to classic.

3. Set an expiration you're comfortable with (you'll need to rotate the
   secret when it expires — GitHub will email you beforehand).
4. Copy the token now, you won't be able to see it again.

## 2. Add it as a repository secret

1. In `your-username/your-username` go to **Settings → Secrets and
   variables → Actions → New repository secret**.
2. Name: `ACCESS_TOKEN`
3. Value: the token you just copied.
4. Save.

The workflow at `.github/workflows/main.yml` already reads it via
`secrets.ACCESS_TOKEN` and exposes it to `today.py` as the `ACCESS_TOKEN`
environment variable — no further wiring needed.

## 3. Enable Actions on the repo

Since this is your special `username/username` profile repo, Actions is
usually enabled by default, but double check:

**Settings → Actions → General → Actions permissions** → allow actions to
run, and under **Workflow permissions** select **"Read and write
permissions"** (required so the workflow can `git push` the updated SVGs
back to the repo).

## 4. Run it locally to test (Linux)

```bash
cd readme   # this project's folder
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Sanity check the rendering without hitting the GitHub API:
python3 today.py --mock

# Real run, against your account:
export ACCESS_TOKEN=ghp_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
python3 today.py
```

If you're logged in with the GitHub CLI you can skip the token:
`ACCESS_TOKEN=$(gh auth token) python3 today.py`.

This writes `dark_mode.svg`, `light_mode.svg`, `buttons/`,
`cache/commits_cache.json` and `cache/last_stats.json`. Open the SVGs in a browser to check the layout:

```bash
xdg-open dark_mode.svg
```

Run the tests with `python3 -m unittest discover tests`.

### How the numbers are calculated

- **Commits**: commits authored by you on the default branch of every repo the
  token can see (yours, your organizations' and other people's), without
  merges. A commit present in several repos counts once.
- **Lines of Code**: lines added and deleted in those commits, file by file.
  Docs, data and config (Markdown, MDX, JSON, YAML...) count too. Lockfiles,
  builds, minified files and dependencies don't, unless you set
  `COUNT_GENERATED = True` in `today.py`.
- **Contributions**: the number behind GitHub's green calendar: commits, pull
  requests, reviews and issues, private ones included.
- **Pull Requests / Merged**: pull requests you opened, and how many of them
  were merged.
- **Technologies**: share of your added lines of code, languages and
  frameworks together. Each line counts once: for its framework if it has one
  (by file type and the closest `package.json`, `requirements.txt` or
  `pyproject.toml`), and for its language otherwise. So "JavaScript" means
  JavaScript without a framework, and the list adds up to 100%.
- **Contributed**: repos you don't own that have commits of yours.

To leave out a commit that only copies existing code, add its hash to
`EXCLUDED_COMMITS` in `today.py`.

Every commit is downloaded once and cached by hash in
`cache/commits_cache.json`, so daily runs take seconds. If you change the
rules in `src/classify.py`, bump `CACHE_VERSION` in `src/scan.py`: the next
run reads everything again (one API request per commit, several minutes).
The cache identifies repos by GitHub's opaque id, never by name, because this
repo is public.

### Contact buttons

Links inside an SVG don't work in a README, so the contacts are separate
images in `buttons/`. If you change a contact in `today.py`, change its link
in `README.md` too (a test checks they match).

## 5. Push to GitHub

Commit everything (including the `cache/` folder — that's what makes reruns
fast both locally and in Actions) and push to `your-username/your-username`
on the `main` branch. The README embeds the SVGs from that exact path, so
keep the filenames (`dark_mode.svg`, `light_mode.svg`) and branch (`main`)
as-is, or update the URLs in `README.md` if you rename anything.

## 6. Trigger the workflow

- It runs automatically every 6 hours, and on every push that changes the code.
- To run it on demand: **Actions tab → "Update profile stats" → Run
  workflow**.

## Promoting the repo

Once it's live, remember to actually share it (post it, link it from your
other repos' READMEs, etc.) — a generated stats card doesn't get seen on
its own. If you want people to star this repo, ask for it explicitly when
you share it; a repo's README isn't the place for a "please star" banner
since visitors land on your *profile*, not this repo's page.

## Troubleshooting

- **The card stopped updating**: the token behind the `ACCESS_TOKEN` secret
  probably expired (the log says `401`). Create a new one and update the secret.
- **403 / rate limit errors**: the script already retries with backoff and
  sleeps until the rate-limit reset when it hits a hard limit — just let it
  run, or check the Action logs for how long it's sleeping.
- **`ACCESS_TOKEN environment variable is not set`**: the secret name in
  the repo doesn't match, or you forgot to `export ACCESS_TOKEN=...`
  locally.
- **GraphQL permission errors on `contributionsCollection` or
  `repositoriesContributedTo`**: your token is missing scopes — see step 1,
  prefer a classic token with `repo` + `read:user`.
- **Workflow runs but never pushes**: check "Workflow permissions" is set
  to "Read and write" (step 3) — otherwise `git push` fails silently
  as a permissions error in the logs.
