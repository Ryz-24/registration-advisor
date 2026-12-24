import { reviewStatus } from "../helpers";

// The advisor's answer. Red = rejected or needs changes, grey = everything else.
function ReviewNote({ schedule, t, children }) {
  const review = schedule.review;
  return (
    <div className={review.status === "rejected" ? "notice" : "rule"} role="status">
      <p><strong>{t.tablePage.advisorReply}: {reviewStatus(review.status, schedule.needs_approval, t)}</strong></p>
      {review.note && <p dir="auto">{review.note}</p>}
      {children}
    </div>
  );
}

export default ReviewNote;
