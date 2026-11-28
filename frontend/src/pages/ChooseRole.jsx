import { Link } from "react-router-dom";
import "./ChooseRole.css";

export default function ChooseRole() {
  return (
    <div className="choose-role-page">
      <div className="brand">
        <div className="brand-icon"><i className="bi bi-briefcase-fill"></i></div>
        <div>
          <h1>LinkHire</h1>
          <small>AI-Powered Career Intelligence Platform</small>
        </div>
      </div>

      <div className="chooser">
        <h2>Continue as...</h2>
        <p>Choose how you'd like to sign in</p>

        <div className="role-cards">
          <Link to="/login?role=user" className="role-card">
            <div className="role-icon"><i className="bi bi-person-fill"></i></div>
            <h3>Job Seeker</h3>
            <p>Search jobs, build your profile, upload your resume and get AI-powered recommendations.</p>
            <span className="go-arrow">Continue as Job Seeker &rarr;</span>
          </Link>

          <Link to="/login?role=admin" className="role-card">
            <div className="role-icon"><i className="bi bi-briefcase-fill"></i></div>
            <h3>Recruiter / Admin</h3>
            <p>Post jobs, review applicants and get AI-based candidate rankings.</p>
            <span className="go-arrow">Continue as Recruiter &rarr;</span>
          </Link>
        </div>

        <Link to="/" className="back-link">&larr; Back to Home</Link>
      </div>
    </div>
  );
}
