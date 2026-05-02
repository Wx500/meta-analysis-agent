"""Base searcher interface + SearchOrchestrator with rate limiting and caching."""

from __future__ import annotations

import time
from abc import ABC, abstractmethod
from typing import Optional

import httpx
from rich.progress import Progress, SpinnerColumn, TextColumn

from meta_agent.utils.cache import APICache
from meta_agent.utils.logger import log
from meta_agent.utils.models import Citation, SearchResult, SourceDB


class BaseSearcher(ABC):
    """Abstract base for database-specific searchers."""

    source_db: SourceDB
    base_url: str = ""
    rate_limit: float = 0.35          # seconds between requests

    def __init__(self, email: str = "", api_key: str = "", cache: APICache | None = None) -> None:
        self.email = email
        self.api_key = api_key
        self._cache = cache or APICache()
        self._last_request = 0.0
        self._client: Optional[httpx.Client] = None

    @property
    def client(self) -> httpx.Client:
        if self._client is None:
            self._client = httpx.Client(
                timeout=httpx.Timeout(30.0),
                headers={"User-Agent": f"MetaAgent/0.1 (mailto:{self.email})"},
                follow_redirects=True,
            )
        return self._client

    def _respect_rate_limit(self) -> None:
        elapsed = time.monotonic() - self._last_request
        if elapsed < self.rate_limit:
            time.sleep(self.rate_limit - elapsed)
        self._last_request = time.monotonic()

    def _get(self, url: str, params: dict | None = None) -> str:
        cached = self._cache.get(url, params)
        if cached is not None:
            return cached
        self._respect_rate_limit()
        resp = self.client.get(url, params=params)
        resp.raise_for_status()
        self._cache.set(url, resp.text, params)
        return resp.text

    def _post(self, url: str, data: dict | None = None) -> str:
        self._respect_rate_limit()
        resp = self.client.post(url, data=data)
        resp.raise_for_status()
        return resp.text

    @abstractmethod
    def search(self, query: str, max_results: int = 100) -> list[Citation]:
        """Execute search and return standardized citations."""

    @abstractmethod
    def fetch_details(self, source_ids: list[str]) -> list[Citation]:
        """Fetch detailed records by source-specific IDs."""

    def close(self) -> None:
        if self._client is not None:
            self._client.close()
            self._client = None


class SearchOrchestrator:
    """Runs queries across multiple databases and aggregates results."""

    _SEARCHERS: dict[SourceDB, type[BaseSearcher]] = {}

    def __init__(self, email: str = "", api_keys: dict[str, str] | None = None) -> None:
        self.email = email
        self.api_keys = api_keys or {}

    def _get_searcher(self, db: SourceDB) -> BaseSearcher:
        key = self.api_keys.get(db.value, "")
        if db == SourceDB.PUBMED:
            from meta_agent.search.pubmed import PubMedSearcher
            return PubMedSearcher(email=self.email, api_key=key)
        if db == SourceDB.CLINICALTRIALS:
            from meta_agent.search.clinicaltrials import ClinicalTrialsSearcher
            return ClinicalTrialsSearcher(email=self.email, api_key=key)
        if db == SourceDB.CNKI:
            from meta_agent.search.cnki import CNKISearcher
            return CNKISearcher(email=self.email)
        if db == SourceDB.EMBASE:
            from meta_agent.search.embase import EmbaseSearcher
            return EmbaseSearcher(email=self.email)
        if db == SourceDB.COCHRANE:
            from meta_agent.search.cochrane import CochraneSearcher
            return CochraneSearcher(email=self.email)
        raise ValueError(f"Unknown database: {db}")

    def search(
        self, query: str, databases: list[SourceDB], max_results: int = 100
    ) -> SearchResult:
        from datetime import date

        all_records: list[Citation] = []
        per_db_counts: dict[str, int] = {}

        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            transient=False,
        ) as progress:
            for db in databases:
                desc = f"Searching [bold]{db.value}[/bold]..."
                task = progress.add_task(desc, total=None)
                try:
                    searcher = self._get_searcher(db)
                    records = searcher.search(query, max_results)
                    all_records.extend(records)
                    per_db_counts[db.value] = len(records)
                    log.info("  %s: %d hits", db.value, len(records))
                except Exception as exc:
                    log.error("  %s: failed — %s", db.value, exc)
                    per_db_counts[db.value] = 0
                finally:
                    progress.remove_task(task)

        return SearchResult(
            query=query,
            databases=databases,
            date_searched=date.today(),
            total_hits=len(all_records),
            records=all_records,
            per_db_counts=per_db_counts,
        )
