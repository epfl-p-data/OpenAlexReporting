from oar.flatten import flatten_work
from oar.ids import abstract_text, clean_doi, numeric_id, work_id

from tests.fixture import api_work


def test_ids_and_abstract():
    assert numeric_id("https://openalex.org/W2741809807", letter="W") == 2741809807
    assert numeric_id("I5124864", letter="I") == 5124864
    assert numeric_id("https://openalex.org/subfields/1702") == 1702
    assert numeric_id("W1", letter="I") is None
    assert work_id("W15") == 15
    assert clean_doi("https://doi.org/10.1000/ABC") == "10.1000/abc"
    assert abstract_text({"world": [1], "hello": [0]}) == "hello world"


def test_flatten_keeps_api_cohort_fields_apart():
    rows = flatten_work(api_work(
        3, 2020, proceedings=True, repository=True,
        institutions=[(9, 100, "Ada"), (7, 300, "Cam")],
    ))
    work = rows["work"]
    assert work["work_id"] == 3
    assert work["doi"] == "10.0000/w3"
    assert work["abstract"] == "Paper 3"
    assert work["api_publication_year"] == 2020
    assert work["api_subfield"] == 1702
    assert work["api_is_proceedings"] is True
    assert work["oa_status"] == "gold"
    assert [a["author_position"] for a in rows["authors"]] == [1, 2]
    assert rows["authors"][0]["orcid"] == "0000-0001-0000-0001"
    assert rows["authors"][0]["is_corresponding"] is True
    assert rows["authors"][0]["author_position_type"] == "first"
    assert rows["authors"][0]["country_codes"] == "CH"
    assert rows["authors"][1]["author_position_type"] == "middle"
    assert rows["work"]["publisher_name"] == "Test Publisher"
    assert rows["work"]["topic_id"] == 10635
    assert rows["work"]["is_retracted"] is False
    assert rows["work"]["apc_list_usd"] == 1000
    assert rows["work"]["volume"] == "1"
    assert rows["keywords"] == [{"work_id": 3, "keyword": "testing", "score": 0.5}]
    assert rows["sdgs"][0]["sdg_id"] == 9
    assert rows["awards"][0]["funder_award_id"] == "188759"
    assert rows["topics"][0]["is_primary"] is True
    assert {i["institution_id"] for i in rows["author_institutions"]} == {100, 300}
    assert rows["funders"] == [{"work_id": 3, "funder_id": 1}]
    repository = [loc for loc in rows["locations"] if loc["source_type"] == "repository"]
    assert repository[0]["version"] == "submittedVersion"
    assert repository[0]["is_best"] is True
    journal = [loc for loc in rows["locations"] if loc["source_type"] == "journal"]
    assert journal[0]["is_primary"] is True


def test_null_raw_type_is_not_a_conference():
    work = api_work(1, 2020)
    work["primary_location"]["raw_type"] = None
    assert flatten_work(work)["work"]["api_is_proceedings"] is False
