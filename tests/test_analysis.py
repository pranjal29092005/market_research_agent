from services.deduplicator import deduplicate
from services.salary_analyzer import analyze_salary
from services.skills_analyzer import extract_skills
from services.normalizer import _period


def posting(evidence_id="JOB-0001", **updates):
    item = {"evidence_id": evidence_id, "source_id": "1", "url": "https://example.org/job/1?utm=x",
            "company": "Example Co", "title": "Data Analyst", "location": "Bangalore",
            "description": "Python, Postgres and SQL", "salary_min": None, "salary_max": None,
            "salary_is_predicted": None, "salary_period": None, "currency": None, "created": None}
    item.update(updates)
    return item


def test_deduplicates_on_source_id_and_normalized_url():
    first = posting()
    same_id = posting("JOB-0002", title="Other")
    same_url = posting("JOB-0003", source_id="2", url="https://example.org/job/1")
    assert len(deduplicate([first, same_id, same_url])) == 1


def test_salary_excludes_predicted_unverified_and_non_annual():
    records = [
        posting(salary_min=50000, salary_max=70000, salary_is_predicted=False, salary_period="annual", currency="GBP"),
        posting("JOB-0002", source_id="2", salary_min=90000, salary_max=100000, salary_is_predicted=True, salary_period="annual", currency="GBP"),
        posting("JOB-0003", source_id="3", salary_min=40000, salary_max=50000, salary_is_predicted=None, salary_period="annual", currency="GBP"),
        posting("JOB-0004", source_id="4", salary_min=20, salary_max=25, salary_is_predicted=False, salary_period="non-annual", currency="GBP"),
    ]
    result = analyze_salary(records)
    assert result.verified_salary_count == 1
    assert result.minimum == 50000
    assert result.maximum == 70000
    assert result.median == 60000
    assert result.predicted_salary_count == 1
    assert result.unverified_salary_count == 2


def test_salary_does_not_mix_currencies():
    records = [
        posting(salary_min=50000, salary_max=70000, salary_is_predicted=False, salary_period="annual", currency="GBP"),
        posting("JOB-0002", source_id="2", salary_min=70000, salary_max=80000, salary_is_predicted=False, salary_period="annual", currency="USD"),
    ]
    result = analyze_salary(records, "GBP")
    assert result.currency == "GBP"
    assert result.verified_salary_count == 1


def test_skill_aliases_count_once_per_posting():
    records = [posting(description="Postgres and PostgreSQL; Python, py, AWS and Amazon Web Services")]
    skills = {item.skill: item for item in extract_skills(records)}
    assert skills["PostgreSQL"].posting_count == 1
    assert skills["Python"].posting_count == 1
    assert skills["AWS"].posting_count == 1


def test_salary_period_is_not_guessed():
    assert _period("annual salary") == "annual"
    assert _period("monthly") == "monthly"
    assert _period(None) is None
