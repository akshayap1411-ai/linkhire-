import { Link } from "react-router-dom";
import "./Home.css";

export default function Home() {
  return (
    <div className="home-page">
      <div className="topbar">
        <div className="logo">JobPortal</div>
        <div>
          <Link to="/choose-role" className="btn">Login</Link>
          <Link to="/register" className="btn">Register</Link>
        </div>
      </div>

      <div className="hero">
        <h1>Find Your Dream Job Faster</h1>
        <p>
          Search jobs, build your profile, upload your resume, and get smart recommendations
          tailored to your skills and interests.
        </p>
        <div className="hero-buttons">
          <Link to="/register" className="btn">Get Started</Link>
          <Link to="/choose-role" className="btn">Login</Link>
        </div>
      </div>

      <div className="features">
        <div className="feature-card">
          <h3>Smart Profile</h3>
          <p>Create a professional profile in minutes.</p>
        </div>
        <div className="feature-card">
          <h3>Job Search</h3>
          <p>Search jobs based on skills, location, and interest.</p>
        </div>
        <div className="feature-card">
          <h3>Resume Upload</h3>
          <p>Upload and manage your resume easily.</p>
        </div>
        <div className="feature-card">
          <h3>Recommendations</h3>
          <p>Get personalized job suggestions (coming soon).</p>
        </div>
      </div>

      <div className="footer">© 2026 Job Portal | Built with Flask</div>
    </div>
  );
}
