import { GraduationCap, BookOpen } from "lucide-react";

function Home({ t, plan, goToPlan }) {
  return (
    <div className="home-page">

      {/* Welcome section */}
      <div className="welcome-section">
        <h2>{t.welcome}</h2>
        <p>{t.welcomeText}</p>
      </div>

      {/* No plan yet, or not confirmed */}
      {!plan?.confirmed && (
        <div className="sra">
          <div className="notice row">
            <strong className="grow">{plan ? t.homePage.notConfirmed : t.homePage.noPlan}</strong>
            <button type="button" className="btn primary" onClick={goToPlan}>{plan ? t.homePage.review : t.homePage.upload}</button>
          </div>
        </div>
      )}

      {/* Academic summary */}
      <div className="academic-summary">

        <div className="summary-card">
          <div className="summary-icon">
            <GraduationCap size={28} />
          </div>
          <div>
            <p>{t.gpa}</p>
            <h3>{plan?.computed?.gpa ?? "-"}</h3>
            <span>{t.homePage.outOf}</span>
          </div>
        </div>

        <div className="summary-card">
          <div className="summary-icon">
            <BookOpen size={28} />
          </div>
          <div>
            <p>{t.completedHours}</p>
            <h3>{plan?.computed?.hours ?? "-"}</h3>
            <span>{t.creditHours}</span>
          </div>
        </div>

      </div>
    </div>
  );
}

export default Home;
