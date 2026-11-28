import { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { useAuth } from "../context/useAuth";
import "./AuthForms.css";

export default function Login() {
  const [searchParams] = useSearchParams();
  const role = searchParams.get("role") || "";
  const { login } = useAuth();
  const navigate = useNavigate();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const heading =
    role === "admin" ? "Recruiter / Admin Login" :
    role === "user" ? "Job Seeker Login" :
    "Welcome Back";

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      const user = await login(email, password, role);
      navigate(user.role === "admin" ? "/admin/dashboard" : "/dashboard");
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="auth-page">
      <div className="auth-card">
        <div className="text-center mb-4">
          <div className="logo">💼</div>
          <h2>{heading}</h2>
          <p className="text-muted">Login to continue</p>
          {error && <p style={{ color: "red" }}>{error}</p>}
        </div>

        <form onSubmit={handleSubmit}>
          <div className="mb-3">
            <label className="form-label">Email</label>
            <input
              type="email"
              className="form-control"
              placeholder="Enter your email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
            />
          </div>

          <div className="mb-4">
            <label className="form-label">Password</label>
            <input
              type="password"
              className="form-control"
              placeholder="Enter password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
            />
          </div>

          <button type="submit" className="btn btn-primary w-100" disabled={submitting}>
            {submitting ? "Logging in..." : "Login"}
          </button>
        </form>

        {role !== "admin" && (
          <p className="text-center mt-4">
            Don't have an account? <Link to="/register">Register</Link>
          </p>
        )}

        <p className="text-center mt-2">
          <Link to="/choose-role">⬅ Choose a different login type</Link>
        </p>
      </div>
    </div>
  );
}
