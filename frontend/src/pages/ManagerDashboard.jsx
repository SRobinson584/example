import { useMemo, useState } from "react";
import {
  Alert,
  Box,
  Card,
  CardContent,
  Chip,
  LinearProgress,
  List,
  ListItem,
  ListItemText,
  Typography,
} from "@mui/material";
import DashboardIcon from "@mui/icons-material/Dashboard";
import GroupsIcon from "@mui/icons-material/Groups";
import RateReviewIcon from "@mui/icons-material/RateReview";
import SchoolIcon from "@mui/icons-material/School";
import PsychologyIcon from "@mui/icons-material/Psychology";
import Layout from "../components/Layout";
import EmployeesList from "../components/EmployeesList";
import EmployeeDetail from "../components/EmployeeDetail";
import ReviewsList from "../components/ReviewsList";
import TrainingList from "../components/TrainingList";
import CompetenciesList from "../components/CompetenciesList";
import StatCards from "../components/StatCards";
import Loading from "../components/Loading";
import { useAuth } from "../auth";
import { useDirectory } from "../hooks";
import { currentPeriod, needsReview, trainingProgress } from "../metrics";

const NAV = [
  { label: "Overview", value: "overview", icon: <DashboardIcon /> },
  { label: "Team", value: "team", icon: <GroupsIcon /> },
  { label: "Reviews", value: "reviews", icon: <RateReviewIcon /> },
  { label: "Training", value: "training", icon: <SchoolIcon /> },
  { label: "Competencies", value: "competencies", icon: <PsychologyIcon /> },
];

function PanelCard({ title, children }) {
  return (
    <Card variant="outlined">
      <CardContent>
        <Typography variant="subtitle1" fontWeight={600} gutterBottom>{title}</Typography>
        {children}
      </CardContent>
    </Card>
  );
}

export default function ManagerDashboard() {
  const { user } = useAuth();
  const { people, gaps, loading, error, reload } = useDirectory();
  const [section, setSection] = useState("overview");
  const [selected, setSelected] = useState(null);

  // The directory includes the manager themselves; the team excludes them.
  const team = useMemo(
    () => people.filter((p) => p.employee.id !== user.employee_id),
    [people, user.employee_id]
  );

  const period = currentPeriod();
  const pending = team.filter((m) => needsReview(m.reviews, period));
  const tp = trainingProgress(team.flatMap((m) => m.training));

  const stats = [
    { label: "Team members", value: team.length },
    { label: `Pending reviews (${period})`, value: pending.length, tone: pending.length > 0 ? "warn" : "good" },
    { label: "Open skill gaps", value: gaps.length, tone: gaps.length > 0 ? "warn" : "good" },
    { label: "Training completed", value: `${tp.pct}%` },
  ];

  return (
    <Layout title="My Team" subtitle={`${team.length} direct report(s)`}
      nav={NAV} current={section} onNavigate={setSection}>
      {error && <Alert severity="error" sx={{ mb: 2 }}>{error}</Alert>}
      {loading ? (
        <Loading />
      ) : section === "overview" ? (
        <>
          <StatCards stats={stats} />
          <Box sx={{ display: "grid", gridTemplateColumns: { xs: "1fr", md: "1fr 1fr" }, gap: 2 }}>
            <PanelCard title={`Pending reviews · ${period}`}>
              {pending.length === 0 ? (
                <Typography color="text.secondary">All team reviews are up to date. 🎉</Typography>
              ) : (
                <List dense disablePadding>
                  {pending.map((m) => (
                    <ListItem key={m.employee.id} disableGutters
                      secondaryAction={<Chip label="needs review" size="small" color="warning" />}>
                      <ListItemText primary={`${m.employee.first_name} ${m.employee.last_name}`} />
                    </ListItem>
                  ))}
                </List>
              )}
            </PanelCard>

            <PanelCard title="Skill gaps">
              {gaps.length === 0 ? (
                <Typography color="text.secondary">No skill gaps across the team.</Typography>
              ) : (
                <List dense disablePadding>
                  {gaps.map((g, i) => (
                    <ListItem key={i} disableGutters>
                      <ListItemText primary={`${g.employee_name} · ${g.competency}`}
                        secondary={`level ${g.current_level}/${g.required_level} (gap ${g.gap})`} />
                    </ListItem>
                  ))}
                </List>
              )}
            </PanelCard>

            <PanelCard title="Training progress">
              {team.map((m) => {
                const p = trainingProgress(m.training);
                return (
                  <Box key={m.employee.id} sx={{ mb: 1.5 }}>
                    <Box sx={{ display: "flex", justifyContent: "space-between", mb: 0.5 }}>
                      <Typography variant="body2">{m.employee.first_name} {m.employee.last_name}</Typography>
                      <Typography variant="caption" color="text.secondary">{p.completed}/{p.total}</Typography>
                    </Box>
                    <LinearProgress variant="determinate" value={p.pct} color="success" sx={{ height: 8, borderRadius: 5 }} />
                  </Box>
                );
              })}
            </PanelCard>
          </Box>
        </>
      ) : section === "team" ? (
        <Box sx={{ display: "grid", gridTemplateColumns: { xs: "1fr", md: "1fr 1fr" }, gap: 2, alignItems: "start" }}>
          <EmployeesList people={team} onSelect={(e) => setSelected(e.id)} selectedId={selected} />
          {selected && <EmployeeDetail employeeId={selected} onChanged={reload} />}
        </Box>
      ) : section === "reviews" ? (
        <ReviewsList people={team} />
      ) : section === "training" ? (
        <TrainingList people={team} />
      ) : (
        <CompetenciesList people={team} />
      )}
    </Layout>
  );
}
