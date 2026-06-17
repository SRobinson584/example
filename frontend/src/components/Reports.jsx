import {
  Box,
  Card,
  CardContent,
  Chip,
  LinearProgress,
  List,
  ListItem,
  ListItemText,
  Stack,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableRow,
  Typography,
} from "@mui/material";
import {
  employeesWithGaps,
  isAttritionRisk,
  isHighPerformer,
  isPromotionCandidate,
  latestReview,
  skillDistribution,
  trainingSummary,
} from "../metrics";

const name = (e) => `${e.first_name} ${e.last_name}`;

// One report card. `question` is the business question it answers.
function ReportCard({ title, question, children }) {
  return (
    <Card variant="outlined">
      <CardContent>
        <Typography variant="subtitle1" fontWeight={600}>{title}</Typography>
        <Typography variant="caption" color="text.secondary" sx={{ display: "block", mb: 1.5 }}>
          {question}
        </Typography>
        {children}
      </CardContent>
    </Card>
  );
}

function NamesList({ items, empty, render }) {
  if (items.length === 0) return <Typography color="text.secondary">{empty}</Typography>;
  return <List dense disablePadding>{items.map(render)}</List>;
}

export default function Reports({ people }) {
  const highPerformers = people.filter((p) => isHighPerformer(p.reviews));
  const promotion = people.filter((p) => isPromotionCandidate(p.reviews, p.skills));
  const attrition = people.filter((p) => isAttritionRisk(p.reviews, p.skills));
  const withGaps = employeesWithGaps(people);
  const training = trainingSummary(people);
  const distribution = skillDistribution(people);

  return (
    <Box sx={{ display: "grid", gridTemplateColumns: { xs: "1fr", md: "1fr 1fr" }, gap: 2 }}>
      <ReportCard title="High performers" question="Who are our top performers?">
        <NamesList
          items={highPerformers}
          empty="No high performers yet."
          render={(p) => (
            <ListItem key={p.employee.id} disableGutters
              secondaryAction={<Chip size="small" color="success" label={`${latestReview(p.reviews)?.rating ?? "—"}/5`} />}>
              <ListItemText primary={name(p.employee)} secondary={p.employee.job_title} />
            </ListItem>
          )}
        />
      </ReportCard>

      <ReportCard title="Promotion candidates" question="Who is high-potential and ready for promotion?">
        <NamesList
          items={promotion}
          empty="No one ready for promotion right now."
          render={(p) => (
            <ListItem key={p.employee.id} disableGutters>
              <ListItemText primary={name(p.employee)} secondary={`${p.employee.job_title} · no skill gaps`} />
            </ListItem>
          )}
        />
        <Typography variant="caption" color="text.secondary">
          Rule: latest rating ≥ 4 and no outstanding skill gaps.
        </Typography>
      </ReportCard>

      <ReportCard title="Employees with skill gaps" question="Which employees have critical skill gaps?">
        <NamesList
          items={withGaps}
          empty="No skill gaps across the organization."
          render={(x) => (
            <ListItem key={x.employee.id} disableGutters
              secondaryAction={<Chip size="small" color="warning" label={`${x.gaps.length} gap${x.gaps.length > 1 ? "s" : ""}`} />}>
              <ListItemText
                primary={name(x.employee)}
                secondary={x.gaps.map((g) => g.competency.name).join(", ")}
              />
            </ListItem>
          )}
        />
      </ReportCard>

      <ReportCard title="Attrition risk" question="Who is at risk of attrition based on performance trends?">
        <NamesList
          items={attrition}
          empty="No attrition risks flagged."
          render={(p) => (
            <ListItem key={p.employee.id} disableGutters
              secondaryAction={<Chip size="small" color="error" label={`latest ${latestReview(p.reviews)?.rating ?? "—"}/5`} />}>
              <ListItemText primary={name(p.employee)} secondary={p.employee.job_title} />
            </ListItem>
          )}
        />
        <Typography variant="caption" color="text.secondary">
          Rule: low latest rating, a declining trend, or a weak rating with several gaps.
        </Typography>
      </ReportCard>

      <ReportCard title="Training completion" question="What training has been completed across the org?">
        <Stack direction="row" alignItems="baseline" spacing={1} sx={{ mb: 1 }}>
          <Typography variant="h4" fontWeight={700}>{training.pct}%</Typography>
          <Typography color="text.secondary">complete ({training.completed}/{training.total})</Typography>
        </Stack>
        <LinearProgress variant="determinate" value={training.pct} color="success"
          sx={{ height: 10, borderRadius: 5, mb: 1.5 }} />
        <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap>
          <Chip size="small" color="success" label={`Completed ${training.completed}`} />
          <Chip size="small" color="info" label={`In progress ${training.in_progress}`} />
          <Chip size="small" label={`Planned ${training.planned}`} />
        </Stack>
      </ReportCard>

      <ReportCard title="Skill distribution" question="What is the distribution of skills across the organization?">
        {distribution.length === 0 ? (
          <Typography color="text.secondary">No competencies recorded.</Typography>
        ) : (
          <Table size="small">
            <TableHead>
              <TableRow>
                <TableCell>Competency</TableCell>
                <TableCell align="center">People</TableCell>
                <TableCell align="center">Avg level</TableCell>
                <TableCell align="center">Meeting target</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {distribution.map((d) => (
                <TableRow key={d.name}>
                  <TableCell>{d.name}</TableCell>
                  <TableCell align="center">{d.count}</TableCell>
                  <TableCell align="center">{d.avgCurrent.toFixed(1)}</TableCell>
                  <TableCell align="center">
                    {d.meeting}/{d.count}
                    {d.gaps > 0 && <Chip size="small" color="warning" label={`${d.gaps} gap`} sx={{ ml: 1 }} />}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        )}
      </ReportCard>
    </Box>
  );
}
