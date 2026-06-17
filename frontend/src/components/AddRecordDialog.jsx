import { useEffect, useState } from "react";
import {
  Alert,
  Button,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  MenuItem,
  Stack,
  TextField,
} from "@mui/material";
import { api } from "../api";

// Field/config per record type. Keeps one dialog reusable for several resources.
const TYPES = {
  review: {
    title: "Add performance review",
    submit: (id, v) =>
      api.addReview(id, {
        review_period: v.review_period,
        rating: Number(v.rating),
        summary: v.summary || null,
        reviewer: v.reviewer || null,
        reviewed_on: v.reviewed_on,
      }),
    initial: { review_period: "", rating: "3", summary: "", reviewer: "", reviewed_on: "" },
  },
  goal: {
    title: "Add career goal",
    submit: (id, v) =>
      api.addGoal(id, {
        title: v.title,
        description: v.description || null,
        status: v.status,
        target_date: v.target_date || null,
      }),
    initial: { title: "", description: "", status: "active", target_date: "" },
  },
  plan: {
    title: "Add development plan",
    submit: (id, v) =>
      api.addPlan(id, {
        title: v.title,
        description: v.description || null,
        status: v.status,
        target_date: v.target_date || null,
      }),
    initial: { title: "", description: "", status: "planned", target_date: "" },
  },
  training: {
    title: "Add training record",
    submit: (id, v) =>
      api.addTraining(id, {
        title: v.title,
        provider: v.provider || null,
        status: v.status,
        completed_on: v.completed_on || null,
      }),
    initial: { title: "", provider: "", status: "planned", completed_on: "" },
  },
};

export default function AddRecordDialog({ open, type, employeeId, onClose, onCreated }) {
  const cfg = TYPES[type];
  const [values, setValues] = useState({});
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  // Reset the form to the type's defaults whenever the dialog opens for a type.
  useEffect(() => {
    if (open && cfg) {
      setValues(cfg.initial);
      setError(null);
    }
  }, [open, type]); // eslint-disable-line react-hooks/exhaustive-deps

  if (!open || !cfg) return null;

  // Merge over the type defaults so inputs are always controlled, even on the
  // first render before the reset effect runs.
  const view = { ...cfg.initial, ...values };
  const set = (k) => (e) => setValues((v) => ({ ...v, [k]: e.target.value }));

  async function handleSubmit(e) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await cfg.submit(employeeId, view);
      onCreated?.();
      onClose();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Dialog open={open} onClose={onClose} fullWidth maxWidth="sm">
      <form onSubmit={handleSubmit}>
        <DialogTitle>{cfg.title}</DialogTitle>
        <DialogContent>
          <Stack spacing={2} sx={{ mt: 1 }}>
            {error && <Alert severity="error">{error}</Alert>}

            {type === "review" && (
              <>
                <TextField label="Review period (e.g. 2026-H1)" value={view.review_period}
                  onChange={set("review_period")} required />
                <TextField label="Rating" select value={view.rating} onChange={set("rating")}>
                  {[1, 2, 3, 4, 5].map((n) => (
                    <MenuItem key={n} value={String(n)}>{n}</MenuItem>
                  ))}
                </TextField>
                <TextField label="Reviewer" value={view.reviewer} onChange={set("reviewer")} />
                <TextField label="Reviewed on" type="date" value={view.reviewed_on}
                  onChange={set("reviewed_on")} required InputLabelProps={{ shrink: true }} />
                <TextField label="Summary" value={view.summary} onChange={set("summary")}
                  multiline minRows={2} />
              </>
            )}

            {(type === "goal" || type === "plan") && (
              <>
                <TextField label="Title" value={view.title} onChange={set("title")} required />
                <TextField label="Description" value={view.description} onChange={set("description")}
                  multiline minRows={2} />
                <TextField label="Status" select value={view.status} onChange={set("status")}>
                  {(type === "goal"
                    ? ["active", "achieved", "on_hold"]
                    : ["planned", "in_progress", "completed"]
                  ).map((s) => (
                    <MenuItem key={s} value={s}>{s}</MenuItem>
                  ))}
                </TextField>
                <TextField label="Target date" type="date" value={view.target_date}
                  onChange={set("target_date")} InputLabelProps={{ shrink: true }} />
              </>
            )}

            {type === "training" && (
              <>
                <TextField label="Title" value={view.title} onChange={set("title")} required />
                <TextField label="Provider" value={view.provider} onChange={set("provider")} />
                <TextField label="Status" select value={view.status} onChange={set("status")}>
                  {["planned", "in_progress", "completed"].map((s) => (
                    <MenuItem key={s} value={s}>{s}</MenuItem>
                  ))}
                </TextField>
                <TextField label="Completed on" type="date" value={view.completed_on}
                  onChange={set("completed_on")} InputLabelProps={{ shrink: true }} />
              </>
            )}
          </Stack>
        </DialogContent>
        <DialogActions>
          <Button onClick={onClose}>Cancel</Button>
          <Button type="submit" variant="contained" disabled={busy}>
            {busy ? "Saving…" : "Save"}
          </Button>
        </DialogActions>
      </form>
    </Dialog>
  );
}
