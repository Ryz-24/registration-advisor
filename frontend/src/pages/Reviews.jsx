import { useEffect, useState } from "react";
import { decideReview, getReviews } from "../api";
import { courseName } from "../helpers";
import ErrorBox from "../components/ErrorBox";
import Week from "../components/Week";

// The advisor's inbox
function Reviews({ t, language }) {
  const text = t.reviewsPage;
  const [reviews, setReviews] = useState(null);
  const [openId, setOpenId] = useState(null);
  const [notes, setNotes] = useState({});
  const [error, setError] = useState(null);

  // Load now, then again every 10 seconds
  useEffect(() => {
    const load = () => getReviews().then((data) => { setReviews(data.reviews); setError(null); }, setError);
    load();
    const timer = setInterval(load, 10000);
    return () => clearInterval(timer);
  }, []);

  if (!reviews) return <div className="sra">{error ? <ErrorBox error={error} t={t} /> : t.loading}</div>;

  const review = reviews.find((r) => r.id === openId) ?? reviews[0];

  async function decide(decision) {
    setError(null);
    try {
      const changed = await decideReview(review.id, decision, notes[review.id] ?? "");
      setReviews((old) => old.map((r) => (r.id === changed.id ? { ...r, ...changed } : r)));
    } catch (e) {
      setError(e);
    }
  }

  return (
    <div className="sra stack">
      <header className="head"><div><h2>{text.title}</h2><p>{text.subtitle}</p></div></header>
      <ErrorBox error={error} t={t} />
      {!review && <div className="empty">{text.empty}</div>}

      {review && (
        <>
          <div className="options">
            {reviews.map((r) => (
              <button type="button" key={r.id} aria-pressed={r.id === review.id} onClick={() => setOpenId(r.id)}>
                <strong>{text.student} {r.alias}</strong>
                <span>{r.schedule.credits} {t.coursesPage.hours}{t.comma}{t.tablePage.reviewStatus[r.status]}</span>
              </button>
            ))}
          </div>

          <div className="review">
            <Week sections={review.schedule.sections} t={t} language={language} />
            <section className="ask-panel">
              <div><h3>{text.message}</h3><p dir="auto">{review.message || text.noMessage}</p></div>
              {review.plan ? (
                <div>
                  <h3>{t.gpa} {review.plan.gpa}{t.comma}{review.plan.hours} {t.coursesPage.hours}</h3>
                  <details>
                    <summary>{text.grades}</summary>
                    <ul>{review.plan.courses.map((c, i) => <li key={i}>{courseName(c, language)}: <bdi>{c.grade}</bdi></li>)}</ul>
                  </details>
                </div>
              ) : <p className="small">{text.notShared}</p>}

              {review.status === "pending" ? (
                <>
                  <textarea dir="auto" rows={3} placeholder={text.note} aria-label={text.note} value={notes[review.id] ?? ""} onChange={(e) => setNotes({ ...notes, [review.id]: e.target.value })} />
                  <div className="row">
                    <button type="button" className="btn dark" onClick={() => decide("approved")}>{text.approve}</button>
                    <button type="button" className="btn" onClick={() => decide("rejected")}>{text.reject}</button>
                  </div>
                </>
              ) : (
                <div><h3>{t.tablePage.reviewStatus[review.status]}</h3><p dir="auto">{review.note}</p></div>
              )}
            </section>
          </div>
        </>
      )}
    </div>
  );
}

export default Reviews;
