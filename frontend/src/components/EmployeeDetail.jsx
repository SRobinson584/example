import { useState } from "react";
import {
  Button,
  Card,
  CardContent,
  Chip,
  Divider,
  List,
  ListItem,
  ListItemText,
  Rating,
  Stack,
  Typography,
} from "@mui/material";
import AddIcon from "@mui/icons-material/Add";
import { useAuth } from "../auth";
import { useEmployeeRecords } from "../hooks";
import AddRecordDialog from "./AddRecordDialog";

const statusColor = (s) =>
  ({ completed: "success", achieved: "success", in_progress: "info", active: "info" }[s] ||
  "default");

function SectionCard({ title, count, action, children }) {
  return (
    <Card variant="outlined">
      <CardContent>
        <Stack direction="row" alignItems="center" justifyContent="space-between" sx={{ mb: 1 }}>
          <Typography variant="subtitle1" fontWeight={600}>
            {title} {count != null && <Typography component="span" color="text.secondary">({count})</Typography>}
          </Typography>
          {action}
        </Stack>
        <Divider sx={{ mb: 1 }} />
        {children}
      </CardContent>
    </Card>
  );
}

const Empty = ({ text }) => (
  <Typography variant="body2" color="text.secondary">
    {text}
  </Typography>
);

export default function EmployeeDetail({ employeeId, records, onChanged }) {
  const { user } = useAuth();
  const fetched = useEmployeeRecords(records ? null : employeeId);
  const data = records || fetched.data;
  const loading = records ? false : fetched.loading;
  const error = records ? null : fetched.error;

  const [dialogType, setDialogType] = useState(null);

  // Managers/HR drilling into an employee (fetch mode) may add records.
  const canManage = !records && (user.role === "manager" || user.role === "hr");
  const targetId = employeeId;

  if (!employeeId && !records) return null;
  if (loading) return <Card variant="outlined"><CardContent>Loading profile…</CardContent></Card>;
  if (error)
    return (
      <Card variant="outlined">
        <CardContent>
          <Typography color="error">Error: {error}</Typography>
        </CardContent>
      </Card>
    );
  if (!data) return null;

  const { employee, reviews, skills, training, plans, goals } = data;
  const addBtn = (type, label) =>
    canManage ? (
      <Button size="small" startIcon={<AddIcon />} onClick={() => setDialogType(type)}>
        {label}
      </Button>
    ) : null;

  return (
    <Stack spacing={2}>
      <Card variant="outlined">
        <CardContent>
          <Typography variant="h6">
            {employee.first_name} {employee.last_name}
          </Typography>
          <Typography color="text.secondary">
            {employee.job_title}
            {employee.department ? ` · ${employee.department.name}` : ""}
          </Typography>
          <Typography variant="body2" color="text.secondary">
            {employee.email} · hired {employee.hire_date}
          </Typography>
        </CardContent>
      </Card>

      <SectionCard title="Performance reviews" count={reviews.length} action={addBtn("review", "Add")}>
        {reviews.length === 0 ? (
          <Empty text="No reviews." />
        ) : (
          <List dense disablePadding>
            {reviews.map((r) => (
              <ListItem key={r.id} disableGutters>
                <ListItemText
                  primary={
                    <Stack direction="row" spacing={1} alignItems="center">
                      <strong>{r.review_period}</strong>
                      <Rating value={r.rating} readOnly size="small" />
                    </Stack>
                  }
                  secondary={r.summary || null}
                />
              </ListItem>
            ))}
          </List>
        )}
      </SectionCard>

      <SectionCard title="Skills / competencies" count={skills.length}>
        {skills.length === 0 ? (
          <Empty text="No competencies recorded." />
        ) : (
          <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap>
            {skills.map((s) => {
              const gap = s.required_level - s.current_level;
              return (
                <Chip
                  key={s.id}
                  label={`${s.competency.name}: ${s.current_level}/${s.required_level}`}
                  color={gap > 0 ? "warning" : "success"}
                  variant="outlined"
                  size="small"
                />
              );
            })}
          </Stack>
        )}
      </SectionCard>

      <SectionCard title="Training" count={training.length} action={addBtn("training", "Add")}>
        {training.length === 0 ? (
          <Empty text="No training records." />
        ) : (
          <List dense disablePadding>
            {training.map((t) => (
              <ListItem key={t.id} disableGutters
                secondaryAction={<Chip label={t.status} size="small" color={statusColor(t.status)} />}>
                <ListItemText primary={t.title} secondary={t.provider || null} />
              </ListItem>
            ))}
          </List>
        )}
      </SectionCard>

      <SectionCard title="Development plans" count={plans.length} action={addBtn("plan", "Add")}>
        {plans.length === 0 ? (
          <Empty text="No development plans." />
        ) : (
          <List dense disablePadding>
            {plans.map((p) => (
              <ListItem key={p.id} disableGutters
                secondaryAction={<Chip label={p.status} size="small" color={statusColor(p.status)} />}>
                <ListItemText primary={p.title} secondary={p.target_date ? `by ${p.target_date}` : null} />
              </ListItem>
            ))}
          </List>
        )}
      </SectionCard>

      <SectionCard title="Career goals" count={goals.length} action={addBtn("goal", "Add")}>
        {goals.length === 0 ? (
          <Empty text="No career goals." />
        ) : (
          <List dense disablePadding>
            {goals.map((g) => (
              <ListItem key={g.id} disableGutters
                secondaryAction={<Chip label={g.status} size="small" color={statusColor(g.status)} />}>
                <ListItemText primary={g.title} secondary={g.target_date ? `by ${g.target_date}` : null} />
              </ListItem>
            ))}
          </List>
        )}
      </SectionCard>

      {canManage && (
        <AddRecordDialog
          open={!!dialogType}
          type={dialogType}
          employeeId={targetId}
          onClose={() => setDialogType(null)}
          onCreated={() => {
            fetched.reload();
            onChanged?.();
          }}
        />
      )}
    </Stack>
  );
}
