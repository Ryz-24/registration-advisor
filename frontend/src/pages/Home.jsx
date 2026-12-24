import { GraduationCap, BookOpen } from "lucide-react";
import { getPlan } from "../api";
import useLoad from "../useLoad";

function Home({ t }) {
  const plan = useLoad(getPlan); // same numbers as the Plan page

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
            <h3>{plan?.officialGpa}</h3>
            <span>{t.homePage.outOf}</span>
          </div>
        </div>

        <div className="summary-card">
          <div className="summary-icon">
            <BookOpen size={28} />
          </div>
          <div>
            <p>{t.completedHours}</p>
            <h3>{plan?.officialHours}</h3>
            <span>{t.creditHours}</span>
          </div>
        </div>

      </div>
    </div>
  );
}

export default Home;
