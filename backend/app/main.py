import json
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

from fastapi import Depends, FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session

from .config import settings
from .database import get_db, init_db
from .exports import export_csv, export_json, export_pdf, export_xlsx
from .llm_agent import answer_career_question
from .matcher import calculate_match
from .models import CandidateProfile, Company, Job, ResearchSession, ResumeRecord, utc_now
from .research import (
    classify_company,
    generate_queries,
    normalize_live_results,
    run_search_providers,
    verify_and_fetch_page,
)
from .resume_parser import extract_pdf
from .schemas import AgentChatRequest, ProfileUpdate, ScanRequest, TrackingUpdate


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(title="Career Scout AI", version="1.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

UPLOAD_DIR = settings.base_dir / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
init_db()


def profile_dict(profile: CandidateProfile | None) -> dict:
    if not profile:
        return {
            "name": "",
            "education": "B.Tech in Computer Science and Engineering (AI/ML)",
            "institution": "ITM University",
            "degree": "B.Tech",
            "graduation_year": 2028,
            "academic_status": "Third year",
            "cgpa": 8.64,
            "location": "Gwalior, Madhya Pradesh, India",
            "career_interests": [
                "AI Engineer",
                "Machine Learning Engineer",
                "Generative AI Engineer",
                "Applied AI Engineer",
                "Data Scientist",
                "Data Analyst",
                "Python Backend Developer",
                "Software Development Engineer",
                "Computer Vision Engineer",
                "Research Intern",
            ],
            "skills": [],
        }
    return {
        "name": profile.name,
        "education": profile.education,
        "institution": profile.institution,
        "degree": profile.degree,
        "graduation_year": profile.graduation_year,
        "academic_status": profile.academic_status,
        "cgpa": profile.cgpa,
        "location": profile.location,
        "career_interests": json.loads(profile.career_interests or "[]"),
        "skills": json.loads(profile.skills or "[]"),
    }


def resume_dict(record: ResumeRecord | None) -> dict:
    if not record:
        return {}
    try:
        analysis = json.loads(record.structured_json or "{}")
    except json.JSONDecodeError:
        analysis = {}
    return {
        "id": record.id,
        "filename": record.filename,
        "size_bytes": record.size_bytes,
        "page_count": record.page_count,
        "ocr_used": record.ocr_used,
        "error": record.error,
        "analysis": analysis,
        "created_at": record.created_at.isoformat() if record.created_at else None,
    }


def job_dict(job: Job) -> dict:
    company = job.company
    return {
        "id": job.id,
        "company": company.name if company else "",
        "company_category": company.category if company else "",
        "company_website": company.website if company else "",
        "title": job.title,
        "job_type": job.job_type,
        "location": job.location,
        "mode": job.mode,
        "category": job.category,
        "official_url": job.official_url,
        "application_url": job.application_url,
        "secondary_url": job.secondary_url,
        "description": job.description,
        "required_skills": job.required_skills,
        "preferred_skills": job.preferred_skills,
        "eligibility": job.eligibility,
        "deadline": job.deadline,
        "salary": job.salary,
        "posting_date": job.posting_date,
        "verification_status": job.verification_status,
        "eligibility_status": job.eligibility_status,
        "fit_score": job.fit_score,
        "match_reason": job.match_reason,
        "sample": job.sample,
        "saved": job.saved,
        "application_status": job.application_status,
        "checked_at": job.checked_at.isoformat() if job.checked_at else None,
    }


def _rescore_all_jobs(db: Session) -> None:
    profile = profile_dict(db.query(CandidateProfile).first())
    resume = db.query(ResumeRecord).order_by(ResumeRecord.id.desc()).first()
    try:
        resume_analysis = json.loads(resume.structured_json or "{}") if resume else {}
    except json.JSONDecodeError:
        resume_analysis = {}
    for job in db.query(Job).all():
        score, reason = calculate_match(profile, resume_analysis, job_dict(job))
        job.fit_score = score
        if job.sample and not reason.startswith("SAMPLE DATA:"):
            job.match_reason = f"SAMPLE DATA: {reason}"
        else:
            job.match_reason = reason
    db.commit()


def seed_demo_jobs(db: Session, force: bool = False) -> None:
    if not force and (db.query(Job).count() > 0 or db.query(ResearchSession).count() > 0):
        return
    entries = [
        (
            "ProductNova AI",
            ["Startups", "AI/ML startups", "Product-Based Companies"],
            "AI/ML Engineering Intern",
            "Internship",
            "Bengaluru / Remote",
            "Remote",
            "https://wellfound.com/",
            "Python, FastAPI, Machine Learning",
            "Eligible now",
            "LIKELY OPEN",
            "SAMPLE DATA: Demonstrates a strong AI engineering workflow; verify the vacancy.",
        ),
        (
            "CodeBridge Labs",
            ["Startups", "Technology startups", "Engineering and R&D companies"],
            "Generative AI Research Intern",
            "Internship",
            "Pune",
            "Hybrid",
            "https://github.com/",
            "Python, PyTorch, RAG, LLM",
            "Eligibility unclear",
            "UNVERIFIED",
            "SAMPLE DATA: Strong LLM and research fit; official vacancy is not confirmed.",
        ),
        (
            "Northstar Systems",
            ["GCCs", "Product-Based Companies"],
            "Graduate Engineer Trainee",
            "Full-time",
            "Gurugram",
            "On-site",
            "https://careers.microsoft.com/",
            "Python, SQL, Problem Solving",
            "Eligible after graduation",
            "UNVERIFIED",
            "SAMPLE DATA: Fits software fundamentals, but third-year eligibility is not established.",
        ),
        (
            "CloudServe Technologies",
            ["Service-Based Companies", "IT consulting companies"],
            "Associate Software Engineer (AI & Data)",
            "Full-time",
            "Hyderabad",
            "Hybrid",
            "https://www.infosys.com/careers/",
            "Python, SQL, Data Analysis, REST API",
            "Eligible after graduation",
            "UNVERIFIED",
            "SAMPLE DATA: Enterprise delivery track; verify graduation batch eligibility.",
        ),
        (
            "DataWorks India",
            ["Startups", "SaaS startups", "Product-Based Companies"],
            "Data Analyst Intern",
            "Internship",
            "Gwalior / Remote",
            "Remote",
            "https://internshala.com/",
            "Python, SQL, Pandas, Data Analysis",
            "Eligible now",
            "LIKELY OPEN",
            "SAMPLE DATA: Illustrates a practical analytics opportunity; verify the official page.",
        ),
        (
            "ResearchGrid IIT",
            ["Research & Government", "Research laboratories and academic institutions"],
            "Undergraduate Research Assistant",
            "Internship",
            "Hybrid / India",
            "Hybrid",
            "https://www.iitm.ac.in/",
            "Python, Machine Learning, Research",
            "Eligibility unclear",
            "WATCHLIST",
            "SAMPLE DATA: Research direction may fit, but no vacancy is demonstrated.",
        ),
    ]
    profile = profile_dict(db.query(CandidateProfile).first())
    resume = db.query(ResumeRecord).order_by(ResumeRecord.id.desc()).first()
    resume_analysis = json.loads(resume.structured_json or "{}") if resume else {}

    for name, categories, title, job_type, location, mode, url, skills, eligibility, status, reason in entries:
        company = db.query(Company).filter_by(name=name).first()
        if not company:
            company = Company(
                name=name,
                category=", ".join(categories),
                website=url,
                career_page=url,
                source_url=url,
            )
            db.add(company)
            db.flush()
        payload = {
            "title": title,
            "description": reason,
            "required_skills": skills,
            "eligibility_status": eligibility,
            "verification_status": status,
            "location": location,
            "mode": mode,
        }
        score, _ = calculate_match(profile, resume_analysis, payload)
        db.add(
            Job(
                company_id=company.id,
                title=title,
                job_type=job_type,
                location=location,
                mode=mode,
                category="AI/ML" if "AI" in title or "ML" in title else "Software",
                official_url=url,
                application_url=url,
                secondary_url="",
                description=reason,
                required_skills=skills,
                eligibility="Third-year/current student eligibility must be confirmed.",
                eligibility_status=eligibility,
                verification_status=status,
                fit_score=score,
                match_reason=reason,
                sample=True,
            )
        )
    db.commit()


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "mode": "live" if settings.search_configured else "demo",
        "search_providers": settings.configured_search_providers,
        "llm_configured": settings.llm_configured,
    }


@app.get("/api/profile")
def get_profile(db: Session = Depends(get_db)):
    return profile_dict(db.query(CandidateProfile).first())


@app.put("/api/profile")
def update_profile(payload: ProfileUpdate, db: Session = Depends(get_db)):
    profile = db.query(CandidateProfile).first()
    if not profile:
        profile = CandidateProfile()
        db.add(profile)
    for field in (
        "name",
        "education",
        "institution",
        "degree",
        "graduation_year",
        "academic_status",
        "cgpa",
        "location",
    ):
        setattr(profile, field, getattr(payload, field))
    profile.career_interests = json.dumps(payload.career_interests)
    profile.skills = json.dumps(payload.skills)
    db.commit()
    db.refresh(profile)
    _rescore_all_jobs(db)
    return profile_dict(profile)


@app.get("/api/resume/latest")
def latest_resume(db: Session = Depends(get_db)):
    record = db.query(ResumeRecord).order_by(ResumeRecord.id.desc()).first()
    return resume_dict(record)


@app.post("/api/resume/upload")
async def upload_resume(file: UploadFile = File(...), db: Session = Depends(get_db)):
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(400, "Only PDF resumes are supported.")
    content = await file.read()
    if not content:
        raise HTTPException(400, "The uploaded PDF file is empty.")
    max_bytes = settings.max_upload_mb * 1024 * 1024
    if len(content) > max_bytes:
        raise HTTPException(400, f"PDF exceeds the {settings.max_upload_mb} MB upload limit.")
    if not content.startswith(b"%PDF"):
        raise HTTPException(400, "The uploaded file is not a valid PDF.")

    safe_name = Path(file.filename).name
    stored_name = f"{uuid.uuid4().hex[:10]}_{safe_name}"
    target = UPLOAD_DIR / stored_name
    target.write_bytes(content)
    extracted = extract_pdf(target)

    record = ResumeRecord(
        filename=safe_name,
        size_bytes=len(content),
        page_count=extracted["page_count"],
        extracted_text=extracted["extracted_text"][:100000],
        structured_json=json.dumps(extracted["analysis"]),
        ocr_used=extracted["ocr_used"],
        error=extracted["error"],
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    # Sync extracted insights to candidate profile when fields are unset or skills are empty
    profile = db.query(CandidateProfile).first()
    if not profile:
        defaults = profile_dict(None)
        profile = CandidateProfile(
            name=extracted["name"] or defaults["name"],
            education=defaults["education"],
            institution=defaults["institution"],
            degree=defaults["degree"],
            graduation_year=extracted["analysis"].get("graduation_year") or defaults["graduation_year"],
            academic_status=defaults["academic_status"],
            cgpa=extracted["analysis"].get("cgpa") or defaults["cgpa"],
            location=defaults["location"],
            career_interests=json.dumps(defaults["career_interests"]),
            skills=json.dumps(extracted["analysis"].get("skills", [])),
        )
        db.add(profile)
    else:
        if not profile.name and extracted["name"]:
            profile.name = extracted["name"]
        existing_skills = json.loads(profile.skills or "[]")
        merged_skills = list(dict.fromkeys(existing_skills + extracted["analysis"].get("skills", [])))
        profile.skills = json.dumps(merged_skills)
        if extracted["analysis"].get("cgpa"):
            profile.cgpa = extracted["analysis"]["cgpa"]
        if extracted["analysis"].get("graduation_year"):
            profile.graduation_year = extracted["analysis"]["graduation_year"]
    db.commit()
    _rescore_all_jobs(db)
    return resume_dict(record)


@app.get("/api/jobs")
def list_jobs(
    q: str = Query(default=""),
    job_type: str = Query(default=""),
    mode: str = Query(default=""),
    verification_status: str = Query(default=""),
    min_score: int = Query(default=0, ge=0, le=100),
    saved: Optional[bool] = Query(default=None),
    include_sample: bool = Query(default=True),
    db: Session = Depends(get_db),
):
    seed_demo_jobs(db)
    jobs = db.query(Job).order_by(Job.fit_score.desc(), Job.id.desc()).all()
    results = []
    q_lower = q.strip().lower()
    for job in jobs:
        data = job_dict(job)
        if not include_sample and data["sample"]:
            continue
        if saved is not None and data["saved"] != saved:
            continue
        if job_type and data["job_type"] != job_type:
            continue
        if mode and data["mode"] != mode:
            continue
        if verification_status and data["verification_status"] != verification_status:
            continue
        if data["fit_score"] < min_score:
            continue
        if q_lower:
            haystack = f"{data['company']} {data['title']} {data['location']} {data['required_skills']}".lower()
            if q_lower not in haystack:
                continue
        results.append(data)
    return results


@app.patch("/api/jobs/{job_id}")
def update_job(job_id: int, payload: TrackingUpdate, db: Session = Depends(get_db)):
    job = db.get(Job, job_id)
    if not job:
        raise HTTPException(404, "Opportunity not found.")
    if payload.saved is not None:
        job.saved = payload.saved
    if payload.application_status is not None:
        job.application_status = payload.application_status
    db.commit()
    db.refresh(job)
    return job_dict(job)


@app.delete("/api/jobs/samples")
def clear_sample_jobs(db: Session = Depends(get_db)):
    deleted = db.query(Job).filter(Job.sample.is_(True)).delete(synchronize_session=False)
    db.commit()
    return {"deleted": deleted}


@app.delete("/api/jobs/{job_id}")
def delete_job(job_id: int, db: Session = Depends(get_db)):
    job = db.get(Job, job_id)
    if not job:
        raise HTTPException(404, "Opportunity not found.")
    db.delete(job)
    db.commit()
    return {"deleted": job_id}


@app.post("/api/jobs/{job_id}/verify")
def verify_job(job_id: int, db: Session = Depends(get_db)):
    job = db.get(Job, job_id)
    if not job:
        raise HTTPException(404, "Opportunity not found.")
    if not job.official_url:
        raise HTTPException(400, "Opportunity has no official URL to verify.")

    check = verify_and_fetch_page(job.official_url)
    signal = check.get("signal", "unverified")
    if signal == "closed":
        job.verification_status = "CLOSED"
    elif signal == "verified_open":
        job.verification_status = "VERIFIED OPEN"
    elif signal == "likely_open":
        job.verification_status = "LIKELY OPEN"
    elif signal in ("unreachable", "skipped_unsafe", "unverified"):
        job.verification_status = "UNVERIFIED"
    job.checked_at = utc_now()

    profile = profile_dict(db.query(CandidateProfile).first())
    resume = db.query(ResumeRecord).order_by(ResumeRecord.id.desc()).first()
    resume_analysis = json.loads(resume.structured_json or "{}") if resume else {}
    score, reason = calculate_match(profile, resume_analysis, job_dict(job))
    job.fit_score = score
    job.match_reason = f"SAMPLE DATA: {reason}" if job.sample else reason

    db.commit()
    db.refresh(job)
    return {"verification": check, "job": job_dict(job)}


@app.post("/api/research/scan")
def run_scan(payload: ScanRequest, db: Session = Depends(get_db)):
    profile = profile_dict(db.query(CandidateProfile).first())
    resume = db.query(ResumeRecord).order_by(ResumeRecord.id.desc()).first()
    resume_analysis = json.loads(resume.structured_json or "{}") if resume else {}

    queries = generate_queries(profile, payload.mode, payload.location, payload.company)
    raw, coverage, providers_used = run_search_providers(queries, payload.mode)

    live_jobs = (
        normalize_live_results(
            raw,
            profile=profile,
            resume_analysis=resume_analysis,
            verify_links=payload.verify_links,
            target_company=payload.company,
            fallback_location=payload.location or profile.get("location", "India"),
        )
        if raw
        else []
    )

    before = db.query(Job).count()
    for job in live_jobs:
        company_name = job["company"]
        company = db.query(Company).filter_by(name=company_name).first()
        if not company:
            company = Company(
                name=company_name,
                category=job["company_category"],
                website=job["official_url"],
                career_page=job["official_url"],
            )
            db.add(company)
            db.flush()
        elif job.get("company_category") and job["company_category"] not in (company.category or ""):
            company.category = job["company_category"]

        score, reason = calculate_match(profile, resume_analysis, job)
        existing = (
            db.query(Job).filter_by(official_url=job["official_url"]).first()
            if job["official_url"]
            else db.query(Job).filter_by(title=job["title"], company_id=company.id).first()
        )
        if not existing:
            db.add(
                Job(
                    company_id=company.id,
                    title=job["title"],
                    job_type=job["job_type"],
                    location=job["location"],
                    mode=job["mode"],
                    category=job["category"],
                    official_url=job["official_url"],
                    application_url=job["application_url"],
                    secondary_url=job["secondary_url"],
                    description=job["description"],
                    required_skills=job["required_skills"],
                    preferred_skills=job["preferred_skills"],
                    eligibility=job["eligibility"],
                    deadline=job["deadline"],
                    salary=job["salary"],
                    posting_date=job["posting_date"],
                    eligibility_status=job["eligibility_status"],
                    verification_status=job["verification_status"],
                    fit_score=score,
                    match_reason=reason,
                    sample=False,
                )
            )
        else:
            existing.verification_status = job["verification_status"]
            existing.fit_score = score
            existing.match_reason = reason
            existing.checked_at = utc_now()

    if not providers_used:
        seed_demo_jobs(db)

    if not providers_used:
        session_status = "provider_missing"
        provider_label = "demo"
    elif any(c.get("status") == "FAILED" for c in coverage) and not live_jobs:
        session_status = "failed"
        provider_label = ", ".join(providers_used)
    else:
        session_status = "completed"
        provider_label = ", ".join(providers_used)

    session = ResearchSession(
        mode=payload.mode,
        status=session_status,
        provider=provider_label,
        coverage=json.dumps(coverage),
        result_count=len(live_jobs),
    )
    db.add(session)
    db.commit()

    jobs = db.query(Job).order_by(Job.fit_score.desc(), Job.id.desc()).all()
    return {
        "session": {
            "mode": payload.mode,
            "provider": session.provider,
            "status": session.status,
            "result_count": len(live_jobs),
            "coverage": coverage,
        },
        "queries": queries,
        "new_count": max(0, db.query(Job).count() - before),
        "jobs": [job_dict(job) for job in jobs],
    }


@app.get("/api/research/history")
def research_history(db: Session = Depends(get_db)):
    sessions = db.query(ResearchSession).order_by(ResearchSession.id.desc()).limit(25).all()
    return [
        {
            "id": item.id,
            "mode": item.mode,
            "status": item.status,
            "provider": item.provider,
            "coverage": json.loads(item.coverage or "[]"),
            "result_count": item.result_count,
            "created_at": item.created_at.isoformat() if item.created_at else None,
        }
        for item in sessions
    ]


@app.post("/api/agent/chat")
def agent_chat(payload: AgentChatRequest, db: Session = Depends(get_db)):
    seed_demo_jobs(db)
    profile = profile_dict(db.query(CandidateProfile).first())
    resume = resume_dict(db.query(ResumeRecord).order_by(ResumeRecord.id.desc()).first())
    jobs = [job_dict(job) for job in db.query(Job).order_by(Job.fit_score.desc()).all()]
    focused_job = None
    if payload.job_id is not None:
        job_row = db.get(Job, payload.job_id)
        if not job_row:
            raise HTTPException(404, "Referenced opportunity not found.")
        focused_job = job_dict(job_row)
    return answer_career_question(payload.message, profile, resume, jobs, focused_job)


@app.get("/api/dashboard")
def dashboard(db: Session = Depends(get_db)):
    seed_demo_jobs(db)
    jobs = db.query(Job).all()
    latest_resume_rec = db.query(ResumeRecord).order_by(ResumeRecord.id.desc()).first()
    last_scan = db.query(ResearchSession).order_by(ResearchSession.id.desc()).first()
    return {
        "resume_status": "Uploaded" if latest_resume_rec else "Not uploaded",
        "total_opportunities": len(jobs),
        "live_opportunities": sum(not job.sample for job in jobs),
        "sample_opportunities": sum(bool(job.sample) for job in jobs),
        "saved_opportunities": sum(bool(job.saved) for job in jobs),
        "verified_open": sum(job.verification_status == "VERIFIED OPEN" for job in jobs),
        "strong_matches": sum(job.fit_score >= 75 for job in jobs),
        "excellent_matches": sum(job.fit_score >= 85 for job in jobs),
        "internships": sum(job.job_type == "Internship" for job in jobs),
        "full_time": sum(job.job_type == "Full-time" for job in jobs),
        "remote": sum(job.mode == "Remote" for job in jobs),
        "last_research": last_scan.created_at.isoformat() if last_scan and last_scan.created_at else None,
        "provider_configured": settings.search_configured,
        "search_providers": settings.configured_search_providers,
        "llm_configured": settings.llm_configured,
    }


@app.get("/api/export/{format}")
def export(
    format: str,
    saved_only: bool = Query(default=False),
    exclude_sample: bool = Query(default=False),
    db: Session = Depends(get_db),
):
    query = db.query(Job).order_by(Job.fit_score.desc(), Job.id.desc())
    if saved_only:
        query = query.filter(Job.saved.is_(True))
    if exclude_sample:
        query = query.filter(Job.sample.is_(False))
    jobs = [job_dict(job) for job in query.all()]
    profile = profile_dict(db.query(CandidateProfile).first())
    if format == "csv":
        content, media = export_csv(jobs), "text/csv"
        filename = "career-opportunities.csv"
    elif format == "json":
        content, media = export_json(jobs, profile), "application/json"
        filename = "career-research.json"
    elif format == "xlsx":
        content, media = export_xlsx(jobs), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        filename = "career-opportunities.xlsx"
    elif format == "pdf":
        content, media = export_pdf(jobs, profile), "application/pdf"
        filename = "career-report.pdf"
    else:
        raise HTTPException(404, "Unsupported export format.")
    return Response(content, media_type=media, headers={"Content-Disposition": f'attachment; filename="{filename}"'})


FRONTEND_DIST = (settings.base_dir / "frontend" / "dist").resolve()
if (FRONTEND_DIST / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="assets")


@app.get("/", include_in_schema=False)
def serve_root():
    index_file = FRONTEND_DIST / "index.html"
    if index_file.is_file():
        return FileResponse(index_file)
    return {"status": "ok", "message": "Career Scout AI API running. Build frontend/dist to serve the web UI."}


@app.get("/{full_path:path}", include_in_schema=False)
def serve_spa(full_path: str):
    if full_path == "api" or full_path.startswith("api/"):
        raise HTTPException(404, "API endpoint not found.")
    if FRONTEND_DIST.is_dir():
        candidate = (FRONTEND_DIST / full_path).resolve()
        if candidate.is_relative_to(FRONTEND_DIST) and candidate.is_file():
            return FileResponse(candidate)
        index_file = FRONTEND_DIST / "index.html"
        if index_file.is_file():
            return FileResponse(index_file)
    raise HTTPException(404, "Not found.")
