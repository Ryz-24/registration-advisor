
import { GraduationCap, BookOpen } from "lucide-react";

function Home({ t }) {
  return (
    <div className="home-page">

      {/* Welcome section */}
      <div className="welcome-section">
        <h2>{t.welcome}</h2>
        <p>{t.welcomeText}</p>
      </div>

      {/* Academic summary */}
      <div className="academic-summary">

        <div className="summary-card">
          <div className="summary-icon">
            <GraduationCap size={28} />
          </div>
          <div>
            <p>{t.gpa}</p>
            <h3>3.45</h3>
            <span>Out of 4.00</span>
          </div>
        </div>

        <div className="summary-card">
          <div className="summary-icon">
            <BookOpen size={28} />
          </div>
          <div>
            <p>{t.completedHours}</p>
            <h3>72</h3>
            <span>{t.creditHours}</span>
          </div>
        </div>

      </div>
    </div>
  );
}

export default Home;
