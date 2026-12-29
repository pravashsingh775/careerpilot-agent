import { describe, expect, it } from "vitest";
import { matchesViewCategory, NAV_ITEMS, safeExternalUrl, type Job } from "./App";

const makeJob = (overrides: Partial<Job>): Job => ({
  id: 1,
  company: "Acme",
  company_category: "",
  title: "AI Intern",
  job_type: "Internship",
  location: "Bengaluru",
  mode: "Remote",
  fit_score: 82,
  verification_status: "LIKELY OPEN",
  eligibility_status: "Eligible now",
  deadline: "",
  salary: "",
  official_url: "https://example.com",
  match_reason: "Good fit",
  sample: false,
  saved: false,
  application_status: "Interested",
  description: "",
  ...overrides,
});

describe("frontend core", () => {
  it("defines the required opportunity navigation", () => {
    const labels = NAV_ITEMS.map(([label]) => label);
    expect(labels).toContain("Live Opportunities");
    expect(labels).toContain("Career Analysis");
    expect(labels).toContain("Saved Opportunities");
  });

  it("filters views by company category, watchlist, and saved status", () => {
    const startup = makeJob({ company_category: "Startups, AI/ML startups" });
    const gcc = makeJob({ company_category: "GCCs, Product-Based Companies" });
    const watchlist = makeJob({ verification_status: "WATCHLIST" });
    const saved = makeJob({ saved: true });

    expect(matchesViewCategory(startup, "Startups")).toBe(true);
    expect(matchesViewCategory(gcc, "Startups")).toBe(false);
    expect(matchesViewCategory(gcc, "GCCs")).toBe(true);
    expect(matchesViewCategory(watchlist, "Watchlist")).toBe(true);
    expect(matchesViewCategory(startup, "Watchlist")).toBe(false);
    expect(matchesViewCategory(saved, "Saved Opportunities")).toBe(true);
    expect(matchesViewCategory(startup, "Saved Opportunities")).toBe(false);
  });

  it("rejects unsafe non-http URLs", () => {
    expect(safeExternalUrl("https://careers.example.com/job")).toBe("https://careers.example.com/job");
    expect(safeExternalUrl("javascript:alert(1)")).toBeNull();
    expect(safeExternalUrl("")).toBeNull();
  });
});
