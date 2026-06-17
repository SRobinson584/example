import { useMemo, useState } from "react";
import { Alert, Typography } from "@mui/material";
import DashboardIcon from "@mui/icons-material/Dashboard";
import AssignmentIcon from "@mui/icons-material/Assignment";
import RateReviewIcon from "@mui/icons-material/RateReview";
import SchoolIcon from "@mui/icons-material/School";
import PsychologyIcon from "@mui/icons-material/Psychology";
import Layout from "../components/Layout";
import EmployeeDetail from "../components/EmployeeDetail";
import ReviewsList from "../components/ReviewsList";
import TrainingList from "../components/TrainingList";
import CompetenciesList from "../components/CompetenciesList";
import StatCards from "../components/StatCards";
import Loading from "../components/Loading";
import { useAuth } from "../auth";
import { useEmployeeRecords } from "../hooks";
import { gapCount, latestReview, trainingProgress } from "../metrics";

const NAV = [
  { label: "Overview", value: "overview", icon: <DashboardIcon /> },
  { label: "My Records", value: "records", icon: <AssignmentIcon /> },
  { label: "Reviews", value: "reviews", icon: <RateReviewIcon /> },
  { label: "Training", value: "training", icon: <SchoolIcon /> },
  { label: "Competencies", value: "competencies", icon: <PsychologyIcon /> },
];

export default function EmployeeDashboard() {
  const { user } = useAuth();
  const { data, loading, error } = useEmployeeRecords(user.employee_id);
  const [section, setSection] = useState("overview");

  // Wrap the single employee's records in the list-view shape so the same
  // filterable components work here too.
  const people = useMemo(
    () =>
      data
        ? [{ employee: data.employee, reviews: data.reviews, skills: data.skills, training: data.training }]
        : [],
    [data]
  );

  if (!user.employee_id) {
    return (
      <Layout title="My Profile">
        <Alert severity="info">
          Your account isn't linked to an employee record yet. Ask HR to link
          your profile so you can see your reviews, skills and goals.
        </Alert>
      </Layout>
    );
  }

  const latest = data ? latestReview(data.reviews) : null;
  const training = data ? trainingProgress(data.training) : { completed: 0, total: 0 };
  const openGaps = data ? gapCount(data.skills) : 0;
  const activeGoals = data ? data.goals.filter((g) => g.status === "active").length : 0;

  const stats = [
    { label: "Latest rating", value: latest ? `${latest.rating}/5` : "—",
      tone: latest && latest.rating >= 4 ? "good" : latest && latest.rating <= 2 ? "bad" : "" },
    { label: "Skill gaps", value: openGaps, tone: openGaps > 0 ? "warn" : "good" },
    { label: "Training completed", value: `${training.completed}/${training.total}` },
    { label: "Active goals", value: activeGoals },
  ];

  return (
    <Layout title="My Profile" subtitle="Your performance, development and goals"
      nav={NAV} current={section} onNavigate={setSection}>
      {error && <Alert severity="error" sx={{ mb: 2 }}>{error}</Alert>}
      {loading ? (
        <Loading />
      ) : section === "overview" ? (
        <>
          <Typography variant="h6" sx={{ mb: 1 }}>At a glance</Typography>
          <StatCards stats={stats} />
        </>
      ) : section === "records" ? (
        <>
          <Typography variant="h6" sx={{ mb: 1 }}>My records</Typography>
          <EmployeeDetail records={data} />
        </>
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
