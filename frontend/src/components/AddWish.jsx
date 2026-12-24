import { useState } from "react";
import { courseName } from "../helpers";

const TYPES = ["credits", "no_start_between", "not_before", "not_after", "day_off", "include", "exclude", "few_gaps"];

// A small form that builds one wish, for example { type: "day_off", day: "THU" }
function AddWish({ onAdd, courses, t, language }) {
  const text = t.tablePage;
  const [type, setType] = useState("credits");
  const [must, setMust] = useState(true);
  const [credits, setCredits] = useState(15);
  const [time, setTime] = useState("10:00");
  const [from, setFrom] = useState("08:00");
  const [to, setTo] = useState("08:59");
  const [day, setDay] = useState("THU");
  const [course, setCourse] = useState("");

  function handleSubmit(e) {
    e.preventDefault();
    const wish = {
      credits: { type, value: Number(credits) },
      no_start_between: { type, from, to },
      not_before: { type, time },
      not_after: { type, time },
      day_off: { type, day },
      include: { type, course: course || courses[0]?.code },
      exclude: { type, course: course || courses[0]?.code },
      few_gaps: { type },
    }[type];
    onAdd(wish, must);
  }

  return (
    <form className="add-wish" onSubmit={handleSubmit}>
      <select className="field" aria-label={text.wishType} value={type} onChange={(e) => setType(e.target.value)}>
        {TYPES.filter((x) => courses.length > 0 || (x !== "include" && x !== "exclude")).map((x) => <option key={x} value={x}>{text.wishTypes[x]}</option>)}
      </select>

      {type === "credits" && <input className="field" type="number" min="1" max="21" required aria-label={text.wishTypes.credits} value={credits} onChange={(e) => setCredits(e.target.value)} />}
      {(type === "not_before" || type === "not_after") && <input className="field" type="time" required aria-label={text.wishTypes[type]} value={time} onChange={(e) => setTime(e.target.value)} />}
      {type === "no_start_between" && (
        <div className="two">
          <input className="field" type="time" required aria-label={text.from} value={from} onChange={(e) => setFrom(e.target.value)} />
          <input className="field" type="time" required aria-label={text.to} value={to} onChange={(e) => setTo(e.target.value)} />
        </div>
      )}
      {type === "day_off" && (
        <select className="field" aria-label={text.wishTypes.day_off} value={day} onChange={(e) => setDay(e.target.value)}>
          {["SUN", "MON", "TUE", "WED", "THU"].map((d) => <option key={d} value={d}>{t.days[d]}</option>)}
        </select>
      )}
      {(type === "include" || type === "exclude") && (
        <select className="field" aria-label={text.wishTypes[type]} value={course} onChange={(e) => setCourse(e.target.value)}>
          {courses.map((c) => <option key={c.code} value={c.code}>{courseName(c, language)}</option>)}
        </select>
      )}

      <select className="field" aria-label={text.importance} value={must ? "must" : "if"} onChange={(e) => setMust(e.target.value === "must")}>
        <option value="must">{text.must}</option>
        <option value="if">{text.ifPossible}</option>
      </select>
      <button type="submit" className="btn">{text.add}</button>
    </form>
  );
}

export default AddWish;
