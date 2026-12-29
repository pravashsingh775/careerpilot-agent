import re
from pathlib import Path

import fitz
import pdfplumber

from .llm_agent import llm_analyze_resume


SKILL_TERMS = [
    "Python", "Java", "C++", "C#", "Go", "Rust", "JavaScript", "TypeScript",
    "React", "Next.js", "Node.js", "FastAPI", "Flask", "Django", "Spring Boot",
    "Machine Learning", "Deep Learning", "TensorFlow", "PyTorch", "Scikit-learn",
    "Keras", "XGBoost", "Generative AI", "LLM", "RAG", "LangChain", "LangGraph",
    "Hugging Face", "Transformers", "Prompt Engineering", "Computer Vision",
    "OpenCV", "NLP", "SQL", "MySQL", "PostgreSQL", "SQLite", "MongoDB", "Redis",
    "Docker", "Kubernetes", "AWS", "GCP", "Azure", "Git", "GitHub", "CI/CD",
    "Linux", "REST API", "GraphQL", "Data Analysis", "Pandas", "NumPy",
    "Matplotlib", "Power BI", "Tableau", "Apache Spark", "System Design",
    "Data Structures", "Algorithms", "HTML", "CSS", "Tailwind CSS", "Testing",
    "Pytest",
]

_SKILL_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        term,
        re.compile(rf"(?<![A-Za-z0-9_+#.]){re.escape(term)}(?![A-Za-z0-9_+#]|\.[A-Za-z0-9])", re.IGNORECASE),
    )
    for term in SKILL_TERMS
]

ROLE_TRACKS = [
    ("AI/ML Engineering", {"python", "machine learning", "deep learning", "pytorch", "tensorflow", "scikit-learn"}),
    ("Generative AI Engineering", {"generative ai", "llm", "rag", "langchain", "langgraph", "hugging face", "prompt engineering"}),
    ("Computer Vision / NLP", {"computer vision", "opencv", "nlp", "transformers"}),
    ("Python Backend Development", {"python", "fastapi", "django", "flask", "sql", "postgresql", "rest api", "docker"}),
    ("Full-Stack / Frontend Engineering", {"react", "next.js", "node.js", "typescript", "javascript", "html", "css"}),
    ("Data Science & Analytics", {"pandas", "numpy", "data analysis", "sql", "power bi", "tableau", "matplotlib"}),
]

GAP_CANDIDATES = [
    "Docker", "AWS", "System Design", "CI/CD", "Pytest", "PostgreSQL", "Kubernetes", "LangGraph"
]

NOISE_NAME_WORDS = {"resume", "curriculum vitae", "cv", "profile", "portfolio", "summary"}


def extract_skills_from_text(text: str) -> list[str]:
    found = []
    for term, pattern in _SKILL_PATTERNS:
        if pattern.search(text):
            found.append(term)
    return found


def _extract_name(lines: list[str]) -> str:
    for line in lines[:5]:
        cleaned = line.strip(" |-•")
        if not cleaned or len(cleaned) > 80:
            continue
        lower = cleaned.lower()
        if lower in NOISE_NAME_WORDS or "@" in cleaned or "http" in lower:
            continue
        if re.search(r"\d{5,}", cleaned):
            continue
        return cleaned[:200]
    return ""


def _extract_projects(text: str) -> list[str]:
    project_section = re.search(
        r"(?:projects?|work\s+samples?|key\s+projects?)\s*[:\n](.*?)(?:\n(?:experience|work\s+experience|education|achievements?|certifications?|skills|publications?)\b|$)",
        text,
        re.I | re.S,
    )
    if not project_section:
        return []
    projects = []
    for raw_line in project_section.group(1).splitlines():
        line = raw_line.strip(" -*•\t")
        if len(line) > 15 and not line.lower().startswith(("page ", "http")):
            projects.append(line[:240])
        if len(projects) >= 6:
            break
    return projects


def _recommend_directions(skills: list[str]) -> list[str]:
    lower_skills = {s.lower() for s in skills}
    scored = []
    for track, keywords in ROLE_TRACKS:
        overlap = len(lower_skills & keywords)
        if overlap:
            scored.append((overlap, track))
    scored.sort(reverse=True)
    directions = [track for _, track in scored[:4]]
    return directions or ["AI/ML Engineering", "Python Backend Development", "Data Analysis", "Software Engineering"]


def _detect_unsupported_claims(text: str, projects: list[str], github_url: str) -> list[str]:
    notes = []
    has_metrics = bool(re.search(r"\b\d+(?:\.\d+)?%|\b\d+x\b|\b\d{2,}\s*(?:users|requests|ms|samples|images|records)\b", text, re.I))
    if not has_metrics:
        notes.append("Project impact lacks quantitative metrics (accuracy, latency, users, or throughput).")
    if not github_url:
        notes.append("No GitHub or public repository link found to verify code/project artifacts.")
    if not projects:
        notes.append("No dedicated Projects section parsed; verify project evidence manually.")
    if re.search(r"\b(expert|mastery|proficient in all|world[- ]class)\b", text, re.I):
        notes.append("Broad proficiency claims should be backed by concrete deliverables.")
    return notes or ["All primary technical claims align with extracted skills/projects; verify links during review."]


def _fallback_pdfplumber(path: Path) -> tuple[str, int]:
    parts = []
    count = 0
    with pdfplumber.open(path) as pdf:
        count = len(pdf.pages)
        for page in pdf.pages:
            parts.append((page.extract_text() or "").strip())
    return "\n".join(parts).strip(), count


def extract_pdf(path: Path) -> dict:
    text_parts = []
    page_count = 0
    scanned_pages = 0
    error = ""

    try:
        with fitz.open(path) as document:
            page_count = len(document)
            for page in document:
                page_text = page.get_text("text").strip()
                if len(page_text) < 40:
                    scanned_pages += 1
                text_parts.append(page_text)
    except Exception as exc:
        error = f"PDF extraction failed: {type(exc).__name__}"

    text = "\n".join(part for part in text_parts if part).strip()

    # Fallback to pdfplumber when PyMuPDF produces empty or sparse output
    if len(text) < 60 and not error:
        try:
            plumber_text, plumber_pages = _fallback_pdfplumber(path)
            if len(plumber_text) > len(text):
                text = plumber_text
                page_count = page_count or plumber_pages
        except Exception:
            pass

    ocr_used = False
    if scanned_pages and not text:
        error = "Scanned PDF detected, but OCR is not configured. Install Tesseract and OCR dependencies to continue."
    elif scanned_pages and text and scanned_pages < page_count:
        error = f"{scanned_pages} of {page_count} page(s) appear image-based/text-poor; OCR is not enabled."

    skills = extract_skills_from_text(text)
    lower_skills = {s.lower() for s in skills}
    cgpa_match = re.search(r"(?:CGPA|GPA)\s*[:\-]?\s*(\d{1,2}(?:\.\d{1,2})?)", text, re.I)
    graduation_match = re.search(r"(?:graduation|graduating|batch|expected|class\s+of)[^\n]{0,30}(20\d{2})", text, re.I)
    email_match = re.search(r"[A-Za-z0-9_.+-]+@[A-Za-z0-9-]+\.[A-Za-z0-9-.]+", text)
    phone_match = re.search(r"(?:\+?\d{1,3}[\s-]?)?\(?\d{3,5}\)?[\s-]?\d{3,5}[\s-]?\d{3,5}", text)
    github_match = re.search(r"https?://(?:www\.)?github\.com/[A-Za-z0-9_.-]+", text, re.I)
    linkedin_match = re.search(r"https?://(?:www\.)?linkedin\.com/in/[A-Za-z0-9_.-]+", text, re.I)

    lines = [line.strip() for line in text.splitlines() if line.strip()]
    name = _extract_name(lines)

    if not text:
        return {
            "name": name,
            "page_count": page_count,
            "ocr_used": ocr_used,
            "extracted_text": "",
            "error": error,
            "analysis": {
                "professional_summary": "Resume text could not be extracted.",
                "skills": [],
                "evidence_clusters": [],
                "strongest_projects": [],
                "experience_level": "Unknown",
                "career_readiness": "Requires readable resume content.",
                "missing_skills": [],
                "unsupported_claims": [],
                "recommended_directions": [],
                "contact": {
                    "email": email_match.group(0) if email_match else "",
                    "github": "",
                    "linkedin": "",
                },
            },
        }

    strongest_projects = _extract_projects(text)
    recommended_directions = _recommend_directions(skills)
    missing_skills = [term for term in GAP_CANDIDATES if term.lower() not in lower_skills][:6]
    github_url = github_match.group(0) if github_match else ""
    linkedin_url = linkedin_match.group(0) if linkedin_match else ""
    unsupported_claims = _detect_unsupported_claims(text, strongest_projects, github_url)

    cgpa_val = None
    if cgpa_match:
        parsed_cgpa = float(cgpa_match.group(1))
        if 0.0 <= parsed_cgpa <= 10.0:
            cgpa_val = parsed_cgpa

    grad_year = int(graduation_match.group(1)) if graduation_match else None
    exp_level = "Experienced / Graduate" if re.search(r"\b(\d+\+?\s*years?\s+of\s+experience|senior|lead)\b", text, re.I) else "Entry-level / Student"
    readiness = (
        f"Strong technical baseline ({len(skills)} verified skills, {len(strongest_projects)} project signals)."
        if len(skills) >= 6 and strongest_projects
        else "Developing baseline; highlight measurable project outcomes and deployable artifacts."
    )

    summary_head = " ".join(lines[:4])[:400]
    analysis = {
        "professional_summary": f"Candidate profile extracted from resume. {summary_head}",
        "skills": skills,
        "evidence_clusters": strongest_projects[:5],
        "strongest_projects": strongest_projects[:5],
        "experience_level": exp_level,
        "career_readiness": readiness,
        "missing_skills": missing_skills,
        "unsupported_claims": unsupported_claims,
        "recommended_directions": recommended_directions,
        "cgpa": cgpa_val,
        "graduation_year": grad_year,
        "contact": {
            "email": email_match.group(0) if email_match else "",
            "phone": phone_match.group(0).strip() if phone_match else "",
            "github": github_url,
            "linkedin": linkedin_url,
        },
        "analysis_source": "deterministic",
    }

    llm_data = llm_analyze_resume(text)
    if llm_data:
        if llm_data.get("name") and isinstance(llm_data["name"], str):
            name = llm_data["name"].strip()[:200] or name
        for key in ("professional_summary", "experience_level", "career_readiness"):
            if isinstance(llm_data.get(key), str) and llm_data[key].strip():
                analysis[key] = llm_data[key].strip()
        for list_key in ("strongest_projects", "evidence_clusters", "missing_skills", "unsupported_claims", "recommended_directions"):
            val = llm_data.get(list_key)
            if isinstance(val, list) and val:
                analysis[list_key] = [str(item).strip() for item in val if str(item).strip()][:6]
        if isinstance(llm_data.get("skills"), list) and llm_data["skills"]:
            merged = list(dict.fromkeys(skills + [str(s).strip() for s in llm_data["skills"] if str(s).strip()]))
            analysis["skills"] = merged
        if isinstance(llm_data.get("cgpa"), (int, float)) and 0 <= float(llm_data["cgpa"]) <= 10:
            analysis["cgpa"] = float(llm_data["cgpa"])
        if isinstance(llm_data.get("graduation_year"), int) and 1990 <= llm_data["graduation_year"] <= 2040:
            analysis["graduation_year"] = llm_data["graduation_year"]
        analysis["analysis_source"] = "llm+deterministic"

    return {
        "name": name,
        "page_count": page_count,
        "ocr_used": ocr_used,
        "extracted_text": text,
        "error": error,
        "analysis": analysis,
    }
