"""ClinicalTrials.gov searcher — ClinicalTrials.gov API v2."""

from __future__ import annotations

import json
from typing import Optional

from meta_agent.search.base import BaseSearcher
from meta_agent.utils.logger import log
from meta_agent.utils.models import Author, Citation, SourceDB


class ClinicalTrialsSearcher(BaseSearcher):
    """ClinicalTrials.gov API v2 searcher."""

    source_db = SourceDB.CLINICALTRIALS
    base_url = "https://clinicaltrials.gov/api/v2"
    rate_limit = 0.5

    def search(self, query: str, max_results: int = 100) -> list[Citation]:
        """Search ClinicalTrials.gov via API v2."""
        url = f"{self.base_url}/studies"

        page_size = min(max_results, 100)
        params: dict = {
            "format": "json",
            "pageSize": str(page_size),
            "query.term": query,
            "countTotal": "true",
        }

        all_records: list[Citation] = []
        next_page_token: Optional[str] = None

        try:
            while len(all_records) < max_results:
                if next_page_token:
                    params["pageToken"] = next_page_token

                raw = self._get(url, params)
                data = json.loads(raw)

                studies = data.get("studies", [])
                for study in studies:
                    citation = self._parse_study(study)
                    if citation:
                        all_records.append(citation)
                        if len(all_records) >= max_results:
                            break

                next_page_token = data.get("nextPageToken")
                if not next_page_token:
                    break

        except Exception as exc:
            log.error("ClinicalTrials.gov search failed: %s", exc)

        return all_records

    def _parse_study(self, study: dict) -> Optional[Citation]:
        """Parse a ClinicalTrials.gov study JSON into a Citation."""
        try:
            protocol = study.get("protocolSection", {})
            ident = protocol.get("identificationModule", {})
            status = protocol.get("statusModule", {})
            desc = protocol.get("descriptionModule", {})
            design = protocol.get("designModule", {})
            contacts = protocol.get("contactsLocationsModule", {})

            nct_id = ident.get("nctId", "")
            title = ident.get("briefTitle", "") or ident.get("officialTitle", "")
            brief = desc.get("briefSummary", "")

            # Authors from investigators
            authors = []
            for inv in contacts.get("overallOfficials", []):
                name = inv.get("name", "")
                if "," in name:
                    last, *rest = name.split(",", 1)
                    authors.append(Author(
                        last_name=last.strip(),
                        first_name=rest[0].strip() if rest else "",
                        affiliation=inv.get("affiliation", ""),
                    ))

            # Year from study start
            year = None
            start_date = status.get("startDateStruct", {})
            if start_date.get("year"):
                try:
                    year = int(start_date["year"])
                except (ValueError, TypeError):
                    pass

            # Keywords from conditions + interventions
            keywords = []
            for cond in protocol.get("conditionsModule", {}).get("conditions", []):
                keywords.append(cond)
            for iv in protocol.get("armsInterventionsModule", {}).get("interventions", []):
                keywords.append(iv.get("name", ""))

            return Citation(
                source_db=SourceDB.CLINICALTRIALS,
                source_id=nct_id,
                title=title.strip(),
                abstract=brief.strip(),
                authors=authors,
                year=year,
                url=f"https://clinicaltrials.gov/study/{nct_id}",
                keywords=keywords[:20],
                raw_record=study,
            )
        except Exception:
            return None

    def fetch_details(self, source_ids: list[str]) -> list[Citation]:
        """Fetch individual trials by NCT IDs."""
        records: list[Citation] = []
        for nct_id in source_ids:
            url = f"{self.base_url}/studies/{nct_id}"
            try:
                raw = self._get(url, {"format": "json"})
                data = json.loads(raw)
                citation = self._parse_study(data)
                if citation:
                    records.append(citation)
            except Exception as exc:
                log.warning("Failed to fetch NCT %s: %s", nct_id, exc)
        return records
