import ipaddress
import re
import socket
from urllib.parse import urlparse

import httpx

from .config import settings
from .llm_agent import llm_enrich_opportunities
from .resume_parser import extract_skills_from_text


ROLE_QUERIES = {
    "AI/ML": ["AI engineer internship", "machine learning intern", "generative AI intern", "junior ML engineer"],
    "Software": ["software engineering intern", "graduate engineer trainee", "associate software engineer"],
    "Data": ["data science intern", "data analyst intern", "junior data analyst"],
}

ATS_DOMAINS = {
    "boards.greenhouse.io",
    "jobs.lever.co",
    "jobs.ashbyhq.com",
    "apply.workable.com",
    "myworkdayjobs.com",
    "smartrecruiters.com",
    "icims.com",
    "bamboohr.com",
}

AGGREGATOR_DOMAINS = {
    "linkedin.com",
    "indeed.com",
    "naukri.com",
    "internshala.com",
    "wellfound.com",
    "glassdoor.com",
    "glassdoor.co.in",
    "foundit.in",
    "unstop.com",
}

KNOWN_CITIES = [
    "Bengaluru", "Bangalore", "Hyderabad", "Pune", "Gurugram", "Gurgaon",
    "Noida", "Delhi", "NCR", "Mumbai", "Chennai", "Kolkata", "Gwalior", "Remote", "India",
]

CLOSED_SIGNALS = (
    "no longer accepting applications",
    "position has been filled",
    "job is closed",
    "this job has expired",
    "application closed",
    "posting has expired",
    "404 page not found",
)

OPEN_SIGNALS = (
    "apply now",
    "submit application",
    "apply for this",
    "responsibilities",
    "qualifications",
    "requirements",
    "about the role",
)


def generate_queries(profile: dict, mode: str = "quick", location: str = "", company: str = "") -> list[str]:
    directions: list[str] = []
    if mode in ("quick", "ai"):
        directions.extend(ROLE_QUERIES["AI/ML"])
    if mode in ("quick", "fulltime"):
        directions.extend(ROLE_QUERIES["Software"])
    if mode in ("deep", "all"):
        directions.extend(ROLE_QUERIES["AI/ML"] + ROLE_QUERIES["Software"] + ROLE_QUERIES["Data"])
    if mode == "internship":
        directions = [
            q for q in ROLE_QUERIES["AI/ML"] + ROLE_QUERIES["Software"] + ROLE_QUERIES["Data"]
            if "intern" in q.lower()
        ]
    if mode == "fulltime":
        directions = [
            q for q in ROLE_QUERIES["AI/ML"] + ROLE_QUERIES["Software"] + ROLE_QUERIES["Data"]
            if "intern" not in q.lower()
        ]

    # Incorporate candidate interests in deep/all mode
    if mode in ("deep", "all"):
        for interest in (profile.get("career_interests") or [])[:3]:
            cleaned = str(interest).strip()
            if cleaned:
                directions.append(f"{cleaned} opening")

    place = (location or profile.get("location") or "India").strip()
    target_company = company.strip()

    queries: list[str] = []
    seen = set()
    for query in directions:
        if target_company:
            formatted = f'{target_company} {query} {place} careers OR apply'
        else:
            formatted = f'{query} jobs {place} "apply"'
        key = formatted.lower()
        if key not in seen:
            seen.add(key)
            queries.append(formatted)
    return queries


class TavilyProvider:
    name = "Tavily"

    def available(self) -> bool:
        return bool(settings.tavily_api_key.strip())

    def search(self, queries: list[str], max_queries: int = 8) -> tuple[list[dict], list[dict]]:
        if not self.available():
            return [], [{"source": self.name, "status": "NOT_CONFIGURED", "detail": "TAVILY_API_KEY is missing"}]
        results = []
        coverage = []
        with httpx.Client(timeout=20) as client:
            for query in queries[:max_queries]:
                try:
                    response = client.post(
                        "https://api.tavily.com/search",
                        json={
                            "api_key": settings.tavily_api_key.strip(),
                            "query": query,
                            "search_depth": "advanced",
                            "max_results": 5,
                        },
                    )
                    response.raise_for_status()
                    items = response.json().get("results", [])
                    for item in items:
                        results.append({
                            "title": item.get("title", ""),
                            "url": item.get("url", ""),
                            "snippet": item.get("content", ""),
                            "source": self.name,
                        })
                    coverage.append({"source": self.name, "status": "SEARCHED", "query": query, "hits": len(items)})
                except httpx.HTTPError as exc:
                    coverage.append({"source": self.name, "status": "FAILED", "query": query, "detail": type(exc).__name__})
        return results, coverage


class BraveProvider:
    name = "Brave"

    def available(self) -> bool:
        return bool(settings.brave_api_key.strip())

    def search(self, queries: list[str], max_queries: int = 6) -> tuple[list[dict], list[dict]]:
        if not self.available():
            return [], [{"source": self.name, "status": "NOT_CONFIGURED", "detail": "BRAVE_API_KEY is missing"}]
        results = []
        coverage = []
        headers = {
            "Accept": "application/json",
            "X-Subscription-Token": settings.brave_api_key.strip(),
        }
        with httpx.Client(timeout=20) as client:
            for query in queries[:max_queries]:
                try:
                    response = client.get(
                        "https://api.search.brave.com/res/v1/web/search",
                        headers=headers,
                        params={"q": query, "count": 5},
                    )
                    response.raise_for_status()
                    items = response.json().get("web", {}).get("results", [])
                    for item in items:
                        results.append({
                            "title": item.get("title", ""),
                            "url": item.get("url", ""),
                            "snippet": item.get("description", ""),
                            "source": self.name,
                        })
                    coverage.append({"source": self.name, "status": "SEARCHED", "query": query, "hits": len(items)})
                except httpx.HTTPError as exc:
                    coverage.append({"source": self.name, "status": "FAILED", "query": query, "detail": type(exc).__name__})
        return results, coverage


class BingProvider:
    name = "Bing"

    def available(self) -> bool:
        return bool(settings.bing_api_key.strip())

    def search(self, queries: list[str], max_queries: int = 6) -> tuple[list[dict], list[dict]]:
        if not self.available():
            return [], [{"source": self.name, "status": "NOT_CONFIGURED", "detail": "BING_API_KEY is missing"}]
        results = []
        coverage = []
        headers = {"Ocp-Apim-Subscription-Key": settings.bing_api_key.strip()}
        with httpx.Client(timeout=20) as client:
            for query in queries[:max_queries]:
                try:
                    response = client.get(
                        "https://api.bing.microsoft.com/v7.0/search",
                        headers=headers,
                        params={"q": query, "count": 5},
                    )
                    response.raise_for_status()
                    items = response.json().get("webPages", {}).get("value", [])
                    for item in items:
                        results.append({
                            "title": item.get("name", ""),
                            "url": item.get("url", ""),
                            "snippet": item.get("snippet", ""),
                            "source": self.name,
                        })
                    coverage.append({"source": self.name, "status": "SEARCHED", "query": query, "hits": len(items)})
                except httpx.HTTPError as exc:
                    coverage.append({"source": self.name, "status": "FAILED", "query": query, "detail": type(exc).__name__})
        return results, coverage


def run_search_providers(queries: list[str], mode: str = "quick") -> tuple[list[dict], list[dict], list[str]]:
    providers = [TavilyProvider(), BraveProvider(), BingProvider()]
    available_providers = [provider for provider in providers if provider.available()]
    if not available_providers:
        return [], [
            {
                "source": "Search Providers",
                "status": "NOT_CONFIGURED",
                "detail": "Configure TAVILY_API_KEY, BRAVE_API_KEY, or BING_API_KEY in .env to run live searches.",
            }
        ], []

    max_queries = 10 if mode in ("deep", "all") else 6
    all_results: list[dict] = []
    all_coverage: list[dict] = []
    used_names: list[str] = []

    for provider in available_providers:
        used_names.append(provider.name)
        items, coverage = provider.search(queries, max_queries=max_queries)
        all_results.extend(items)
        all_coverage.extend(coverage)

    return all_results, all_coverage, used_names


def _is_safe_public_url(url: str) -> bool:
    try:
        parsed = urlparse(url)
    except ValueError:
        return False
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return False
    host = parsed.hostname.lower()
    if host in ("localhost", "127.0.0.1", "0.0.0.0", "::1") or host.endswith(".local"):
        return False
    try:
        infos = socket.getaddrinfo(host, None)
        for info in infos:
            ip_str = info[4][0].split("%")[0]
            ip_obj = ipaddress.ip_address(ip_str)
            if ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local or ip_obj.is_reserved or ip_obj.is_multicast:
                return False
    except (socket.gaierror, ValueError):
        return False
    return True


def verify_and_fetch_page(url: str) -> dict:
    if not _is_safe_public_url(url):
        return {"http_status": None, "page_excerpt": "", "signal": "skipped_unsafe"}
    try:
        with httpx.Client(
            timeout=6,
            follow_redirects=True,
            headers={"User-Agent": "CareerScoutAI/1.0 (+https://localhost)"},
        ) as client:
            response = client.get(url)
            status = response.status_code
            content_type = response.headers.get("content-type", "").lower()
            if "text/html" not in content_type and "text/plain" not in content_type:
                return {"http_status": status, "page_excerpt": "", "signal": "non_html"}
            raw_html = response.text[:65536]
            text = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", raw_html, flags=re.I | re.S)
            text = re.sub(r"<[^>]+>", " ", text)
            text = re.sub(r"\s+", " ", text).strip()
            lower = text.lower()
            if status in (404, 410) or any(sig in lower for sig in CLOSED_SIGNALS):
                signal = "closed"
            elif 200 <= status < 300 and any(sig in lower for sig in OPEN_SIGNALS):
                signal = "verified_open"
            elif 200 <= status < 300:
                signal = "likely_open"
            else:
                signal = "unverified"
            return {"http_status": status, "page_excerpt": text[:2500], "signal": signal}
    except httpx.HTTPError:
        return {"http_status": None, "page_excerpt": "", "signal": "unreachable"}


def classify_company(name: str, description: str = "", url: str = "") -> list[str]:
    combined = f"{name} {description} {url}".lower()
    categories = []

    if any(term in combined for term in ["research", "institute", "university", "iit", "iiit", "nit", "gov", ".ac.in", ".edu", "drdo", "isro", "labs"]):
        categories.append("Research laboratories and academic institutions")
        categories.append("Research & Government")
    if any(term in combined for term in ["global capability", "gcc", "microsoft", "google", "amazon", "nvidia", "qualcomm", "intel", "adobe", "goldman", "jpmorgan", "walmart global"]):
        categories.append("GCCs")
        categories.append("Product-Based Companies")
    if any(term in combined for term in ["tcs", "infosys", "wipro", "hcl", "tech mahindra", "cognizant", "accenture", "capgemini", "consult", "service"]):
        categories.append("IT consulting companies")
        categories.append("Service-Based Companies")
    if any(term in combined for term in ["startup", "wellfound", "ycombinator", "seed", "series a", "series b", "ai labs", "genai", "saas"]):
        categories.append("AI/ML startups" if "ai" in combined else "Technology startups")
        categories.append("Startups")
    if any(term in combined for term in ["product", "saas", "platform", "software", "cloud", "systems"]):
        categories.append("Product-Based Companies")

    if not categories:
        categories.extend(["Technology company", "Product-Based Companies"])
    return list(dict.fromkeys(categories))


def deduplicate_jobs(items: list[dict]) -> list[dict]:
    unique = {}
    seen_urls = set()
    for item in items:
        url = (item.get("official_url") or item.get("application_url") or "").strip().lower()
        key = (
            item.get("company", "").strip().lower(),
            item.get("title", "").strip().lower(),
            item.get("location", "").strip().lower(),
            url,
        )
        if url and url in seen_urls:
            continue
        if key not in unique:
            unique[key] = item
            if url:
                seen_urls.add(url)
    return list(unique.values())


def _extract_company_from_result(title: str, url: str, target_company: str = "") -> tuple[str, str]:
    if target_company:
        return target_company, title

    # Patterns like "AI Intern at Acme Corp" or "Acme Corp - AI Intern"
    at_match = re.search(r"^(?P<role>.+?)\s+(?:at|@)\s+(?P<company>[A-Z][A-Za-z0-9&.,' -]{1,50}?)(?:\s*[|\-–—].*)?$", title)
    if at_match:
        return at_match.group("company").strip(), at_match.group("role").strip()

    sep_match = re.split(r"\s+[|\-–—]\s+", title)
    if len(sep_match) >= 2:
        left, right = sep_match[0].strip(), sep_match[-1].strip()
        role_words = ("intern", "engineer", "developer", "scientist", "analyst", "trainee", "research", "fellow")
        if any(w in left.lower() for w in role_words) and not any(w in right.lower() for w in role_words):
            if len(right) <= 45 and not any(bad in right.lower() for bad in ("linkedin", "indeed", "glassdoor", "naukri", "internshala")):
                return right, left
        if any(w in right.lower() for w in role_words) and len(left) <= 45:
            return left, right

    parsed = urlparse(url)
    host = (parsed.hostname or "").lower().removeprefix("www.")
    if host in ("jobs.lever.co", "boards.greenhouse.io", "jobs.ashbyhq.com"):
        parts = [p for p in parsed.path.split("/") if p]
        if parts:
            return parts[0].replace("-", " ").title(), title

    for domain in AGGREGATOR_DOMAINS:
        if host.endswith(domain):
            return "Listed via " + domain.split(".")[0].title(), title

    core = host.split(".")[0]
    if core in ("careers", "jobs", "apply", "talent") and len(host.split(".")) >= 2:
        core = host.split(".")[1]
    return (core.replace("-", " ").title() if core else "Publicly listed employer"), title


def _detect_location(text: str, fallback_location: str = "") -> str:
    for city in KNOWN_CITIES:
        if re.search(rf"\b{re.escape(city)}\b", text, re.I):
            return "Bengaluru" if city.lower() == "bangalore" else city
    if fallback_location:
        return fallback_location.split(",")[0].strip()
    return "India"


def _detect_mode(text: str) -> str:
    lower = text.lower()
    if "remote" in lower or "work from home" in lower or "wfh" in lower:
        return "Remote"
    if "hybrid" in lower:
        return "Hybrid"
    if "on-site" in lower or "onsite" in lower or "in-office" in lower:
        return "On-site"
    return "Unknown"


def _detect_category(title: str, snippet: str) -> str:
    combined = f"{title} {snippet}".lower()
    if any(w in combined for w in ("ai", "machine learning", "ml", "deep learning", "generative", "llm", "nlp", "computer vision")):
        return "AI/ML"
    if any(w in combined for w in ("data science", "data analyst", "analytics", "bi ")):
        return "Data Science"
    if "research" in combined:
        return "Research"
    return "Software"


def _detect_eligibility(text: str, profile: dict) -> tuple[str, str]:
    lower = text.lower()
    status = (profile.get("academic_status") or "").lower()
    grad_year = profile.get("graduation_year")

    if any(phrase in lower for phrase in ("currently enrolled", "pursuing", "b.tech", "undergraduate", "student", "pre-final", "3rd year", "third year")):
        return "Eligible now", "Matches current undergraduate/student criteria mentioned in retrieved text."
    if grad_year and str(grad_year) in lower:
        return "Eligible now", f"Mentions batch/year {grad_year}."
    if "intern" in lower and ("student" in status or "year" in status):
        return "Eligible now", "Internship role aligns with current student status; confirm semester availability."
    if any(phrase in lower for phrase in ("2+ years experience", "3+ years experience", "5+ years", "senior engineer")):
        return "Not eligible", "Requires multiple years of prior full-time experience."
    if any(phrase in lower for phrase in ("fresh graduate", "2024 batch", "2025 batch", "completed degree")):
        return "Eligible after graduation", "Targeted at graduates; confirm current-year eligibility."
    return "Eligibility unclear", "Not explicitly stated in retrieved evidence; check official posting."


def normalize_live_results(
    raw_results: list[dict],
    profile: dict | None = None,
    resume_analysis: dict | None = None,
    verify_links: bool = False,
    target_company: str = "",
    fallback_location: str = "",
) -> list[dict]:
    profile = profile or {}
    resume_analysis = resume_analysis or {}

    enriched_inputs = []
    verified_count = 0
    for item in raw_results:
        copy_item = dict(item)
        url = copy_item.get("url", "")
        if verify_links and settings.verify_urls_during_scan and url and verified_count < settings.max_verify_urls:
            check = verify_and_fetch_page(url)
            copy_item.update(check)
            verified_count += 1
        enriched_inputs.append(copy_item)

    llm_rows = llm_enrich_opportunities(enriched_inputs, profile, resume_analysis) if enriched_inputs else None
    llm_by_index = {}
    if llm_rows:
        for row in llm_rows:
            if isinstance(row, dict) and isinstance(row.get("index"), int):
                llm_by_index[row["index"]] = row

    normalized = []
    for idx, item in enumerate(enriched_inputs):
        llm_row = llm_by_index.get(idx)
        if llm_row and llm_row.get("is_opportunity") is False:
            continue

        raw_title = item.get("title", "Matching technical role")
        url = item.get("url", "")
        snippet = item.get("snippet", "")
        excerpt = item.get("page_excerpt", "")
        combined_text = f"{raw_title} {snippet} {excerpt}"

        parsed_company, parsed_title = _extract_company_from_result(raw_title, url, target_company=target_company)
        company = (llm_row.get("company") if llm_row and llm_row.get("company") else parsed_company)[:200]
        title = (llm_row.get("title") if llm_row and llm_row.get("title") else parsed_title)[:300]

        lower_title = title.lower()
        default_type = "Internship" if ("intern" in lower_title or "fellow" in lower_title or "trainee" in lower_title) else "Full-time"
        job_type = (llm_row.get("job_type") if llm_row and llm_row.get("job_type") in ("Internship", "Full-time", "Part-time", "Contract") else default_type)

        location = (llm_row.get("location") if llm_row and llm_row.get("location") else _detect_location(combined_text, fallback_location))[:300]
        mode = (llm_row.get("mode") if llm_row and llm_row.get("mode") in ("Remote", "Hybrid", "On-site", "Unknown") else _detect_mode(combined_text))
        category = (llm_row.get("category") if llm_row and llm_row.get("category") else _detect_category(title, combined_text))[:200]

        extracted_skills = extract_skills_from_text(combined_text)
        req_skills = llm_row.get("required_skills") if llm_row and llm_row.get("required_skills") else ", ".join(extracted_skills[:10])
        pref_skills = llm_row.get("preferred_skills", "") if llm_row else ""

        elig_status, elig_note = _detect_eligibility(combined_text, profile)
        if llm_row and llm_row.get("eligibility_status") in ("Eligible now", "Eligible after graduation", "Eligibility unclear", "Not eligible"):
            elig_status = llm_row["eligibility_status"]
        if llm_row and llm_row.get("eligibility"):
            elig_note = str(llm_row["eligibility"])

        signal = item.get("signal", "")
        if signal == "closed":
            verification_status = "CLOSED"
        elif signal == "verified_open":
            verification_status = "VERIFIED OPEN"
        elif signal == "likely_open":
            verification_status = "LIKELY OPEN"
        elif llm_row and llm_row.get("verification_status") in ("VERIFIED OPEN", "LIKELY OPEN", "UNVERIFIED", "WATCHLIST", "CLOSED"):
            verification_status = llm_row["verification_status"]
        else:
            verification_status = "LIKELY OPEN"

        salary_match = re.search(r"(?:₹|INR|Rs\.?|\$)\s?\d[\d,]*(?:\s*[-–]\s*(?:₹|INR|Rs\.?|\$)?\s?\d[\d,]*)?(?:\s*(?:LPA|per\s+month|/month|/mo|/year|k))?", combined_text, re.I)
        salary = (llm_row.get("salary") if llm_row and llm_row.get("salary") else (salary_match.group(0).strip() if salary_match else ""))[:200]
        deadline = (llm_row.get("deadline") if llm_row and llm_row.get("deadline") else "")[:100]
        posting_date = (llm_row.get("posting_date") if llm_row and llm_row.get("posting_date") else "")[:100]

        company_categories = classify_company(company, combined_text, url)
        if llm_row and llm_row.get("company_category"):
            company_categories = list(dict.fromkeys([str(llm_row["company_category"])] + company_categories))

        normalized.append({
            "company": company,
            "company_category": ", ".join(company_categories),
            "title": title,
            "job_type": job_type,
            "location": location,
            "mode": mode,
            "category": category,
            "official_url": url,
            "application_url": url,
            "secondary_url": "",
            "description": (snippet or excerpt)[:3000],
            "required_skills": req_skills,
            "preferred_skills": pref_skills,
            "eligibility": elig_note,
            "eligibility_status": elig_status,
            "verification_status": verification_status,
            "deadline": deadline,
            "salary": salary,
            "posting_date": posting_date,
            "sample": False,
            "fit_score": 55,
            "match_reason": "Live search result; verify the official page before applying.",
        })
    return deduplicate_jobs(normalized)
