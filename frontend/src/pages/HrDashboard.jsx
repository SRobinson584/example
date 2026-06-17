import { useMemo, useState } from "react";
import {
  Alert,
  Box,
  Card,
  CardContent,
  Chip,
  List,
  ListItem,
  ListItemText,
  Typography,
} from "@mui/material";
import StarIcon from "@mui/icons-material/Star";
import PeopleIcon from "@mui/icons-material/People";
import RateReviewIcon from "@mui/icons-material/RateReview";
import SchoolIcon from "@mui/icons-material/School";
import PsychologyIcon from "@mui/icons-material/Psychology";
import AssessmentIcon from "@mui/icons-material/Assessment";
import Layout from "../components/Layout";
import EmployeesList from "../components/EmployeesList";
import EmployeeDetail from "../components/EmployeeDetail";
import ReviewsList from "../components/ReviewsList";
import TrainingList from "../components/TrainingList";
import CompetenciesList from "../components/CompetenciesList";
import Reports from "../components/Reports";
import StatCards from "../components/StatCards";
import Loading from "../components/Loading";
import { useDirectory } from "../hooks";
import { isAttritionRisk, isHighPerformer, isPromotionCandidate, latestReview } from "../metrics";

const NAV = [
  { label: "Talent", value: "talent", icon: <StarIcon /> },
  { label: "Reports", value: "reports", icon: <AssessmentIcon /> },
  { label: "Employees", value: "employees", icon: <PeopleIcon /> },
  { label: "Reviews", value: "reviews", icon: <RateReviewIcon /> },
  { label: "Training", value: "training", icon: <SchoolIcon /> },
  { label: "Competencies", value: "competencies", icon: <PsychologyIcon /> },
];

function PanelCard({ title, items, empty, render }) {
  return (
    <Card variant="outlined">
      <CardContent>
        <Typography variant="subtitle1" fontWeight={600} gutterBottom>{title}</Typography>
        {items.length === 0 ? (
          <Typography color="text.secondary">{empty}</Typography>
        ) : (
          <List dense disablePadding>{items.map(render)}</List>
        )}
      </CardContent>
    </Card>
  );
}

export default function HrDashboard() {
  const { people, gaps, loading, error, reload } = useDirectory();
  const [section, setSection] = useState("talent");
  const [selected, setSelected] = useState(null);

  const metrics = useMemo(() => {
    const managers = new Set(people.map((p) => p.employee.manager_id).filter(Boolean)).size;
    return {
      total: people.length,
      managers,
      highPerformers: people.filter((p) => isHighPerformer(p.reviews)),
      promotion: people.filter((p) => isPromotionCandidate(p.reviews, p.skills)),
      attrition: people.filter((p) => isAttritionRisk(p.reviews, p.skills)),
    };
  }, [people]);

  const stats = [
    { label: "Total employees", value: metrics.total },
    { label: "Managers", value: metrics.managers },
    { label: "High performers", value: metrics.highPerformers.length, tone: "good" },
    { label: "Promotion candidates", value: metrics.promotion.length, tone: "good" },
    { label: "Open skill gaps", value: gaps.length, tone: gaps.length > 0 ? "warn" : "good" },
    { label: "Attrition risk", value: metrics.attrition.length, tone: metrics.attrition.length > 0 ? "bad" : "good" },
  ];

  return (
    <Layout title="Organization" subtitle="HR view — everyone in ACME Inc."
      nav={NAV} current={section} onNavigate={setSection}>
      {error && <Alert severity="error" sx={{ mb: 2 }}>{error}</Alert>}
      {loading ? (
        <Loading />
      ) : section === "talent" ? (
        <>
          <StatCards stats={stats} />
          <Box sx={{ display: "grid", gridTemplateColumns: { xs: "1fr", md: "1fr 1fr" }, gap: 2 }}>
            <PanelCard title="High performers" items={metrics.highPerformers}
              empty="No high performers yet."
              render={(p) => (
                <ListItem key={p.employee.id} disableGutters
                  secondaryAction={<Chip size="small" color="success" label={`${latestReview(p.reviews)?.rating ?? "—"}/5`} />}>
                  <ListItemText primary={`${p.employee.first_name} ${p.employee.last_name}`} />
                </ListItem>
              )} />
            <PanelCard title="Promotion candidates" items={metrics.promotion}
              empty="No one ready for promotion right now."
              render={(p) => (
                <ListItem key={p.employee.id} disableGutters>
                  <ListItemText primary={`${p.employee.first_name} ${p.employee.last_name}`} secondary={p.employee.job_title} />
                </ListItem>
              )} />
            <PanelCard title="Attrition risk" items={metrics.attrition}
              empty="No attrition risks flagged."
              render={(p) => (
                <ListItem key={p.employee.id} disableGutters
                  secondaryAction={<Chip size="small" color="warning" label={`latest ${latestReview(p.reviews)?.rating ?? "—"}/5`} />}>
                  <ListItemText primary={`${p.employee.first_name} ${p.employee.last_name}`} />
                </ListItem>
              )} />
            <PanelCard title={`Skill gaps (${gaps.length})`} items={gaps}
              empty="No skill gaps across the organization."
              render={(g, i) => (
                <ListItem key={i} disableGutters>
                  <ListItemText primary={`${g.employee_name} · ${g.competency}`}
                    secondary={`level ${g.current_level}/${g.required_level} (gap ${g.gap})`} />
                </ListItem>
              )} />
          </Box>
        </>
      ) : section === "reports" ? (
        <Reports people={people} />
      ) : section === "employees" ? (
        <Box sx={{ display: "grid", gridTemplateColumns: { xs: "1fr", md: "1fr 1fr" }, gap: 2, alignItems: "start" }}>
          <EmployeesList people={people} onSelect={(e) => setSelected(e.id)} selectedId={selected} />
          {selected && <EmployeeDetail employeeId={selected} onChanged={reload} />}
        </Box>
      ) : section === "reviews" ? (
        <ReviewsList people={people} />
      ) : section === "training" ? (
        <TrainingList people={people} />
      ) : (
        <CompetenciesList people={people} />
      )}
    </Layout>
  );
}
