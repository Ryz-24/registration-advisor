import { useState } from "react";
import { getCourses } from "../api";
import useLoad from "../useLoad";

// Shown inside the Plan page, second tab
function Courses({ t, language, goToTable }) {
  const text = t.coursesPage;
  const groups = useLoad(getCourses);
  const [selected, setSelected] = useState(0);

  if (!groups) return null;
  const group = groups[selected];

  return (
    <>
      <header className="head">
        <div>
          <h2>{text.youCanTake} {groups[0].courses.length} {text.coursesThisTerm}</h2>
          <p>{text.limits}</p>
        </div>
        <button type="button" className="btn primary" onClick={goToTable}>{text.build}</button>
      </header>

      {/* Groups: can take, not yet, not offered, passed */}
      <div className="counts">
        {groups.map((g, i) => (
          <button type="button" key={g.id} aria-pressed={i === selected} onClick={() => setSelected(i)}>
            <b>{g.courses.length}</b>
            {g.label[language]}
          </button>
        ))}
      </div>

      <div className="rule">
        <p lang="ar" dir="rtl">{group.quote}</p>
        <span className="small">{group.source[language]}</span>
      </div>

      <ul className="cards">
        {group.courses.map((course) => (
          <li key={course.code}>
            <h3>{course.name[language]}</h3>
            <p>{course.why[language]}</p>
            <div className="small meta">
              <bdi>{course.code}</bdi>
              <span>{course.hours} {course.hours === 1 ? text.hour : text.hours}</span>
              <span>{text.difficulty} {course.level}/5</span>
            </div>
          </li>
        ))}
      </ul>
    </>
  );
}

export default Courses;
