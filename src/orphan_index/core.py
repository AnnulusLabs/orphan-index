"""
orphan-index core — rescue shelter for abandoned good code.

Indexes abandoned open-source projects. Analyzes WHY they died —
maintainer burnout, dependency rot, superseded, funding loss.
Shows which orphaned code contains ideas that never got a fair shot.
"""
from __future__ import annotations

import json
import sqlite3
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

try:
    import requests
    HAS_REQUESTS = True
except ImportError:
    HAS_REQUESTS = False


GITHUB_API = "https://api.github.com"
HEADERS = {"Accept": "application/vnd.github.v3+json"}


@dataclass
class OrphanRepo:
    """An abandoned repository with analysis."""
    full_name: str
    stars: int
    description: str = ""
    language: str = ""
    last_commit: str = ""
    last_release: str = ""
    created_at: str = ""
    open_issues: int = 0
    forks: int = 0
    days_dormant: int = 0
    death_cause: str = ""  # burnout, dependency-rot, superseded, funding, unknown
    has_readme: bool = True
    archived: bool = False
    topics: list[str] = field(default_factory=list)
    rescue_potential: str = ""  # high, medium, low
    url: str = ""


class OrphanIndex:
    """GitHub orphan scanner and analyzer."""

    def __init__(self, db_path: str = "orphan_index.db", token: str = ""):
        self.db_path = db_path
        self.headers = dict(HEADERS)
        if token:
            self.headers["Authorization"] = f"token {token}"
        self._init_db()

    def _init_db(self):
        conn = self._conn()
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("""
            CREATE TABLE IF NOT EXISTS orphans (
                full_name TEXT PRIMARY KEY,
                stars INTEGER,
                description TEXT,
                language TEXT,
                last_commit TEXT,
                last_release TEXT,
                created_at TEXT,
                open_issues INTEGER,
                forks INTEGER,
                days_dormant INTEGER,
                death_cause TEXT,
                has_readme INTEGER,
                archived INTEGER,
                topics TEXT,
                rescue_potential TEXT,
                url TEXT,
                indexed_at TEXT
            )
        """)
        conn.commit()
        conn.close()

    def _conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _gh_get(self, endpoint: str, params: dict = None) -> Optional[dict | list]:
        if not HAS_REQUESTS:
            return None
        url = f"{GITHUB_API}{endpoint}"
        try:
            resp = requests.get(url, headers=self.headers, params=params, timeout=30)
            if resp.status_code == 200:
                return resp.json()
            if resp.status_code == 403:
                reset = resp.headers.get("X-RateLimit-Reset", "0")
                print(f"Rate limited. Resets at {reset}")
                return None
            return None
        except Exception as e:
            print(f"GitHub API error: {e}")
            return None

    def scan_topic(self, topic: str, min_stars: int = 50,
                   dormant_days: int = 365, max_results: int = 100) -> list[OrphanRepo]:
        """Scan GitHub for abandoned repos in a topic."""
        if not HAS_REQUESTS:
            return self._scan_heuristic(topic, min_stars)

        orphans = []
        page = 1
        per_page = min(30, max_results)

        while len(orphans) < max_results:
            params = {
                "q": f"topic:{topic} stars:>={min_stars} pushed:<{self._days_ago(dormant_days)}",
                "sort": "stars",
                "order": "desc",
                "per_page": per_page,
                "page": page,
            }
            data = self._gh_get("/search/repositories", params)
            if not data or "items" not in data:
                break

            for repo in data["items"]:
                orphan = self._analyze_repo(repo, dormant_days)
                if orphan:
                    orphans.append(orphan)
                    self._store(orphan)

            if len(data["items"]) < per_page:
                break
            page += 1
            time.sleep(2)  # rate limit courtesy

        return orphans

    def scan_language(self, language: str, min_stars: int = 50,
                      dormant_days: int = 365, max_results: int = 100) -> list[OrphanRepo]:
        """Scan GitHub for abandoned repos by language."""
        if not HAS_REQUESTS:
            return self._scan_heuristic(language, min_stars)

        orphans = []
        params = {
            "q": f"language:{language} stars:>={min_stars} pushed:<{self._days_ago(dormant_days)}",
            "sort": "stars",
            "order": "desc",
            "per_page": min(30, max_results),
        }
        data = self._gh_get("/search/repositories", params)
        if data and "items" in data:
            for repo in data["items"]:
                orphan = self._analyze_repo(repo, dormant_days)
                if orphan:
                    orphans.append(orphan)
                    self._store(orphan)
        return orphans

    def _analyze_repo(self, repo: dict, dormant_days: int) -> Optional[OrphanRepo]:
        """Analyze a single repo for orphan status."""
        pushed = repo.get("pushed_at", "")
        if not pushed:
            return None

        pushed_dt = datetime.fromisoformat(pushed.replace("Z", "+00:00"))
        now = datetime.now(timezone.utc)
        days = (now - pushed_dt).days

        if days < dormant_days:
            return None

        # Determine death cause
        death_cause = self._diagnose_death(repo, days)
        rescue = self._assess_rescue(repo, days, death_cause)

        return OrphanRepo(
            full_name=repo["full_name"],
            stars=repo.get("stargazers_count", 0),
            description=repo.get("description", "") or "",
            language=repo.get("language", "") or "",
            last_commit=pushed,
            created_at=repo.get("created_at", ""),
            open_issues=repo.get("open_issues_count", 0),
            forks=repo.get("forks_count", 0),
            days_dormant=days,
            death_cause=death_cause,
            has_readme=repo.get("has_wiki", True),
            archived=repo.get("archived", False),
            topics=repo.get("topics", []),
            rescue_potential=rescue,
            url=repo.get("html_url", ""),
        )

    def _diagnose_death(self, repo: dict, days_dormant: int) -> str:
        """Diagnose why a repo died."""
        if repo.get("archived", False):
            return "archived"
        issues = repo.get("open_issues_count", 0)
        forks = repo.get("forks_count", 0)
        stars = repo.get("stargazers_count", 0)

        if issues > stars * 0.5:
            return "maintainer-burnout"
        if forks > stars * 0.3 and days_dormant > 730:
            return "superseded"
        if days_dormant > 1825:  # 5 years
            return "abandoned"
        if issues < 5 and forks < 10:
            return "lost-interest"
        return "unknown"

    def _assess_rescue(self, repo: dict, days: int, cause: str) -> str:
        """Assess rescue potential."""
        stars = repo.get("stargazers_count", 0)
        forks = repo.get("forks_count", 0)

        if cause == "archived":
            return "low"
        if stars > 500 and forks > 50:
            return "high"
        if stars > 100:
            return "medium"
        return "low"

    def _days_ago(self, days: int) -> str:
        dt = datetime.now(timezone.utc)
        from datetime import timedelta
        target = dt - timedelta(days=days)
        return target.strftime("%Y-%m-%d")

    def _store(self, orphan: OrphanRepo):
        conn = self._conn()
        conn.execute("""
            INSERT OR REPLACE INTO orphans
            (full_name, stars, description, language, last_commit, last_release,
             created_at, open_issues, forks, days_dormant, death_cause,
             has_readme, archived, topics, rescue_potential, url, indexed_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (orphan.full_name, orphan.stars, orphan.description, orphan.language,
             orphan.last_commit, orphan.last_release, orphan.created_at,
             orphan.open_issues, orphan.forks, orphan.days_dormant,
             orphan.death_cause, orphan.has_readme, orphan.archived,
             json.dumps(orphan.topics), orphan.rescue_potential, orphan.url,
             datetime.now(timezone.utc).isoformat()))
        conn.commit()
        conn.close()

    def search(self, query: str, limit: int = 20) -> list[dict]:
        conn = self._conn()
        rows = conn.execute(
            """SELECT * FROM orphans
               WHERE full_name LIKE ? OR description LIKE ? OR language LIKE ?
               ORDER BY stars DESC LIMIT ?""",
            (f"%{query}%", f"%{query}%", f"%{query}%", limit)
        ).fetchall()
        conn.close()
        return [dict(r) for r in rows]

    def list_all(self, limit: int = 50, cause: str = "",
                 rescue: str = "") -> list[dict]:
        conn = self._conn()
        q = "SELECT * FROM orphans WHERE 1=1"
        params: list = []
        if cause:
            q += " AND death_cause = ?"
            params.append(cause)
        if rescue:
            q += " AND rescue_potential = ?"
            params.append(rescue)
        q += " ORDER BY stars DESC LIMIT ?"
        params.append(limit)
        rows = conn.execute(q, params).fetchall()
        conn.close()
        return [dict(r) for r in rows]

    def stats(self) -> dict:
        conn = self._conn()
        total = conn.execute("SELECT COUNT(*) FROM orphans").fetchone()[0]
        by_cause = conn.execute(
            "SELECT death_cause, COUNT(*) as cnt FROM orphans GROUP BY death_cause ORDER BY cnt DESC"
        ).fetchall()
        by_rescue = conn.execute(
            "SELECT rescue_potential, COUNT(*) as cnt FROM orphans GROUP BY rescue_potential"
        ).fetchall()
        by_lang = conn.execute(
            "SELECT language, COUNT(*) as cnt FROM orphans GROUP BY language ORDER BY cnt DESC LIMIT 10"
        ).fetchall()
        conn.close()
        return {
            "total_indexed": total,
            "by_death_cause": {r[0]: r[1] for r in by_cause},
            "by_rescue_potential": {r[0]: r[1] for r in by_rescue},
            "top_languages": {r[0]: r[1] for r in by_lang},
        }

    def _scan_heuristic(self, query: str, min_stars: int) -> list[OrphanRepo]:
        """Offline heuristic when no API access."""
        print(f"[heuristic] No GitHub API access. Would scan for '{query}' repos with >{min_stars} stars.")
        return []
