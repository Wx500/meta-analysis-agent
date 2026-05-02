"""Tests for deduplication module."""

from meta_agent.screening.dedup import deduplicate, _make_key, _normalize
from meta_agent.utils.models import Author, Citation, SourceDB


class TestNormalize:
    def test_basic(self):
        assert _normalize("Hello, World!  Test") == "hello world test"

    def test_punctuation_removal(self):
        assert _normalize("Title: Subtitle; etc.") == "title subtitle etc"

    def test_multiple_spaces(self):
        assert _normalize("a   b") == "a b"


class TestMakeKey:
    def test_key_components(self):
        c = Citation(
            source_db=SourceDB.PUBMED,
            source_id="1",
            title="Aspirin for Prevention",
            authors=[Author(last_name="Smith", first_name="John")],
            year=2024,
        )
        title, author, year = _make_key(c)
        assert "aspirin" in title
        assert author == "smith"
        assert year == "2024"

    def test_no_author(self):
        c = Citation(
            source_db=SourceDB.PUBMED,
            source_id="2",
            title="Some Study",
        )
        title, author, year = _make_key(c)
        assert author == ""


class TestDeduplicate:
    def test_no_duplicates(self):
        citations = [
            Citation(source_db=SourceDB.PUBMED, source_id="1", title="Study A",
                     authors=[Author(last_name="Smith")], year=2020),
            Citation(source_db=SourceDB.PUBMED, source_id="2", title="Study B",
                     authors=[Author(last_name="Jones")], year=2021),
        ]
        result = deduplicate(citations)
        assert len(result) == 2

    def test_exact_duplicate_different_source(self):
        """Same title+author+year from PubMed and CT.gov → one kept."""
        citations = [
            Citation(source_db=SourceDB.PUBMED, source_id="1",
                     title="Efficacy of Drug X in Cancer Patients: A Randomized Controlled Trial",
                     authors=[Author(last_name="Smith")], year=2024),
            Citation(source_db=SourceDB.CLINICALTRIALS, source_id="NCT001",
                     title="Efficacy of Drug X in Cancer Patients: A Randomized Controlled Trial",
                     authors=[Author(last_name="Smith")], year=2024),
        ]
        result = deduplicate(citations, threshold=85.0)
        assert len(result) == 1
        # PubMed should be preferred
        assert result[0].source_db == SourceDB.PUBMED

    def test_similar_titles(self):
        """Fuzzy matching of similar titles."""
        citations = [
            Citation(source_db=SourceDB.PUBMED, source_id="1",
                     title="Aspirin for colorectal cancer prevention a randomized trial",
                     authors=[Author(last_name="Smith")], year=2023),
            Citation(source_db=SourceDB.PUBMED, source_id="2",
                     title="Aspirin for colorectal cancer prevention: A randomized trial",
                     authors=[Author(last_name="Smith")], year=2023),
        ]
        result = deduplicate(citations, threshold=85.0)
        assert len(result) == 1

    def test_different_studies_same_author_year(self):
        """Different titles, same author+year → should be kept separate."""
        citations = [
            Citation(source_db=SourceDB.PUBMED, source_id="1",
                     title="Pembrolizumab in melanoma a phase III study",
                     authors=[Author(last_name="Smith")], year=2024),
            Citation(source_db=SourceDB.PUBMED, source_id="2",
                     title="Nivolumab in lung cancer a phase II study",
                     authors=[Author(last_name="Smith")], year=2024),
        ]
        result = deduplicate(citations, threshold=85.0)
        assert len(result) == 2

    def test_empty_input(self):
        assert deduplicate([]) == []
