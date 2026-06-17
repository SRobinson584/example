// Pure helpers for deriving dashboard metrics from raw API records.
// Kept side-effect free so they're easy to reason about and test.

// Current review period, e.g. "2026-H1". H1 = Jan–Jun, H2 = Jul–Dec.
export function currentPeriod(now = new Date()) {
  const half = now.getMonth() < 6 ? 1 : 2;
  return `${now.getFullYear()}-H${half}`;
}

// Most recent review by review date (returns null if none).
export function latestReview(reviews = []) {
  if (reviews.length === 0) return null;
  return [...reviews].sort((a, b) =>
    a.reviewed_on < b.reviewed_on ? 1 : -1
  )[0];
}

// True when the latest review rating is below the one before it.
export function trendDeclining(reviews = []) {
  if (reviews.length < 2) return false;
  const sorted = [...reviews].sort((a, b) =>
    a.reviewed_on < b.reviewed_on ? -1 : 1
  );
  return sorted[sorted.length - 1].rating < sorted[sorted.length - 2].rating;
}

// Number of competencies where the employee is below the required level.
export function gapCount(skills = []) {
  return skills.filter((s) => s.current_level < s.required_level).length;
}

// Training completion as { completed, total, pct }.
export function trainingProgress(training = []) {
  const total = training.length;
  const completed = training.filter((t) => t.status === "completed").length;
  const pct = total === 0 ? 0 : Math.round((completed / total) * 100);
  return { completed, total, pct };
}

// ---- Classification heuristics (documented so the labels are explainable) ----

// High performer: most recent rating is 4 or 5.
export function isHighPerformer(reviews = []) {
  const r = latestReview(reviews);
  return !!r && r.rating >= 4;
}

// Promotion candidate: high performer with no outstanding skill gaps.
export function isPromotionCandidate(reviews = [], skills = []) {
  return isHighPerformer(reviews) && gapCount(skills) === 0;
}

// Attrition risk: low latest rating, a declining trend, or a weak rating
// combined with several skill gaps.
export function isAttritionRisk(reviews = [], skills = []) {
  const r = latestReview(reviews);
  if (!r) return false;
  if (r.rating <= 2) return true;
  if (trendDeclining(reviews)) return true;
  return r.rating <= 3 && gapCount(skills) >= 2;
}

// A team member needs a review when they have none for the current period.
export function needsReview(reviews = [], period = currentPeriod()) {
  return !reviews.some((r) => r.review_period === period);
}

// ---- Org-wide report aggregates (people = [{ employee, reviews, skills, training }]) ----

// Employees who have at least one competency below the required level,
// with the list of gaps for each.
export function employeesWithGaps(people = []) {
  return people
    .map((p) => ({
      employee: p.employee,
      gaps: p.skills.filter((s) => s.current_level < s.required_level),
    }))
    .filter((x) => x.gaps.length > 0);
}

// Training counts and completion rate across everyone.
export function trainingSummary(people = []) {
  const all = people.flatMap((p) => p.training);
  const count = (status) => all.filter((t) => t.status === status).length;
  const total = all.length;
  const completed = count("completed");
  return {
    total,
    completed,
    in_progress: count("in_progress"),
    planned: count("planned"),
    pct: total === 0 ? 0 : Math.round((completed / total) * 100),
  };
}

// Distribution of each competency across the org: how many people hold it,
// their average current level, and how many meet vs. fall short of the target.
export function skillDistribution(people = []) {
  const map = new Map();
  people.forEach((p) =>
    p.skills.forEach((s) => {
      const name = s.competency.name;
      const e = map.get(name) || { name, count: 0, sumCurrent: 0, meeting: 0, gaps: 0 };
      e.count += 1;
      e.sumCurrent += s.current_level;
      if (s.current_level >= s.required_level) e.meeting += 1;
      else e.gaps += 1;
      map.set(name, e);
    })
  );
  return [...map.values()]
    .map((e) => ({
      name: e.name,
      count: e.count,
      avgCurrent: e.count === 0 ? 0 : e.sumCurrent / e.count,
      meeting: e.meeting,
      gaps: e.gaps,
    }))
    .sort((a, b) => b.count - a.count);
}
