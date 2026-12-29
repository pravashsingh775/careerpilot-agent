import fitz


def test_health(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert "search_providers" in body
    assert "llm_configured" in body


def test_profile_defaults_update_and_rescore(client):
    response = client.get("/api/profile")
    assert response.status_code == 200
    assert response.json()["graduation_year"] == 2028

    update = client.put(
        "/api/profile",
        json={
            "name": "Test Candidate",
            "education": "B.Tech CSE",
            "institution": "Test University",
            "degree": "B.Tech",
            "graduation_year": 2028,
            "academic_status": "Third year",
            "cgpa": 8.64,
            "location": "Gwalior",
            "career_interests": ["AI Engineer", "AI Engineer"],
            "skills": ["Python", "FastAPI", "Machine Learning"],
        },
    )
    assert update.status_code == 200
    assert update.json()["name"] == "Test Candidate"
    assert update.json()["career_interests"] == ["AI Engineer"]


def test_jobs_are_sample_labeled_and_filterable(client):
    jobs = client.get("/api/jobs").json()
    assert jobs
    assert any(job["sample"] for job in jobs)

    filtered = client.get("/api/jobs", params={"mode": "Remote", "min_score": 50}).json()
    assert all(job["mode"] == "Remote" and job["fit_score"] >= 50 for job in filtered)


def test_job_tracking_and_delete(client):
    jobs = client.get("/api/jobs").json()
    first_id = jobs[0]["id"]

    patched = client.patch(
        f"/api/jobs/{first_id}",
        json={"saved": True, "application_status": "To Apply"},
    )
    assert patched.status_code == 200
    assert patched.json()["saved"] is True
    assert patched.json()["application_status"] == "To Apply"

    deleted = client.delete(f"/api/jobs/{first_id}")
    assert deleted.status_code == 200
    remaining_ids = {j["id"] for j in client.get("/api/jobs").json()}
    assert first_id not in remaining_ids


def test_scan_missing_provider_is_transparent(client):
    for mode in ("quick", "deep"):
        response = client.post(
            "/api/research/scan",
            json={"mode": mode, "location": "Bengaluru", "company": "Acme"},
        )
        assert response.status_code == 200
        body = response.json()
        assert body["session"]["status"] in ("provider_missing", "completed")
        assert body["queries"]


def test_resume_upload_validation_and_extraction(client):
    bad = client.post(
        "/api/resume/upload",
        files={"file": ("notes.txt", b"hello", "text/plain")},
    )
    assert bad.status_code == 400

    doc = fitz.open()
    page = doc.new_page()
    page.insert_text(
        (72, 72),
        "Aarav Sharma\naarav@example.com\nCGPA: 8.9\nGraduation 2028\n"
        "Skills: Python, FastAPI, PyTorch, RAG, Docker\n"
        "Projects:\n- Built a RAG pipeline with FastAPI serving 500 requests/day.\n",
    )
    pdf_bytes = doc.tobytes()
    doc.close()

    res = client.post(
        "/api/resume/upload",
        files={"file": ("resume.pdf", pdf_bytes, "application/pdf")},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["filename"] == "resume.pdf"
    assert "Python" in body["analysis"]["skills"]
    assert "FastAPI" in body["analysis"]["skills"]

    profile = client.get("/api/profile").json()
    assert "Python" in profile["skills"]


def test_agent_chat_local_advisor(client):
    response = client.post(
        "/api/agent/chat",
        json={"message": "What skills am I missing and which top jobs should I apply to?"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["reply"]
    assert body["mode"] in ("llm", "local_advisor")


def test_exports_all_formats(client):
    client.get("/api/jobs")
    for fmt in ("csv", "json", "xlsx", "pdf"):
        resp = client.get(f"/api/export/{fmt}")
        assert resp.status_code == 200
        assert len(resp.content) > 20


def test_unified_frontend_and_api_404(client):
    root = client.get("/")
    assert root.status_code == 200
    assert "Career Scout AI" in root.text

    missing_api = client.get("/api/does-not-exist")
    assert missing_api.status_code == 404
