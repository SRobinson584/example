import { useMemo, useState } from "react";
import {
  Chip,
  MenuItem,
  Paper,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  TextField,
  Typography,
} from "@mui/material";
import Filters from "./Filters";

// All employee competencies across the visible people, with search,
// competency filter, and a skill-gap filter (gap / no gap).
export default function CompetenciesList({ people }) {
  const [q, setQ] = useState("");
  const [competency, setCompetency] = useState("all");
  const [gap, setGap] = useState("all"); // all | gap | ok

  const rows = useMemo(
    () =>
      people.flatMap((p) =>
        p.skills.map((s) => ({
          id: s.id,
          name: `${p.employee.first_name} ${p.employee.last_name}`,
          competency: s.competency.name,
          current: s.current_level,
          required: s.required_level,
          gap: s.required_level - s.current_level,
        }))
      ),
    [people]
  );

  const competencyNames = useMemo(
    () => [...new Set(rows.map((r) => r.competency))].sort(),
    [rows]
  );

  const filtered = useMemo(() => {
    const s = q.trim().toLowerCase();
    return rows
      .filter((r) => (competency === "all" ? true : r.competency === competency))
      .filter((r) => (gap === "all" ? true : gap === "gap" ? r.gap > 0 : r.gap <= 0))
      .filter((r) => (s ? `${r.name} ${r.competency}`.toLowerCase().includes(s) : true));
  }, [rows, q, competency, gap]);

  return (
    <div>
      <Filters>
        <TextField size="small" label="Search employee or skill" value={q}
          onChange={(e) => setQ(e.target.value)} sx={{ minWidth: 220 }} />
        <TextField size="small" select label="Competency" value={competency}
          onChange={(e) => setCompetency(e.target.value)} sx={{ minWidth: 170 }}>
          <MenuItem value="all">All competencies</MenuItem>
          {competencyNames.map((c) => (
            <MenuItem key={c} value={c}>{c}</MenuItem>
          ))}
        </TextField>
        <TextField size="small" select label="Skill gap" value={gap}
          onChange={(e) => setGap(e.target.value)} sx={{ minWidth: 150 }}>
          <MenuItem value="all">All</MenuItem>
          <MenuItem value="gap">Has gap</MenuItem>
          <MenuItem value="ok">Meets level</MenuItem>
        </TextField>
      </Filters>
      <Typography variant="caption" color="text.secondary" sx={{ display: "block", mb: 1 }}>
        {filtered.length} of {rows.length} competencies
      </Typography>
      <TableContainer component={Paper} variant="outlined">
        <Table size="small">
          <TableHead>
            <TableRow>
              <TableCell>Employee</TableCell>
              <TableCell>Competency</TableCell>
              <TableCell align="center">Current</TableCell>
              <TableCell align="center">Required</TableCell>
              <TableCell align="center">Gap</TableCell>
            </TableRow>
          </TableHead>
          <TableBody>
            {filtered.length === 0 && (
              <TableRow><TableCell colSpan={5}>No competencies match the filters.</TableCell></TableRow>
            )}
            {filtered.map((r) => (
              <TableRow key={r.id} hover>
                <TableCell>{r.name}</TableCell>
                <TableCell>{r.competency}</TableCell>
                <TableCell align="center">{r.current}</TableCell>
                <TableCell align="center">{r.required}</TableCell>
                <TableCell align="center">
                  {r.gap > 0 ? (
                    <Chip label={`gap ${r.gap}`} size="small" color="warning" />
                  ) : (
                    <Chip label="✓" size="small" color="success" />
                  )}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </TableContainer>
    </div>
  );
}
