import { useState } from "react";
import { courseName } from "../helpers";

const SIMPLE = ["too_early", "too_late", "long_gaps"];

// "Not for me": the student picks reasons, then we build again
function NotForMe({ schedule, onSend, t, language }) {
  const text = t.tablePage;
  const [picked, setPicked] = useState([]);
  const [day, setDay] = useState("");
  const [course, setCourse] = useState("");
  const [why, setWhy] = useState("");

  function toggle(type) {
    setPicked(picked.includes(type) ? picked.filter((x) => x !== type) : [...picked, type]);
  }

  const reasons = picked.map((type) => ({ type }));
  if (day) reasons.push({ type: "day_off", value: day });
  if (course) reasons.push({ type: "swap_course", value: course });

  return (
    <details>
      <summary>{text.notForMe}</summary>
      <div className="row">
        {SIMPLE.map((type) => (
          <button type="button" key={type} className="pick" aria-pressed={picked.includes(type)} onClick={() => toggle(type)}>{text.feedback[type]}</button>
        ))}
        <select className="field auto" aria-label={text.feedback.day_off} value={day} onChange={(e) => setDay(e.target.value)}>
          <option value="">{text.feedback.day_off}</option>
          {["SUN", "MON", "TUE", "WED", "THU"].map((d) => <option key={d} value={d}>{t.days[d]}</option>)}
        </select>
        <select className="field auto" aria-label={text.feedback.swap_course} value={course} onChange={(e) => setCourse(e.target.value)}>
          <option value="">{text.feedback.swap_course}</option>
          {schedule.sections.map((s) => <option key={s.course} value={s.course}>{courseName(s, language)}</option>)}
        </select>
        <textarea dir="auto" rows={2} maxLength={1000} placeholder={text.feedback.why} aria-label={text.feedback.why} value={why} onChange={(e) => setWhy(e.target.value)} />
        <button type="button" className="btn" disabled={reasons.length === 0 && !why.trim()} onClick={() => onSend(reasons, why.trim())}>{text.tryAgain}</button>
      </div>
    </details>
  );
}

export default NotForMe;
