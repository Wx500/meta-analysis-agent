"""CNKI (中国知网) searcher — stub implementation.

CNKI does not provide a public REST API. This module provides a structured
stub that downstream users can wire to institutional CNKI access or a
headless-browser scraper (e.g. Playwright + institutional proxy).
"""

from __future__ import annotations

from typing import Optional

from meta_agent.search.base import BaseSearcher
from meta_agent.utils.logger import log
from meta_agent.utils.models import Citation, SourceDB


class CNKISearcher(BaseSearcher):
    """CNKI searcher stub.

    Production use requires institutional access. This stub returns an empty
    result set and logs instructions for wiring a real implementation.
    """

    source_db = SourceDB.CNKI
    base_url = "https://kns.cnki.net/kns8/"
    rate_limit = 1.0

    def search(self, query: str, max_results: int = 100) -> list[Citation]:
        """Stub — returns empty list.

        To enable CNKI search:
        1. Obtain institutional VPN / proxy access to kns.cnki.net.
        2. Implement a Playwright-based scraper that:
           - Navigates to https://kns.cnki.net/kns8/AdvSearch
           - Submits the query via the advanced search form
           - Parses the result table rows into Citation records
           - Handles the pagination / CAPTCHA flow
        3. Or subscribe to the CNKI institutional API (contact: service@cnki.net).
        """
        log.warning(
            "CNKI searcher is a stub. To enable, implement a scraper with "
            "institutional access to kns.cnki.net."
        )
        return []

    def fetch_details(self, source_ids: list[str]) -> list[Citation]:
        """Stub — returns empty list."""
        return []


class CNKIScraper:
    """Reference template for a Playwright-based CNKI scraper.

    This class outlines the expected interface. A real implementation would:
    - Use `playwright` or `selenium` to control a browser.
    - Route traffic through an institutional proxy or VPN.
    - Parse the CNKI search result page HTML.
    """

    def __init__(self, proxy_url: str = "", cookie_string: str = "") -> None:
        self.proxy_url = proxy_url
        self.cookie_string = cookie_string

    def search(self, query: str, max_results: int = 100) -> list[Citation]:
        """Placeholder — override with actual Playwright logic."""
        raise NotImplementedError(
            "Implement CNKI scraping with Playwright + institutional proxy. "
            "See src/meta_agent/search/cnki.py for interface documentation."
        )
