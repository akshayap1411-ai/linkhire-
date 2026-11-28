import { useAuth } from "../context/useAuth";
import { useNavigate } from "react-router-dom";

export default function Dashboard() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  async function handleLogout() {
    await logout();
    navigate("/choose-role");
  }

  return (
    <div style={{ padding: 40, fontFamily: "Poppins, sans-serif" }}>
      <h1>Hello, {user?.fullname} 👋</h1>
      <p>You're logged in as a <strong>{user?.role}</strong>.</p>
      <p style={{ color: "#6b7280" }}>
        This is the Phase 1 auth placeholder for the job seeker dashboard - the full dashboard
        (stats, recommended jobs, activity, skills) comes in Phase 2.
      </p>
      <button onClick={handleLogout} style={{ background: "#ef4444", color: "white", border: "none", padding: "10px 20px", borderRadius: 8 }}>
        Logout
      </button>
    </div>
  );
}
