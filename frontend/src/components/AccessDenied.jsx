import { Link as RouterLink } from "react-router-dom";
import { Box, Button, Paper, Typography } from "@mui/material";
import BlockIcon from "@mui/icons-material/Block";
import { dashboardPath, useAuth } from "../auth";

export default function AccessDenied() {
  const { user, logout } = useAuth();

  return (
    <Box sx={{ minHeight: "100vh", display: "flex", alignItems: "center", justifyContent: "center", p: 2 }}>
      <Paper elevation={6} sx={{ p: 5, textAlign: "center", maxWidth: 440 }}>
        <BlockIcon color="error" sx={{ fontSize: 56 }} />
        <Typography variant="h5" sx={{ mt: 1 }}>
          Access Denied
        </Typography>
        <Typography color="text.secondary" sx={{ mt: 1 }}>
          Your role{user ? ` (${user.role})` : ""} doesn't have permission to view this page.
        </Typography>
        <Box sx={{ mt: 3, display: "flex", gap: 1.5, justifyContent: "center", flexWrap: "wrap" }}>
          {user && (
            <Button variant="contained" component={RouterLink} to={dashboardPath(user.role)}>
              Go to my dashboard
            </Button>
          )}
          <Button variant="outlined" color="inherit" onClick={logout}>
            Log out
          </Button>
        </Box>
      </Paper>
    </Box>
  );
}
