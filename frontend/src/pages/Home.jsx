import { useEffect, useState } from "react";
import { GraduationCap, BookOpen } from "lucide-react";
import { getSchedules } from "../api";
import ReviewNote from "../components/ReviewNote";
import Week from "../components/Week";

function Home({ t, language, plan, active, goToPlan, goToTable }) {
  const [schedules, setSchedules] = useState([]);

  // Look again each time this page opens: the student may have just confirmed one
  useEffect(() => {
    if (active) getSchedules().then((data) => setSchedules(data.schedules), () => {});
  }, [active, plan]);

  // While the advisor has not answered, look again every 10 seconds
  const waiting = active && schedules.some((s) => s.review?.status === "pending");
  useEffect(() => {
    if (!waiting) return;
    const timer = setInterval(() => getSchedules().then((data) => setSchedules(data.schedules), () => {}), 10000);
    return () => clearInterval(timer);
  }, [waiting]);

  const confirmed = schedules.find((s) => s.status === "confirmed");
  const outdated = !confirmed && schedules.some((s) => s.status === "outdated" && s.review);

  // The advisor's newest answer, unless the student has confirmed a newer schedule since
  const answered = schedules.filter((s) => s.review && s.review.status !== "pending" && !(confirmed?.id > s.id)).at(-1);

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

      {/* The advisor's answer */}
      {answered && (
        <div className="sra home-review">
          <ReviewNote schedule={answered} t={t}>
            <button type="button" className="link" onClick={goToTable}>{t.homePage.openReview}</button>
          </ReviewNote>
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

      {/* The confirmed schedule, or an empty week */}
      <div className="sra stack my-week">
        <header className="head">
          <div>
            <h2>{t.homePage.weekTitle}</h2>
            <p>
              {confirmed
                ? `${confirmed.credits} ${t.creditHours}${t.comma}${t.homePage.term} \u200E${confirmed.term}\u200E`
                : outdated ? t.errors.SCHEDULE_OUTDATED : t.homePage.weekEmpty}
            </p>
          </div>
          {plan?.confirmed && (
            <button type="button" className={confirmed ? "btn" : "btn primary"} onClick={goToTable}>
              {confirmed ? t.homePage.changeWeek : t.coursesPage.build}
            </button>
          )}
        </header>
        <Week sections={confirmed?.sections ?? []} t={t} language={language} />
        {confirmed && <p className="small">{t.tablePage.suggestion}</p>}
      </div>
    </div>
  );
}

export default Home;
