import { useMemo, useState } from "react";
import { MenuItem, TextField, Typography } from "@mui/material";
import Filters from "./Filters";
import EmployeeTable from "./EmployeeTable";

// Searchable employee list with department + role (job title) filters.
export default function EmployeesList({ people, onSelect, selectedId }) {
  const [q, setQ] = useState("");
  const [dept, setDept] = useState("all");
  const [role, setRole] = useState("all");

  const employees = useMemo(() => people.map((p) => p.employee), [people]);

  const departments = useMemo(() => {
    const m = new Map();
    employees.forEach((e) => e.department && m.set(e.department.id, e.department.name));
    return [...m.entries()].map(([id, name]) => ({ id, name }));
  }, [employees]);

  const roles = useMemo(
    () => [...new Set(employees.map((e) => e.job_title))].sort(),
    [employees]
  );

  const filtered = useMemo(() => {
    const s = q.trim().toLowerCase();
    return employees.filter((e) => {
      if (dept !== "all" && e.department?.id !== Number(dept)) return false;
      if (role !== "all" && e.job_title !== role) return false;
      if (s && !`${e.first_name} ${e.last_name} ${e.email} ${e.job_title}`.toLowerCase().includes(s))
        return false;
      return true;
    });
  }, [employees, q, dept, role]);

  return (
    <div>
      <Filters>
        <TextField size="small" label="Search" value={q} onChange={(e) => setQ(e.target.value)} />
        <TextField size="small" select label="Department" value={dept}
          onChange={(e) => setDept(e.target.value)} sx={{ minWidth: 170 }}>
          <MenuItem value="all">All departments</MenuItem>
          {departments.map((d) => (
            <MenuItem key={d.id} value={String(d.id)}>{d.name}</MenuItem>
          ))}
        </TextField>
        <TextField size="small" select label="Role" value={role}
          onChange={(e) => setRole(e.target.value)} sx={{ minWidth: 170 }}>
          <MenuItem value="all">All roles</MenuItem>
          {roles.map((r) => (
            <MenuItem key={r} value={r}>{r}</MenuItem>
          ))}
        </TextField>
      </Filters>
      <Typography variant="caption" color="text.secondary" sx={{ display: "block", mb: 1 }}>
        {filtered.length} of {employees.length} employees
      </Typography>
      <EmployeeTable employees={filtered} onSelect={onSelect} selectedId={selectedId} />
    </div>
  );
}
