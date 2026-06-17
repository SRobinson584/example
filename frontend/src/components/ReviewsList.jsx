import { useMemo, useState } from "react";
import {
  MenuItem,
  Paper,
  Rating,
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

// All performance reviews across the visible people, with search + rating filter.
export default function ReviewsList({ people }) {
  const [q, setQ] = useState("");
  const [rating, setRating] = useState("all");

  const rows = useMemo(
    () =>
      people.flatMap((p) =>
        p.reviews.map((r) => ({
          ...r,
          name: `${p.employee.first_name} ${p.employee.last_name}`,
        }))
      ),
    [people]
  );

  const filtered = useMemo(() => {
    const s = q.trim().toLowerCase();
    return rows
      .filter((r) => (rating === "all" ? true : r.rating === Number(rating)))
      .filter((r) => (s ? r.name.toLowerCase().includes(s) : true))
      .sort((a, b) => (a.reviewed_on < b.reviewed_on ? 1 : -1));
  }, [rows, q, rating]);

  return (
    <div>
      <Filters>
        <TextField size="small" label="Search employee" value={q} onChange={(e) => setQ(e.target.value)} />
        <TextField size="small" select label="Rating" value={rating}
          onChange={(e) => setRating(e.target.value)} sx={{ minWidth: 150 }}>
          <MenuItem value="all">All ratings</MenuItem>
          {[5, 4, 3, 2, 1].map((n) => (
            <MenuItem key={n} value={String(n)}>{n} star{n > 1 ? "s" : ""}</MenuItem>
          ))}
        </TextField>
      </Filters>
      <Typography variant="caption" color="text.secondary" sx={{ display: "block", mb: 1 }}>
        {filtered.length} of {rows.length} reviews
      </Typography>
      <TableContainer component={Paper} variant="outlined">
        <Table size="small">
          <TableHead>
            <TableRow>
              <TableCell>Employee</TableCell>
              <TableCell>Period</TableCell>
              <TableCell>Rating</TableCell>
              <TableCell sx={{ display: { xs: "none", sm: "table-cell" } }}>Reviewer</TableCell>
              <TableCell sx={{ display: { xs: "none", md: "table-cell" } }}>Reviewed on</TableCell>
            </TableRow>
          </TableHead>
          <TableBody>
            {filtered.length === 0 && (
              <TableRow><TableCell colSpan={5}>No reviews match the filters.</TableCell></TableRow>
            )}
            {filtered.map((r) => (
              <TableRow key={r.id} hover>
                <TableCell>{r.name}</TableCell>
                <TableCell>{r.review_period}</TableCell>
                <TableCell><Rating value={r.rating} readOnly size="small" /></TableCell>
                <TableCell sx={{ display: { xs: "none", sm: "table-cell" } }}>{r.reviewer || "—"}</TableCell>
                <TableCell sx={{ display: { xs: "none", md: "table-cell" } }}>{r.reviewed_on}</TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </TableContainer>
    </div>
  );
}
