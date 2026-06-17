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

const STATUSES = ["planned", "in_progress", "completed"];
const statusColor = (s) => ({ completed: "success", in_progress: "info" }[s] || "default");

// All training records across the visible people, with search + status filter.
export default function TrainingList({ people }) {
  const [q, setQ] = useState("");
  const [status, setStatus] = useState("all");

  const rows = useMemo(
    () =>
      people.flatMap((p) =>
        p.training.map((t) => ({
          ...t,
          name: `${p.employee.first_name} ${p.employee.last_name}`,
        }))
      ),
    [people]
  );

  const filtered = useMemo(() => {
    const s = q.trim().toLowerCase();
    return rows
      .filter((t) => (status === "all" ? true : t.status === status))
      .filter((t) => (s ? `${t.name} ${t.title}`.toLowerCase().includes(s) : true));
  }, [rows, q, status]);

  return (
    <div>
      <Filters>
        <TextField size="small" label="Search title or employee" value={q}
          onChange={(e) => setQ(e.target.value)} sx={{ minWidth: 220 }} />
        <TextField size="small" select label="Status" value={status}
          onChange={(e) => setStatus(e.target.value)} sx={{ minWidth: 170 }}>
          <MenuItem value="all">All statuses</MenuItem>
          {STATUSES.map((s) => (
            <MenuItem key={s} value={s} sx={{ textTransform: "capitalize" }}>
              {s.replace("_", " ")}
            </MenuItem>
          ))}
        </TextField>
      </Filters>
      <Typography variant="caption" color="text.secondary" sx={{ display: "block", mb: 1 }}>
        {filtered.length} of {rows.length} training records
      </Typography>
      <TableContainer component={Paper} variant="outlined">
        <Table size="small">
          <TableHead>
            <TableRow>
              <TableCell>Employee</TableCell>
              <TableCell>Title</TableCell>
              <TableCell sx={{ display: { xs: "none", sm: "table-cell" } }}>Provider</TableCell>
              <TableCell>Status</TableCell>
              <TableCell sx={{ display: { xs: "none", md: "table-cell" } }}>Completed on</TableCell>
            </TableRow>
          </TableHead>
          <TableBody>
            {filtered.length === 0 && (
              <TableRow><TableCell colSpan={5}>No training records match the filters.</TableCell></TableRow>
            )}
            {filtered.map((t) => (
              <TableRow key={t.id} hover>
                <TableCell>{t.name}</TableCell>
                <TableCell>{t.title}</TableCell>
                <TableCell sx={{ display: { xs: "none", sm: "table-cell" } }}>{t.provider || "—"}</TableCell>
                <TableCell>
                  <Chip label={t.status.replace("_", " ")} size="small" color={statusColor(t.status)} />
                </TableCell>
                <TableCell sx={{ display: { xs: "none", md: "table-cell" } }}>{t.completed_on || "—"}</TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </TableContainer>
    </div>
  );
}
