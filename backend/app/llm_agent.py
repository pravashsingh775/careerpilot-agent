import json
import re
from typing import Any

import httpx

from .config import settings


def _extract_json_block(text: str) -> dict[str, Any] | list[Any] | None:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        match = re.search(r"(\{.*\}|\[.*\])", cleaned, re.S)
        if match:
            try:
                return json.loads(match.group(1))
            except json.JSONDecodeError:
                return None
    return None


def _chat_completion(messages: list[dict[str, str]], temperature: float = 0.2, max_tokens: int = 1200) -> str | None:
    if not settings.llm_configured:
        return None
    url = f"{settings.openai_base_url.rstrip('/')}/chat/completions"
    headers = {
        "Authorization": f"Bearer {settings.openai_api_key.strip()}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": settings.openai_model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    try:
        with httpx.Client(timeout=30) as client:
            response = client.post(url, headers=headers, json=payload)
            response.raise_for_status()
            data = response.json()
            choices = data.get("choices") or []
            if not choices:
                return None
            return choices[0].get("message", {}).get("content", "").strip() or None
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        return None


def llm_analyze_resume(text: str) -> dict[str, Any] | None:
    if not settings.llm_configured or not text.strip():
        return None
    prompt = (
        "Extract structured career intelligence strictly from the provided resume text. "
        "Never invent projects, degrees, or metrics not present in the text. "
        "Return ONLY valid JSON with keys: "
        "name (string), professional_summary (string), skills (list of strings), "
        "strongest_projects (list of up to 5 concise strings), "
        "evidence_clusters (list of strings), experience_level (string), "
        "career_readiness (string), missing_skills (list of up to 6 practical gap skills), "
        "unsupported_claims (list of specific unquantified or unverified claims in the text), "
        "recommended_directions (list of up to 5 roles), cgpa (number or null), "
        "graduation_year (integer or null), degree (string), institution (string), location (string)."
    )
    content = _chat_completion(
        [
            {"role": "system", "content": prompt},
            {"role": "user", "content": text[:12000]},
        ],
        temperature=0.1,
        max_tokens=1100,
    )
    if not content:
        return None
    parsed = _extract_json_block(content)
    return parsed if isinstance(parsed, dict) else None


def llm_enrich_opportunities(
    raw_results: list[dict[str, Any]],
    profile: dict[str, Any],
    resume_analysis: dict[str, Any],
) -> list[dict[str, Any]] | None:
    if not settings.llm_configured or not raw_results:
        return None
    compact = [
        {
            "index": idx,
            "title": item.get("title", "")[:220],
            "url": item.get("url", ""),
            "snippet": item.get("snippet", "")[:900],
            "page_excerpt": item.get("page_excerpt", "")[:900],
            "http_status": item.get("http_status"),
        }
        for idx, item in enumerate(raw_results[:15])
    ]
    system_prompt = (
        "You are Career Scout AI, a strict opportunity analyst. "
        "Extract structured job metadata ONLY from the provided search results. "
        "Do NOT invent deadlines, salaries, or eligibility not supported by the snippet/page_excerpt. "
        "If an item is a blog post, listicle, or unrelated article rather than an actual job/internship/career page, set is_opportunity=false. "
        "Return ONLY a JSON array of objects with keys: "
        "index (int), is_opportunity (bool), company (string), title (string), "
        "job_type ('Internship'|'Full-time'|'Part-time'|'Contract'), "
        "mode ('Remote'|'Hybrid'|'On-site'|'Unknown'), location (string), "
        "category (string), company_category (string), required_skills (string, comma-separated), "
        "preferred_skills (string), eligibility (string), "
        "eligibility_status ('Eligible now'|'Eligible after graduation'|'Eligibility unclear'|'Not eligible'), "
        "verification_status ('VERIFIED OPEN'|'LIKELY OPEN'|'UNVERIFIED'|'WATCHLIST'|'CLOSED'), "
        "deadline (string), salary (string), posting_date (string)."
    )
    user_payload = {
        "candidate_profile": {
            "education": profile.get("education"),
            "graduation_year": profile.get("graduation_year"),
            "academic_status": profile.get("academic_status"),
            "location": profile.get("location"),
            "skills": profile.get("skills") or resume_analysis.get("skills", []),
        },
        "results": compact,
    }
    content = _chat_completion(
        [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": json.dumps(user_payload)},
        ],
        temperature=0.1,
        max_tokens=1600,
    )
    if not content:
        return None
    parsed = _extract_json_block(content)
    return parsed if isinstance(parsed, list) else None


def _local_career_advisor(
    message: str,
    profile: dict[str, Any],
    resume: dict[str, Any],
    jobs: list[dict[str, Any]],
    focused_job: dict[str, Any] | None,
) -> str:
    q = message.lower()
    analysis = resume.get("analysis") or {}
    skills = profile.get("skills") or analysis.get("skills") or []
    missing = analysis.get("missing_skills") or []
    directions = analysis.get("recommended_directions") or profile.get("career_interests") or []
    top_jobs = sorted(jobs, key=lambda j: j.get("fit_score", 0), reverse=True)[:5]

    if focused_job:
        req = [s.strip() for s in (focused_job.get("required_skills") or "").split(",") if s.strip()]
        lower_skills = {s.lower() for s in skills}
        overlap = [s for s in req if s.lower() in lower_skills]
        gaps = [s for s in req if s.lower() not in lower_skills]
        return (
            f"### Role Breakdown: {focused_job.get('title')} at {focused_job.get('company')}\n"
            f"- **Fit Score:** {focused_job.get('fit_score')}% ({focused_job.get('verification_status')})\n"
            f"- **Eligibility:** {focused_job.get('eligibility_status')} — {focused_job.get('eligibility') or 'Verify on official page'}\n"
            f"- **Matched Skills:** {', '.join(overlap) if overlap else 'General technical alignment'}\n"
            f"- **Skills to Highlight / Close:** {', '.join(gaps) if gaps else 'No major gaps listed in extracted requirements'}\n"
            f"- **Next Action:** Review the official posting before applying, and tailor 1–2 project bullets demonstrating {', '.join(overlap[:3] or skills[:3] or ['core engineering impact'])}."
        )

    if any(word in q for word in ["gap", "missing", "learn", "skill", "improve", "weak"]):
        lines = [
            "### Skill Gap & Readiness Assessment",
            f"- **Current Verified Skills ({len(skills)}):** {', '.join(skills[:15]) if skills else 'None extracted yet — upload a PDF resume or add skills in Profile.'}",
            f"- **Priority Gap Areas:** {', '.join(missing) if missing else 'Docker, Cloud deployment (AWS/GCP), System Design, Automated Testing'}",
        ]
        if analysis.get("unsupported_claims"):
            lines.append(f"- **Resume Evidence Gaps:** {'; '.join(analysis['unsupported_claims'][:3])}")
        lines.append("- **Recommended Action:** Build one deployable end-to-end project using FastAPI/Docker + tests and quantify latency, accuracy, or scale metrics on your resume.")
        return "\n".join(lines)

    if any(word in q for word in ["resume", "cv", "bullet", "project", "audit"]):
        projects = analysis.get("strongest_projects") or []
        return (
            "### Resume Audit Summary\n"
            f"- **Experience Level:** {analysis.get('experience_level', 'Student / Entry-level')}\n"
            f"- **Readiness:** {analysis.get('career_readiness', 'Upload a resume for full readiness analysis.')}\n"
            f"- **Extracted Projects ({len(projects)}):** {'; '.join(projects[:3]) if projects else 'No distinct project bullets detected.'}\n"
            f"- **Review Notes:** {'; '.join(analysis.get('unsupported_claims', [])) or 'Add measurable impact metrics and live GitHub/demo links to every major project.'}"
        )

    if any(word in q for word in ["apply", "top", "best", "match", "recommend", "internship", "job"]):
        if not top_jobs:
            return "No opportunities are currently loaded. Run a Career Scan to discover live openings or inspect sample opportunities."
        bullet_lines = []
        for job in top_jobs[:4]:
            tag = " [SAMPLE]" if job.get("sample") else ""
            bullet_lines.append(
                f"- **{job.get('title')}** at *{job.get('company')}*{tag} — **{job.get('fit_score')}%** ({job.get('verification_status')}, {job.get('eligibility_status')})"
            )
        return (
            "### Top Matched Opportunities\n"
            + "\n".join(bullet_lines)
            + "\n\n**Guidance:** Prioritize non-sample `VERIFIED OPEN` or `LIKELY OPEN` roles matching your `Eligible now` status, and confirm deadlines on the official posting."
        )

    return (
        "### Career Scout Advisory\n"
        f"- **Candidate:** {profile.get('name') or 'Candidate'} ({profile.get('academic_status')}, {profile.get('education')}, CGPA {profile.get('cgpa')})\n"
        f"- **Recommended Tracks:** {', '.join(directions[:5]) if directions else 'AI/ML Engineering, Python Backend, Software Engineering'}\n"
        f"- **Tracked Opportunities:** {len(jobs)} total ({sum(1 for j in jobs if not j.get('sample'))} live, {sum(1 for j in jobs if j.get('saved'))} saved)\n"
        "- **Ask me about:** *\"What skills am I missing?\"*, *\"Audit my resume\"*, or *\"Which top jobs should I apply to first?\"* (Configure `OPENAI_API_KEY` in `.env` for full LLM-powered coaching.)"
    )


def answer_career_question(
    message: str,
    profile: dict[str, Any],
    resume: dict[str, Any],
    jobs: list[dict[str, Any]],
    focused_job: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if settings.llm_configured:
        top_jobs = sorted(jobs, key=lambda j: j.get("fit_score", 0), reverse=True)[:8]
        context = {
            "profile": profile,
            "resume_analysis": resume.get("analysis") or {},
            "focused_job": focused_job,
            "top_opportunities": [
                {
                    "id": j.get("id"),
                    "company": j.get("company"),
                    "title": j.get("title"),
                    "job_type": j.get("job_type"),
                    "mode": j.get("mode"),
                    "location": j.get("location"),
                    "fit_score": j.get("fit_score"),
                    "verification_status": j.get("verification_status"),
                    "eligibility_status": j.get("eligibility_status"),
                    "required_skills": j.get("required_skills"),
                    "sample": j.get("sample"),
                    "official_url": j.get("official_url"),
                }
                for j in top_jobs
            ],
        }
        system_prompt = (
            "You are Career Scout AI, a rigorous, honest career advisor. "
            "Answer the user's question using ONLY the provided candidate profile, resume analysis, and tracked opportunities. "
            "Never fabricate job openings, salaries, or skills the candidate doesn't have. "
            "Clearly note if an opportunity is marked sample=true or UNVERIFIED. Keep advice concrete, concise, and actionable."
        )
        reply = _chat_completion(
            [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": f"Context:\n{json.dumps(context)}\n\nQuestion: {message}"},
            ],
            temperature=0.3,
            max_tokens=900,
        )
        if reply:
            return {"reply": reply, "mode": "llm", "model": settings.openai_model}

    return {
        "reply": _local_career_advisor(message, profile, resume, jobs, focused_job),
        "mode": "local_advisor",
        "model": "deterministic",
    }
