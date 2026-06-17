import { createTheme } from "@mui/material/styles";

// Dark theme matching the app's slate palette.
const theme = createTheme({
  palette: {
    mode: "dark",
    primary: { main: "#3b82f6" },
    success: { main: "#4ade80" },
    warning: { main: "#f59e0b" },
    error: { main: "#f87171" },
    background: { default: "#0f172a", paper: "#1e293b" },
    divider: "#334155",
  },
  shape: { borderRadius: 10 },
  components: {
    MuiPaper: { styleOverrides: { root: { backgroundImage: "none" } } },
  },
});

export default theme;
