import { useState } from "react";
import { Navigate, useNavigate } from "react-router-dom";
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  CircularProgress,
  Tab,
  Tabs,
  TextField,
  Typography,
} from "@mui/material";
import { api } from "../api";
import { dashboardPath, useAuth } from "../auth";

export default function LoginPage() {
  const { user, loading, login } = useAuth();
  const navigate = useNavigate();

  const [mode, setMode] = useState("login"); // "login" | "register"
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  const isLogin = mode === "login";

  if (!loading && user) {
    return <Navigate to={dashboardPath(user.role)} replace />;
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      if (!isLogin) await api.register(email, password);
      const u = await login(email, password);
      navigate(dashboardPath(u.role), { replace: true });
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Box
      sx={{
        minHeight: "100vh",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        p: 2,
      }}
    >
      <Card sx={{ width: 400, maxWidth: "100%" }} elevation={6}>
        <CardContent sx={{ p: 4 }}>
          <Typography variant="h5" align="center" gutterBottom>
            ACME Performance
          </Typography>

          <Tabs
            value={mode}
            onChange={(_, v) => {
              setMode(v);
              setError(null);
            }}
            variant="fullWidth"
            sx={{ mb: 3 }}
          >
            <Tab label="Sign in" value="login" />
            <Tab label="Register" value="register" />
          </Tabs>

          <Box component="form" onSubmit={handleSubmit} sx={{ display: "flex", flexDirection: "column", gap: 2 }}>
            <TextField
              label="Email"
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
              fullWidth
              autoComplete="email"
            />
            <TextField
              label="Password"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              fullWidth
              inputProps={{ minLength: isLogin ? undefined : 8 }}
              autoComplete={isLogin ? "current-password" : "new-password"}
            />

            {error && <Alert severity="error">{error}</Alert>}

            <Button
              type="submit"
              variant="contained"
              size="large"
              disabled={busy}
              startIcon={busy ? <CircularProgress size={18} color="inherit" /> : null}
            >
              {isLogin ? "Sign in" : "Register"}
            </Button>
          </Box>

          {isLogin && (
            <Typography variant="caption" component="p" align="center" sx={{ mt: 2, color: "text.secondary" }}>
              Demo (password <code>password123</code>):<br />
              hr@acmecorp.com · alice.nguyen@acmecorp.com · bob.carter@acmecorp.com
            </Typography>
          )}
        </CardContent>
      </Card>
    </Box>
  );
}
