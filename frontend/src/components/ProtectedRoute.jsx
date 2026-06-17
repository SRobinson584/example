import { Navigate } from "react-router-dom";
import { useAuth } from "../auth";
import AccessDenied from "./AccessDenied";
import Loading from "./Loading";

// Guards a route:
// - not logged in        -> redirect to /login
// - logged in, wrong role -> show an Access Denied message
// - logged in, allowed    -> render the page
//
// Pass `role` for a single allowed role, or `roles` for several.
export default function ProtectedRoute({ role, roles, children }) {
  const { user, loading } = useAuth();

  if (loading) {
    return <Loading />;
  }
  if (!user) {
    return <Navigate to="/login" replace />;
  }

  const allowed = roles || (role ? [role] : null);
  if (allowed && !allowed.includes(user.role)) {
    return <AccessDenied />;
  }
  return children;
}
