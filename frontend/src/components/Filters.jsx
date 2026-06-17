import { Box } from "@mui/material";

// Responsive row of filter controls — wraps onto multiple lines on mobile.
export default function Filters({ children }) {
  return (
    <Box sx={{ display: "flex", flexWrap: "wrap", gap: 2, mb: 2 }}>{children}</Box>
  );
}
