"""Embase searcher — stub implementation.

Embase (Elsevier) requires an institutional subscription and uses the
Elsevier API platform. This stub outlines the expected interface.
"""

from __future__ import annotations

from meta_agent.search.base import BaseSearcher
from meta_agent.utils.logger import log
from meta_agent.utils.models import Citation, SourceDB


class EmbaseSearcher(BaseSearcher):
    """Embase searcher stub — requires institutional Elsevier API key.

    To enable:
    1. Obtain an Elsevier API key with Embase access via your institution.
    2. Set the API key as EMBASE_API_KEY environment variable.
    3. Implement _search_elsevier() using the Elsevier Scopus/Embase REST API.
       Base URL: https://api.elsevier.com/content/search/embase
    """

    source_db = SourceDB.EMBASE
    base_url = "https://api.elsevier.com/content/search/embase"
    rate_limit = 1.0

    def search(self, query: str, max_results: int = 100) -> list[Citation]:
        """Stub — returns empty list."""
        log.warning(
            "Embase searcher is a stub. Obtain an Elsevier API key and implement "
            "the search via https://api.elsevier.com/content/search/embase."
        )
        return []

    def fetch_details(self, source_ids: list[str]) -> list[Citation]:
        """Stub — returns empty list."""
        return []
