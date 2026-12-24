import { useState } from "react";
import { askAdvisor, confirmSchedule } from "../api";
import { courseName, reasonText, reviewStatus, wishText } from "../helpers";
import ErrorBox from "./ErrorBox";
import NotForMe from "./NotForMe";
import Source from "./Source";
import Week, { getTones } from "./Week";

// One schedule: the week, confirm, advisor, preferences and reasons
function ScheduleView({ schedule, onChange, onFeedback, names, t, language }) {
  const text = t.tablePage;
  const [error, setError] = useState(null);
  const [message, setMessage] = useState("");
  const [share, setShare] = useState(false);
  const review = schedule.review;
  const mustWait = schedule.needs_approval && review?.status !== "approved";
  const tones = getTones(schedule.sections);
  const allNames = { ...names, ...Object.fromEntries(schedule.sections.map((s) => [s.course, s])) };

  async function run(action) {
    setError(null);
    try {
      onChange(await action());
    } catch (e) {
      setError(e);
    }
  }

  return (
    <>
      <Week sections={schedule.sections} t={t} language={language} />

      <div className="decide">
        <div>
          <h3>{schedule.credits} {text.hoursNoClash}</h3>
          <p className="small">{text.suggestion}</p>
        </div>
        <button type="button" className="btn primary" disabled={mustWait || schedule.status !== "suggested"} onClick={() => run(() => confirmSchedule(schedule.id))}>
          {schedule.status === "suggested" ? text.confirm : text.status[schedule.status]}
        </button>
      </div>
      <ErrorBox error={error} t={t} />
      {mustWait && <div className="notice"><strong>{t.reasons.NEEDS_APPROVAL}</strong></div>}

      {/* Wishes we could not meet */}
      {schedule.preferences.filter((p) => !p.met).map((p, i) => (
        <div className="notice" key={i}>
          <strong>{text.notMet}: {wishText(p.wish, allNames, t, language)}.</strong>{" "}
          {p.in_the_way?.length > 0 && <>{text.inTheWay}: {p.in_the_way.map((c) => (allNames[c] ? courseName(allNames[c], language) : c)).join(t.comma)}. </>}
          {p.most_hours_with_it != null && text.mostHours.replace("{hours}", p.most_hours_with_it).replace("{minimum}", p.minimum)}
        </div>
      ))}

      {/* Advisor */}
      {review ? (
        <div className="rule">
          <p><strong>{text.advisorReply}: {reviewStatus(review.status, schedule.needs_approval, t)}</strong></p>
          {review.note && <p dir="auto">{review.note}</p>}
        </div>
      ) : (
        <details open={mustWait || undefined}>
          <summary>{text.askAdvisor}</summary>
          <form className="stack-small" onSubmit={(e) => { e.preventDefault(); run(() => askAdvisor(schedule.id, message, share)); }}>
            <textarea dir="auto" rows={2} placeholder={text.advisorMessage} aria-label={text.advisorMessage} value={message} onChange={(e) => setMessage(e.target.value)} />
            <label className="check"><input type="checkbox" checked={share} onChange={(e) => setShare(e.target.checked)} />{text.share}</label>
            <div><button type="submit" className="btn">{text.send}</button></div>
          </form>
        </details>
      )}

      {schedule.status === "suggested" && <NotForMe schedule={schedule} onSend={onFeedback} t={t} language={language} />}

      {/* Why each course */}
      <h3>{text.why}</h3>
      <ul className="why">
        {schedule.sections.map((s) => {
          const reasons = s.reasons ?? [];
          const quoted = reasons.find((r) => r.source?.type === "guide");
          return (
            <li key={s.course}>
              <i className={`swatch ${tones[s.course]}`} />
              <strong>{courseName(s, language)}</strong>
              {reasons.map((r, i) => <p key={i}>{reasonText(r, allNames, t, language)}</p>)}
              {s.conditional && <p>{text.conditional}</p>}
              {s.other_code && <p>{text.otherCode} <bdi>{s.other_code}</bdi></p>}
              <p>{s.seats == null ? text.seatsUnknown : `${text.seats}: ${s.seats}`}</p>
              {quoted && <details><summary>{t.coursesPage.showSource}</summary><Source source={quoted.source} t={t} /></details>}
            </li>
          );
        })}
      </ul>
    </>
  );
}

export default ScheduleView;
