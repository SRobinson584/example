import { Box, Card, CardContent, Typography } from "@mui/material";

const toneColor = {
  good: "success.main",
  warn: "warning.main",
  bad: "error.main",
  "": "primary.main",
};

// Renders a responsive grid of metric cards. Each stat: { label, value, tone? }.
export default function StatCards({ stats }) {
  return (
    <Box
      sx={{
        display: "grid",
        gridTemplateColumns: "repeat(auto-fit, minmax(160px, 1fr))",
        gap: 2,
        mb: 3,
      }}
    >
      {stats.map((s) => (
        <Card key={s.label} sx={{ borderLeft: 4, borderColor: toneColor[s.tone || ""] }}>
          <CardContent>
            <Typography variant="h4" component="div" fontWeight={700}>
              {s.value}
            </Typography>
            <Typography variant="body2" color="text.secondary">
              {s.label}
            </Typography>
          </CardContent>
        </Card>
      ))}
    </Box>
  );
}
