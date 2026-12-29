import re


def _split_skills(raw: str) -> list[str]:
    if not raw:
        return []
    return [part.strip() for part in re.split(r"[,;/|]", raw) if part.strip()]


def calculate_match(profile: dict, resume_analysis: dict, job: dict) -> tuple[int, str]:
    title = job.get("title", "")
    description = job.get("description", "")
    req_raw = job.get("required_skills", "")
    pref_raw = job.get("preferred_skills", "")
    text = f"{title} {description} {req_raw} {pref_raw}".lower()

    # Merge profile skills and resume-extracted skills without letting one erase the other
    candidate_skills: list[str] = []
    seen = set()
    for src in (profile.get("skills") or [], resume_analysis.get("skills") or []):
        for skill in src:
            cleaned = str(skill).strip()
            if cleaned and cleaned.lower() not in seen:
                seen.add(cleaned.lower())
                candidate_skills.append(cleaned)

    matched_skills = [
        skill for skill in candidate_skills
        if re.search(rf"(?<![A-Za-z0-9_+#.]){re.escape(skill)}(?![A-Za-z0-9_+#.])", text, re.I)
    ]

    required_list = _split_skills(req_raw)
    missing_req = [
        req for req in required_list
        if req.lower() not in {m.lower() for m in matched_skills}
        and not any(req.lower() in s.lower() or s.lower() in req.lower() for s in candidate_skills)
    ]

    if required_list:
        coverage_ratio = len(matched_skills) / max(len(required_list), 1)
        skill_score = min(40, round(10 + coverage_ratio * 25 + min(len(matched_skills), 5) * 1))
    else:
        skill_score = min(40, 12 + len(matched_skills) * 7) if matched_skills else 10

    # Career direction & interest alignment (0-20)
    interests = [str(i).lower() for i in (profile.get("career_interests") or [])]
    directions = [str(d).lower() for d in (resume_analysis.get("recommended_directions") or [])]
    track_terms = set()
    for phrase in interests + directions:
        for token in re.findall(r"[a-z0-9+/#]+", phrase):
            if len(token) >= 2 and token not in {"engineer", "developer", "intern", "and", "of"}:
                track_terms.add(token)

    core_ai_terms = {"ai", "machine learning", "ml", "generative", "llm", "data", "python", "software", "backend", "research"}
    interest_hits = sum(1 for term in track_terms if term in text)
    core_hits = sum(1 for term in core_ai_terms if term in text)
    if interest_hits >= 2 or core_hits >= 2:
        direction_score = 20
    elif interest_hits == 1 or core_hits == 1:
        direction_score = 14
    else:
        direction_score = 6

    # Eligibility fit (0-20)
    eligibility_status = job.get("eligibility_status", "Eligibility unclear")
    eligibility_map = {
        "Eligible now": 20,
        "Eligibility unclear": 12,
        "Eligible after graduation": 6,
        "Not eligible": 0,
    }
    eligibility_score = eligibility_map.get(eligibility_status, 10)

    # Verification quality (0-10)
    verification_status = job.get("verification_status", "UNVERIFIED")
    verification_map = {
        "VERIFIED OPEN": 10,
        "LIKELY OPEN": 8,
        "WATCHLIST": 5,
        "UNVERIFIED": 4,
        "CLOSED": 0,
    }
    verification_score = verification_map.get(verification_status, 4)

    # Location & work mode fit (0-10)
    job_loc = job.get("location", "").lower()
    job_mode = job.get("mode", "").lower()
    cand_loc = profile.get("location", "").lower()
    cand_city = cand_loc.split(",")[0].strip() if cand_loc else ""
    if job_mode == "remote" or "remote" in job_loc or (cand_city and cand_city in job_loc):
        location_score = 10
    elif "india" in job_loc or any(city in job_loc for city in ("bengaluru", "bangalore", "hyderabad", "pune", "gurugram", "noida", "delhi", "mumbai", "chennai")):
        location_score = 8
    elif job_mode == "hybrid":
        location_score = 7
    else:
        location_score = 4

    total = skill_score + direction_score + eligibility_score + verification_score + location_score
    if verification_status == "CLOSED":
        total = min(total, 20)
    score = max(0, min(100, total))

    evidence = []
    if matched_skills:
        evidence.append(f"Resume skills overlap: {', '.join(matched_skills[:6])}")
    else:
        evidence.append("Limited direct skill keyword overlap in retrieved text")
    if missing_req:
        evidence.append(f"Gaps to review: {', '.join(missing_req[:3])}")
    if verification_status == "CLOSED":
        evidence.append("Posting appears closed or expired")
    elif verification_status == "UNVERIFIED":
        evidence.append("Official posting verification is still needed")
    elif verification_status == "VERIFIED OPEN":
        evidence.append("Official page responded and appears active")
    else:
        evidence.append("Role aligns with candidate direction; confirm details on official link")

    return score, "; ".join(evidence)
