import { useEffect, useState } from "react";
import { getEligibility } from "../api";
import { courseName, makeNames, reasonText } from "../helpers";
import ErrorBox from "../components/ErrorBox";
import Source from "../components/Source";

const STATUSES = ["allowed", "conditional", "blocked", "not_offered", "in_progress", "requirement_complete", "passed"];

// Shown inside the Plan page, second tab
function Courses({ t, language, goToTable }) {
  const text = t.coursesPage;
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [status, setStatus] = useState("allowed");

  useEffect(() => {
    getEligibility().then(setData, setError);
  }, []);

  if (error) return <ErrorBox error={error} t={t} />;
  if (!data) return <p>{t.loading}</p>;

  const names = makeNames(data.courses);
  const count = (s) => data.courses.filter((c) => c.status === s).length;
  const shown = data.courses.filter((c) => c.status === status);

  return (
    <>
      <header className="head">
        <div>
          <h2>{text.youCanTake} {count("allowed")} {text.coursesThisTerm}</h2>
          <p>
            {t.gpa} {data.gpa}{t.comma}{data.hours} {text.hours}
            {data.limits?.max && <>. {text.limits.replace("{min}", data.limits.min).replace("{max}", data.limits.max)}</>}
          </p>
        </div>
        <button type="button" className="btn primary" onClick={goToTable}>{text.build}</button>
      </header>

      {data.probation && <div className="notice"><strong>{text.probation}</strong></div>}

      {/* One button for each status that has courses */}
      <div className="counts">
        {STATUSES.filter((s) => s === "allowed" || count(s) > 0).map((s) => (
          <button type="button" key={s} aria-pressed={s === status} onClick={() => setStatus(s)}>
            <b>{count(s)}</b>
            {text.status[s]}
          </button>
        ))}
      </div>

      <ul className="cards">
        {shown.map((c) => {
          const quoted = c.reasons.find((r) => r.source?.type === "guide") ?? c.reasons.find((r) => r.source);
          return (
            <li key={c.code}>
              <h3>{courseName(c, language)}</h3>
              {c.reasons.map((r, i) => <p key={i}>{reasonText(r, names, t, language)}</p>)}
              {c.repeat && <p>{t.reasons.MAY_REPEAT}</p>}
              <div className="small meta">
                <bdi>{c.code}</bdi>
                <span>{c.credits} {c.credits === 1 ? text.hour : text.hours}</span>
                {c.difficulty && <span>{text.difficulty} {c.difficulty}/5</span>}
              </div>
              {quoted && (
                <details>
                  <summary>{text.showSource}</summary>
                  <Source source={quoted.source} t={t} />
                </details>
              )}
            </li>
          );
        })}
      </ul>
    </>
  );
}

export default Courses;
