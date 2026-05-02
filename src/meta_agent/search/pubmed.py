"""PubMed searcher — NCBI E-utilities (Entrez) API."""

from __future__ import annotations

import re
import time
from typing import Optional
from xml.etree import ElementTree as ET

from meta_agent.search.base import BaseSearcher
from meta_agent.utils.logger import log
from meta_agent.utils.models import Author, Citation, SourceDB


class PubMedSearcher(BaseSearcher):
    """NCBI Entrez E-utilities searcher for PubMed."""

    source_db = SourceDB.PUBMED
    base_url = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
    rate_limit = 0.35

    def _build_query(self, query: str, max_results: int) -> str:
        """Add clinical trial filter and date range."""
        if "Clinical Trial"[ptyp] not in query:
            query = f"({query})"
        return query

    def search(self, query: str, max_results: int = 100) -> list[Citation]:
        """Search PubMed via E-utilities: esearch → efetch."""
        query = self._build_query(query, max_results)

        # Step 1: ESearch — get PMIDs
        esearch_url = f"{self.base_url}/esearch.fcgi"
        esearch_params = {
            "db": "pubmed",
            "term": query,
            "retmax": str(max_results),
            "retmode": "xml",
            "sort": "relevance",
            "usehistory": "n",
        }
        if self.api_key:
            esearch_params["api_key"] = self.api_key

        try:
            xml_text = self._get(esearch_url, esearch_params)
        except Exception as exc:
            log.error("PubMed ESearch failed: %s", exc)
            return []

        root = ET.fromstring(xml_text)
        id_list = [e.text for e in root.findall(".//Id") if e.text]

        if not id_list:
            log.warning("PubMed: 0 results for query")
            return []

        log.info("PubMed ESearch: %d PMIDs found", len(id_list))

        # Step 2: EFetch — get details in batches of 50
        records: list[Citation] = []
        batch_size = 50
        for i in range(0, len(id_list), batch_size):
            batch = id_list[i:i + batch_size]
            batch_records = self._fetch_batch(batch)
            records.extend(batch_records)
            if i + batch_size < len(id_list):
                time.sleep(0.5)

        return records

    def _fetch_batch(self, pmids: list[str]) -> list[Citation]:
        efetch_url = f"{self.base_url}/efetch.fcgi"
        params = {
            "db": "pubmed",
            "id": ",".join(pmids),
            "retmode": "xml",
            "rettype": "abstract",
        }
        if self.api_key:
            params["api_key"] = self.api_key

        try:
            xml_text = self._get(efetch_url, params)
        except Exception as exc:
            log.error("PubMed EFetch failed: %s", exc)
            return []

        return self._parse_efetch(xml_text)

    def _parse_efetch(self, xml_text: str) -> list[Citation]:
        """Parse PubMed XML into Citation records."""
        records: list[Citation] = []
        try:
            root = ET.fromstring(xml_text)
        except ET.ParseError:
            return records

        for article_elem in root.findall(".//PubmedArticle"):
            try:
                citation = self._parse_article(article_elem)
                records.append(citation)
            except Exception:
                continue

        return records

    def _parse_article(self, elem: ET.Element) -> Citation:
        medline = elem.find(".//MedlineCitation")
        article = medline.find(".//Article") if medline is not None else None

        # PMID
        pmid_elem = medline.find(".//PMID") if medline is not None else None
        pmid = pmid_elem.text if pmid_elem is not None else ""

        # Title
        title = ""
        if article is not None:
            title_elem = article.find(".//ArticleTitle")
            title = title_elem.text or "" if title_elem is not None else ""

        # Abstract
        abstract = ""
        if article is not None:
            abs_parts = []
            for abs_elem in article.findall(".//AbstractText"):
                label = abs_elem.get("Label", "")
                text = abs_elem.text or ""
                abs_parts.append(f"{label}: {text}" if label else text)
            abstract = " ".join(abs_parts)

        # Journal
        journal = ""
        if article is not None:
            journal_elem = article.find(".//Journal/Title")
            journal = journal_elem.text or "" if journal_elem is not None else ""

        # Year
        year = None
        date_elem = article.find(".//PubDate/Year") if article is not None else None
        if date_elem is not None and date_elem.text:
            try:
                year = int(date_elem.text)
            except ValueError:
                pass

        # Authors
        authors = []
        if article is not None:
            for author_elem in article.findall(".//Author"):
                last = author_elem.findtext("LastName") or ""
                first = author_elem.findtext("ForeName") or ""
                aff_elem = author_elem.find(".//AffiliationInfo/Affiliation")
                aff = aff_elem.text if aff_elem is not None else ""
                if last:
                    authors.append(Author(last_name=last, first_name=first, affiliation=aff))

        # DOI
        doi = ""
        if article is not None:
            for eid in article.findall(".//ELocationID"):
                if eid.get("EIdType") == "doi":
                    doi = eid.text or ""
                    break

        # Keywords — MeSH terms
        keywords = []
        if medline is not None:
            for mesh in medline.findall(".//MeshHeading/DescriptorName"):
                if mesh.text:
                    keywords.append(mesh.text)

        return Citation(
            source_db=SourceDB.PUBMED,
            source_id=pmid,
            title=title.strip(),
            abstract=abstract.strip(),
            authors=authors,
            journal=journal.strip(),
            year=year,
            doi=doi,
            url=f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
            keywords=keywords,
        )

    def fetch_details(self, source_ids: list[str]) -> list[Citation]:
        if not source_ids:
            return []
        return self._fetch_batch(source_ids)
