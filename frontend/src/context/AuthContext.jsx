import { useEffect, useState } from "react";
import { apiFetch, setToken } from "../api/client";
import { AuthContext } from "./authContextObject";

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiFetch("/api/auth/me")
      .then((data) => setUser(data.user))
      .catch(() => setUser(null))
      .finally(() => setLoading(false));
  }, []);

  async function login(email, password, intendedRole) {
    const data = await apiFetch("/api/auth/login", {
      method: "POST",
      body: { email, password, intended_role: intendedRole },
    });
    setToken(data.token);
    setUser(data.user);
    return data.user;
  }

  async function register(fullname, email, password, confirmPassword) {
    return apiFetch("/api/auth/register", {
      method: "POST",
      body: { fullname, email, password, confirm_password: confirmPassword },
    });
  }

  async function logout() {
    try {
      await apiFetch("/api/auth/logout", { method: "POST" });
    } catch {
      // token may already be invalid - clear local state regardless
    }
    setToken(null);
    setUser(null);
  }

  return (
    <AuthContext.Provider value={{ user, loading, login, register, logout }}>
      {children}
    </AuthContext.Provider>
  );
}
