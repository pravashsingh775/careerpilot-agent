from app.exports import export_csv
from app.matcher import calculate_match
from app.research import (
    _is_safe_public_url,
    classify_company,
    deduplicate_jobs,
    generate_queries,
    normalize_live_results,
)
from app.resume_parser import extract_skills_from_text


def test_query_generation_has_search_variants():
    profile = {"location": "Gwalior, India", "career_interests": ["AI Engineer"]}
    quick = generate_queries(profile, "quick")
    deep = generate_queries(profile, "deep")
    internship = generate_queries(profile, "internship")
    scoped = generate_queries(profile, "quick", location="Bengaluru", company="Sarvam AI")

    assert any("AI" in query or "ai" in query for query in quick)
    assert len(deep) >= len(quick)
    assert any("intern" in query.lower() for query in internship)
    assert all("Sarvam AI" in query and "Bengaluru" in query for query in scoped)


def test_duplicate_detection():
    items = [
        {"company": "Acme", "title": "ML Intern", "location": "India", "official_url": "https://acme.test/job/1"},
        {"company": "Acme", "title": "ML Intern", "location": "India", "official_url": "https://acme.test/job/1"},
    ]
    assert len(deduplicate_jobs(items)) == 1


def test_company_classification_is_not_name_only():
    categories = classify_company("Public Research Institute")
    assert "Research laboratories and academic institutions" in categories
    url_categories = classify_company("Alpha", description="Global capability center", url="https://careers.nvidia.com")
    assert "GCCs" in url_categories


def test_matcher_returns_explanation_and_reaches_excellent():
    profile = {"skills": ["Python", "Machine Learning", "PyTorch"], "career_interests": ["AI Engineer"], "location": "India"}
    job = {
        "title": "Machine Learning Intern",
        "description": "Python and PyTorch model development for AI systems",
        "required_skills": "Python, Machine Learning, PyTorch",
        "eligibility_status": "Eligible now",
        "verification_status": "VERIFIED OPEN",
        "location": "India",
        "mode": "Remote",
    }
    score, reason = calculate_match(profile, {}, job)
    assert 85 <= score <= 100
    assert "Resume skills" in reason


def test_resume_skill_extraction_word_boundaries():
    skills = extract_skills_from_text("Built digital marketing dashboards with JavaScript, React, FastAPI, and C++.")
    assert "JavaScript" in skills
    assert "React" in skills
    assert "FastAPI" in skills
    assert "C++" in skills
    assert "Java" not in skills
    assert "Git" not in skills


def test_normalize_live_results_and_ssrf_guard():
    assert not _is_safe_public_url("http://127.0.0.1:8000/api/health")
    assert not _is_safe_public_url("http://localhost/admin")
    assert not _is_safe_public_url("http://169.254.169.254/latest/meta-data/")
    assert not _is_safe_public_url("file:///etc/passwd")

    normalized = normalize_live_results(
        [
            {
                "title": "Generative AI Intern at Sarvam AI",
                "url": "https://jobs.lever.co/sarvam-ai/123",
                "snippet": "Remote internship in Bengaluru for third year B.Tech students. Requires Python, PyTorch, LLM, RAG.",
            }
        ],
        profile={"academic_status": "Third year", "graduation_year": 2028},
        verify_links=False,
    )
    assert len(normalized) == 1
    item = normalized[0]
    assert item["company"] == "Sarvam AI"
    assert item["mode"] == "Remote"
    assert item["location"] == "Bengaluru"
    assert "Python" in item["required_skills"]
    assert item["eligibility_status"] == "Eligible now"


def test_csv_formula_injection_protection():
    raw = export_csv([{"company": "=CMD()", "title": "+SUM(1,1)", "job_type": "Internship"}]).decode("utf-8")
    assert "'=CMD()" in raw
    assert "'+SUM(1,1)" in raw
