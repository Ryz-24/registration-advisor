import { useState } from "react";

// One question about the plan. The types are listed in PLAN.md, section 6.
function PlanQuestion({ question, onAnswer, t, language }) {
  const text = t.planPage;
  const [typed, setTyped] = useState("");
  const q = question;
  const id = q.id ?? q.question_id;
  const name = (o) => (language === "en" && o.name_en) || o.name || o.code;

  // Which buttons to show: [value to send, text on the button]
  const buttons = {
    CODE_LOOKALIKE: [["yes", text.yes], ["no", text.no]],
    CODE_UNCLEAR: [...(q.options ?? []).map((o) => [o.code, `${name(o)} (${o.code})`]), ["remove", text.notACourse]],
    CODE_UNKNOWN: [["keep", text.keep], ["remove", text.remove]],
    GRADE_UNCLEAR: (q.options?.length ? q.options : text.grades).map((g) => [g, g]),
    CREDITS_DIFFER: [["keep", text.ok]],
    SAME_TERM_TWICE: [["keep", text.keepBoth], ["remove", text.removeOne]],
    TOTAL_DIFFERS: [["keep", text.useOurs]],
    NO_PRINTED_TOTALS: [["keep", text.ok]],
  }[q.type] ?? [];

  // Fill the {words} in the sentence with the question's own values
  let sentence = text.questions[q.type] ?? q.type;
  const values = { ...q, what: q.what === "gpa" ? t.gpa : t.planPage.hours };
  for (const key of ["row", "other_row", "read", "printed", "catalog", "computed", "what"]) {
    sentence = sentence.replace(`{${key}}`, values[key] ?? "?");
  }

  return (
    <div className="plan-question">
      <div className="grow">
        <strong>{sentence}</strong>
        {q.items?.map((item) => (
          <div key={item.row}>{text.line} {item.row}: <bdi>{item.read}</bdi> → <bdi>{item.code}</bdi> {name(item)}</div>
        ))}
      </div>
      <div className="row">
        {q.type === "CODE_UNKNOWN" && (
          <form className="row" onSubmit={(e) => { e.preventDefault(); if (typed.trim()) onAnswer(id, typed.trim()); }}>
            <input className="field short" dir="ltr" inputMode="numeric" placeholder={text.courseCode} aria-label={text.courseCode} value={typed} onChange={(e) => setTyped(e.target.value)} />
            <button type="submit" className="pick">{text.useCode}</button>
          </form>
        )}
        {buttons.map(([value, label]) => (
          <button type="button" className="pick" key={value} onClick={() => onAnswer(id, value)}><bdi>{label}</bdi></button>
        ))}
      </div>
    </div>
  );
}

export default PlanQuestion;
