import { useEffect, useState } from "react";
import { api } from "./api";

// Loads every employee the current user may see (RBAC-scoped by the API),
// each enriched with their reviews, skills and training. Powers the
// searchable/filterable list views. Call `reload` after a mutation.
export function useDirectory() {
  const [people, setPeople] = useState([]); // [{ employee, reviews, skills, training }]
  const [gaps, setGaps] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [nonce, setNonce] = useState(0);

  const reload = () => setNonce((n) => n + 1);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    (async () => {
      try {
        const [emps, gapRows] = await Promise.all([api.listEmployees(), api.skillGaps()]);
        const enriched = await Promise.all(
          emps.map(async (e) => {
            const [reviews, skills, training] = await Promise.all([
              api.listReviews(e.id),
              api.listSkills(e.id),
              api.listTraining(e.id),
            ]);
            return { employee: e, reviews, skills, training };
          })
        );
        if (active) {
          setPeople(enriched);
          setGaps(gapRows);
        }
      } catch (err) {
        if (active) setError(err.message);
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => {
      active = false;
    };
  }, [nonce]);

  return { people, gaps, loading, error, reload };
}

// Fetches the full record set for one employee. Pass a falsy id to stay idle.
export function useEmployeeRecords(employeeId) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(!!employeeId);
  const [error, setError] = useState(null);
  const [nonce, setNonce] = useState(0);

  // Call to re-fetch (e.g. after creating a record).
  const reload = () => setNonce((n) => n + 1);

  useEffect(() => {
    if (!employeeId) {
      setData(null);
      setLoading(false);
      setError(null);
      return;
    }
    let active = true;
    setLoading(true);
    setError(null);
    Promise.all([
      api.getEmployee(employeeId),
      api.listReviews(employeeId),
      api.listSkills(employeeId),
      api.listTraining(employeeId),
      api.listPlans(employeeId),
      api.listGoals(employeeId),
    ])
      .then(([employee, reviews, skills, training, plans, goals]) => {
        if (active) setData({ employee, reviews, skills, training, plans, goals });
      })
      .catch((e) => active && setError(e.message))
      .finally(() => active && setLoading(false));
    return () => {
      active = false;
    };
  }, [employeeId, nonce]);

  return { data, loading, error, reload };
}
