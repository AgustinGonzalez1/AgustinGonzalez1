"""Decides which language and framework every changed file counts toward.

Each line belongs to exactly one language and to at most one framework.
"""
import re

LANGUAGE_BY_EXT = {
    "js": "JavaScript", "mjs": "JavaScript", "cjs": "JavaScript", "jsx": "JavaScript",
    "ts": "TypeScript", "tsx": "TypeScript", "mts": "TypeScript", "cts": "TypeScript",
    "py": "Python", "vue": "Vue", "astro": "Astro", "svelte": "Svelte",
    "html": "HTML", "ejs": "HTML", "handlebars": "HTML", "hbs": "HTML",
    "css": "CSS", "scss": "CSS", "sass": "CSS", "less": "CSS",
    "sh": "Shell", "bash": "Shell", "bat": "Shell", "ps1": "Shell",
    "sql": "SQL", "prisma": "SQL", "php": "PHP", "java": "Java", "kt": "Kotlin",
    "go": "Go", "rs": "Rust", "rb": "Ruby", "c": "C", "h": "C", "cpp": "C++",
    "cs": "C#", "dart": "Dart", "swift": "Swift", "lua": "Lua",
}

# Installed, compiled or generated files: nobody typed these lines.
_IGNORED = re.compile(
    r"(^|/)(node_modules|bower_components|vendor|vendors|third_party|dist|build|out|coverage|"
    r"\.next|\.nuxt|\.astro|\.output|\.svelte-kit|\.vercel|\.vite|\.cache|\.yarn|"
    r"venv|\.venv|env|site-packages|__pycache__|\.wwebjs_[^/]*)/"
    r"|\.min\.(js|css)$|\.bundle\.(js|css)$|[.-][0-9a-f]{8,}\.(js|css)$|\.d\.ts$"
    r"|(^|/)(sw|workbox-[^/]*)\.js$"
    r"|(^|/)cache/[^/]+\.json$|(^|/)(dark|light)_mode\.svg$"  # what this project generates
    # Libraries pasted into the repo by hand.
    r"|(^|/)(primeicons|bootstrap|jquery|swiper|normalize|animate|aos|sweetalert2?|toastify|font-?awesome|all)"
    r"([.-][^/]*)?\.(js|css)$",
    re.IGNORECASE,
)

COLORS = {
    "JavaScript": "#f1e05a", "TypeScript": "#3178c6", "Python": "#ffb86c", "Vue": "#41b883",
    "Astro": "#ff7ad9", "Svelte": "#ff3e00", "HTML": "#e34c26", "CSS": "#a371f7",
    "Shell": "#89e051", "SQL": "#e38c00", "PHP": "#777bb4", "Java": "#b07219",
    "Kotlin": "#a97bff", "Go": "#00add8", "Rust": "#dea584", "Ruby": "#cc342d",
    "C": "#8b8b8b", "C++": "#f34b7d", "C#": "#178600", "Dart": "#00b4ab",
    "Swift": "#f05138", "Lua": "#5b5bd6",
    "Frappe": "#b5796a", "Vue.js": "#41b883", "Nuxt": "#00dc82", "React": "#61dafb",
    "Next.js": "mono", "Remix": "#8b8b8b", "Gatsby": "#663399", "SvelteKit": "#ff3e00",
    "Angular": "#dd0031", "Express": "#a3d139", "Fastify": "#8b8b8b", "NestJS": "#e0234e",
    "Django": "#44b78b", "Flask": "#8b8b8b", "FastAPI": "#009688",
    "Other": "#6e7681",
}

# Dependency name -> framework, most specific first: a Next.js project also
# depends on React, but its lines should be counted once, as Next.js.
NODE_FRAMEWORKS = [
    ("next", "Next.js"), ("nuxt", "Nuxt"), ("nuxt3", "Nuxt"), ("@sveltejs/kit", "SvelteKit"),
    ("@remix-run/react", "Remix"), ("gatsby", "Gatsby"), ("astro", "Astro"),
    ("@angular/core", "Angular"), ("vue", "Vue.js"), ("react", "React"), ("svelte", "Svelte"),
    ("@nestjs/core", "NestJS"), ("fastify", "Fastify"), ("express", "Express"),
]
PYTHON_FRAMEWORKS = [("frappe", "Frappe"), ("django", "Django"), ("fastapi", "FastAPI"), ("flask", "Flask")]

# File types that only make sense inside one family of frameworks.
_FAMILY = {
    "vue": ("Nuxt", "Vue.js"),
    "astro": ("Astro",),
    "svelte": ("SvelteKit", "Svelte"),
    "jsx": ("Next.js", "Remix", "Gatsby", "React"),
    "tsx": ("Next.js", "Remix", "Gatsby", "React"),
}
_SCRIPT_EXTS = {"js", "mjs", "cjs", "ts", "mts", "cts"}


_LOCKFILE = re.compile(
    r"(^|/)(package-lock\.json|npm-shrinkwrap\.json|yarn\.lock|pnpm-lock\.ya?ml|bun\.lockb?|"
    r"poetry\.lock|uv\.lock|Pipfile\.lock|composer\.lock)$"
)

# Buckets for lines that belong to no language.
TEXT = "~text"  # docs, data and config: in the totals, not in the percentages
GENERATED = "~generated"  # lockfiles, builds, libraries: not counted by default


def is_ignored(path):
    return bool(_IGNORED.search(path) or _LOCKFILE.search(path))


def _ext(path):
    name = path.rsplit("/", 1)[-1]
    return name.rsplit(".", 1)[-1].lower() if "." in name else ""


def language_of(path):
    """Language of a source file, or the bucket its lines go to."""
    return GENERATED if is_ignored(path) else LANGUAGE_BY_EXT.get(_ext(path), TEXT)


def node_frameworks(manifest):
    if not isinstance(manifest, dict):
        return []
    deps = {}
    for key in ("dependencies", "devDependencies", "peerDependencies"):
        if isinstance(manifest.get(key), dict):
            deps.update(manifest[key])
    return [name for package, name in NODE_FRAMEWORKS if package in deps]


def python_frameworks(text):
    """Frameworks named as a requirement in requirements.txt / pyproject.toml."""
    return [
        name for package, name in PYTHON_FRAMEWORKS
        if re.search(rf"^\s*[\"']?{package}(\[[^\]]*\])?[\"']?\s*([=<>~!;,].*)?$", text, re.I | re.M)
    ]


class FrameworkMap:
    """Knows which frameworks are declared in which folder of a repo."""

    def __init__(self, node=None, python=None, is_frappe=False):
        self.node = node or {}
        self.python = python or {}
        self.is_frappe = is_frappe

    @staticmethod
    def _nearest(by_folder, path):
        folder = path
        while folder:
            folder = folder.rpartition("/")[0]
            if by_folder.get(folder):
                return by_folder[folder]
        return []

    def framework_of(self, path):
        ext = _ext(path)
        if ext in _FAMILY:
            family = _FAMILY[ext]
            declared = self._nearest(self.node, path)
            return next((name for name in declared if name in family), family[-1])
        if ext == "py":
            if self.is_frappe:
                return "Frappe"
            return next(iter(self._nearest(self.python, path)), None)
        if ext in _SCRIPT_EXTS:
            if self.is_frappe:
                # package.json says nothing about desk scripts: go by the folder.
                if re.search(r"/[^/]*vue[^/]*/", path, re.IGNORECASE):
                    return "Vue.js"
                if re.search(r"/(doctype|report|page)/|/public/js/", path):
                    return "Frappe"
            declared = self._nearest(self.node, path)
            return declared[0] if declared else ("Frappe" if self.is_frappe else None)
        return None
