import { createContext, useContext, useEffect, useState } from "react";
import { api, getStoredUser, getToken } from "./api";

const AuthContext = createContext(null);

// Map a role to its dashboard route.
export function dashboardPath(role) {
  switch (role) {
    case "hr":
      return "/dashboard/hr";
    case "manager":
      return "/dashboard/manager";
    default:
      return "/dashboard/employee";
  }
}

export function AuthProvider({ children }) {
  // Seed from localStorage so a refresh keeps the user logged in immediately.
  const [user, setUser] = useState(() => getStoredUser());
  const [loading, setLoading] = useState(true);

  // Validate the stored token against the API on first load.
  useEffect(() => {
    if (!getToken()) {
      setUser(null);
      setLoading(false);
      return;
    }
    api
      .me()
      .then(setUser)
      .catch(() => setUser(null)) // request() clears the session on 401
      .finally(() => setLoading(false));
  }, []);

  const login = async (email, password) => {
    const u = await api.login(email, password);
    setUser(u);
    return u;
  };

  const logout = () => {
    api.logout();
    setUser(null);
  };

  return (
    <AuthContext.Provider value={{ user, loading, login, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}
