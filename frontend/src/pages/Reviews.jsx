import { useEffect, useState } from "react";
import { decideReview, getReviews } from "../api";
import { courseName, reviewStatus } from "../helpers";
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

  const review = reviews.find((r) => r.id === openId); // nothing is open at first: only the inbox shows

  async function decide(decision) {
    setError(null);
    try {
      const changed = await decideReview(review.id, decision, notes[review.id] ?? "");
      setReviews((old) => old.map((r) => (r.id === changed.id ? { ...r, ...changed } : r)));
    } catch (e) {
      setError(e);
    }
  }

  function open(id) {
    setOpenId(id);
    setError(null);
    window.scrollTo(0, 0);
  }

  /* The inbox: one line for each request */
  if (!review) {
    const groups = [
      [text.newRequests, reviews.filter((r) => r.status === "pending")],
      [text.answered, reviews.filter((r) => r.status !== "pending")],
    ];
    return (
      <div className="sra stack">
        <header className="head"><div><h2>{text.title}</h2><p>{text.subtitle}</p></div></header>
        <ErrorBox error={error} t={t} />
        {reviews.length === 0 && <div className="empty">{text.empty}</div>}

        {groups.filter(([, list]) => list.length > 0).map(([title, list]) => (
          <section key={title}>
            <h3>{title} ({list.length})</h3>
            <ul className="inbox">
              {list.map((r) => (
                <li key={r.id}>
                  <button type="button" className={r.status === "pending" ? "unread" : ""} onClick={() => open(r.id)}>
                    <strong>{text.student} {r.alias}</strong>
                    <span className="message" dir="auto">{r.message || text.noMessage}</span>
                    <span>{r.schedule.credits} {t.coursesPage.hours}</span>
                    <span className={r.status === "pending" && r.schedule.needs_approval ? "tag" : ""}>
                      {r.status !== "pending" ? reviewStatus(r.status, r.schedule.needs_approval, t) : r.schedule.needs_approval ? text.needsApproval : text.opinion}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          </section>
        ))}
      </div>
    );
  }

  /* One request */
  const needsApproval = review.schedule.needs_approval; // more than 18 hours
  const note = notes[review.id] ?? "";

  return (
    <div className="sra stack">
      <div><button type="button" className="link" onClick={() => open(null)}>{text.back}</button></div>
      <header className="head">
        <div>
          <h2>{text.student} {review.alias}</h2>
          <p>{review.schedule.credits} {t.coursesPage.hours}{t.comma}{needsApproval ? text.needsApproval : text.opinion}</p>
        </div>
      </header>
      <ErrorBox error={error} t={t} />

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
              <textarea dir="auto" rows={3} maxLength={1000} placeholder={text.note} aria-label={text.note} value={note} onChange={(e) => setNotes({ ...notes, [review.id]: e.target.value })} />
              <div className="row">
                <button type="button" className="btn dark" onClick={() => decide("approved")}>{needsApproval ? text.approve : text.good}</button>
                {/* "Needs changes" without saying what does not help the student */}
                <button type="button" className="btn" disabled={!needsApproval && !note.trim()} onClick={() => decide("rejected")}>{needsApproval ? text.reject : text.change}</button>
              </div>
              {!needsApproval && <p className="small">{text.changeHint}</p>}
            </>
          ) : (
            <div><h3>{reviewStatus(review.status, needsApproval, t)}</h3><p dir="auto">{review.note}</p></div>
          )}
        </section>
      </div>
    </div>
  );
}

export default Reviews;
