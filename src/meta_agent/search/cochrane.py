"""Cochrane Library searcher — stub implementation.

The Cochrane Library (Wiley) provides a REST API for subscribers.
The Cochrane Central Register of Controlled Trials (CENTRAL) is the
primary source for systematic reviews.

API: https://www.cochranelibrary.com/api
"""

from __future__ import annotations

from meta_agent.search.base import BaseSearcher
from meta_agent.utils.logger import log
from meta_agent.utils.models import Citation, SourceDB


class CochraneSearcher(BaseSearcher):
    """Cochrane Library searcher stub — requires Wiley/Cochrane API access.

    To enable:
    1. Register for Cochrane Library API access via Wiley.
    2. Set COCHRANE_API_KEY environment variable.
    3. Implement search via https://www.cochranelibrary.com/api/search.
    """

    source_db = SourceDB.COCHRANE
    base_url = "https://www.cochranelibrary.com/api"
    rate_limit = 1.0

    def search(self, query: str, max_results: int = 100) -> list[Citation]:
        """Stub — returns empty list."""
        log.warning(
            "Cochrane searcher is a stub. Register for API access at "
            "https://www.cochranelibrary.com and implement the search endpoint."
        )
        return []

    def fetch_details(self, source_ids: list[str]) -> list[Citation]:
        """Stub — returns empty list."""
        return []
