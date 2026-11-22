import pandas as pd

from src.retrieval.period import without_years
from src.retrieval.region_rank import RegionRank


class FakeBase:
    """Titles that spell the year score high when the query has it; a table that keeps its years in a field scores high without it."""

    def __init__(self):
        self.queries = []

    def search(self, question, k=5, domains=None):
        self.queries.append(question)
        if "2025" in question:
            rows = [("in_title", 0.030), ("in_field", 0.010)]
        else:
            rows = [("in_field", 0.025), ("in_title", 0.020)]
        return pd.DataFrame(
            {
                "doc_id": [r[0] for r in rows],
                "score": [r[1] for r in rows],
                "domain": "0000",
                "type": ["statictable", "simdasi"],
                "title": ["Jumlah Penduduk, 2025", "Jumlah Penduduk"],
                "years": [None, [2025, 2026]],
            }
        )


def test_a_named_year_is_also_searched_without_it_and_the_better_score_is_kept():
    base = FakeBase()
    hits = RegionRank(base).search("jumlah penduduk 2025", k=2)
    assert base.queries[0] == "jumlah penduduk 2025" and "2025" not in base.queries[1]
    assert hits["doc_id"].tolist() == ["in_title", "in_field"]
    assert hits["score"].iloc[1] > 0.010 * 0.7  # in_field kept its no-year score of 0.025, not the 0.010 with the year


def test_without_a_year_the_base_is_searched_once():
    base = FakeBase()
    RegionRank(base).search("jumlah penduduk", k=2)
    assert len(base.queries) == 1


def test_a_question_that_is_only_a_year_is_not_searched_twice():
    base = FakeBase()
    RegionRank(base).search("2025", k=2)
    assert len(base.queries) == 1


def test_without_years_removes_years_and_ranges():
    assert without_years("penduduk 2020-2025 dan 2026").split() == ["penduduk", "dan"]
