import { useEffect, useState } from "react";
import { Upload } from "lucide-react";
import { confirmPlan, deletePlan, getPlan, uploadPlan } from "../api";
import Courses from "./Courses";

function Plan({ t, language, goToTable }) {
  const text = t.planPage;
  const [tab, setTab] = useState("check"); // "check" or "courses"
  const [plan, setPlan] = useState(undefined); // undefined = loading, null = no plan
  const [answers, setAnswers] = useState({}); // { q1: "1910011250", q2: "B-" }
  const [typing, setTyping] = useState(null); // id of the question where the student types a code

  useEffect(() => {
    getPlan().then(setPlan);
  }, []);

  function setAnswer(id, value) {
    setAnswers((old) => ({ ...old, [id]: value }));
  }

  function resetAnswers() {
    setAnswers({});
    setTyping(null);
  }

  async function handleUpload(e) {
    const file = e.target.files[0];
    e.target.value = "";
    if (!file) return;
    setPlan(await uploadPlan(file));
    resetAnswers();
  }

  async function handleDelete() {
    await deletePlan();
    setPlan(null);
    resetAnswers();
  }

  async function handleConfirm() {
    await confirmPlan(answers);
    setTab("courses");
    window.scrollTo(0, 0);
  }

  if (plan === undefined) return null;

  /* No plan yet */
  if (plan === null) {
    return (
      <div className="sra stack">
        <h2>{text.uploadTitle}</h2>
        <p>{text.uploadText}</p>
        <div>
          <label className="btn file">
            <Upload size={18} />
            {text.chooseFile}
            <input type="file" accept=".pdf,image/*" onChange={handleUpload} />
          </label>
        </div>
      </div>
    );
  }

  const questionsLeft = plan.lines.filter((line) => line.ask && !answers[line.ask.id]).length;

  return (
    <div className="sra stack">

      {/* Tabs */}
      <div className="tabs">
        <button type="button" aria-pressed={tab === "check"} onClick={() => setTab("check")}>{text.checkTab}</button>
        <button type="button" aria-pressed={tab === "courses"} onClick={() => setTab("courses")}>{text.coursesTab}</button>
      </div>

      {tab === "courses" ? (
        <Courses t={t} language={language} goToTable={goToTable} />
      ) : (
        <>
          <header className="head">
            <div>
              <h2>{text.title}</h2>
              <p>{text.subtitle}</p>
            </div>
            <div className="row">
              <label className="btn file">
                <Upload size={18} />
                {text.uploadAnother}
                <input type="file" accept=".pdf,image/*" onChange={handleUpload} />
              </label>
              <button type="button" className="link" onClick={handleDelete}>{text.deletePlan}</button>
            </div>
          </header>

          {/* Courses read from the plan. A line with "ask" has a question under it. */}
          <div className="tablebox">
            <table>
              <thead>
                <tr>
                  <th>{text.code}</th>
                  <th>{text.course}</th>
                  <th>{text.hours}</th>
                  <th>{text.grade}</th>
                  <th>{text.term}</th>
                </tr>
              </thead>
              {plan.lines.map((line, i) => {
                const ask = line.ask;
                const answer = ask && answers[ask.id];
                const code = ask?.field === "code" && answer ? answer : line.code;
                const grade = ask?.field === "grade" && answer ? answer : line.grade;

                return (
                  <tbody key={i} className={!ask ? "" : answer ? "asked done" : "asked"}>
                    <tr className={line.dropped ? "dropped" : ""}>
                      <td className={ask?.field === "code" && !answer ? "bad" : ""}><bdi>{code}</bdi></td>
                      <th scope="row">
                        {line.name[language]}
                        {line.note && <small>{line.note[language]}</small>}
                      </th>
                      <td>{line.hours}</td>
                      <td className={ask?.field === "grade" && !answer ? "bad" : ""}><bdi>{grade}</bdi></td>
                      <td><bdi>{line.term}</bdi></td>
                    </tr>

                    {ask && (
                      <tr className="question">
                        <td colSpan={5}>
                          <div className="row">
                            <strong>{ask.text[language]}</strong>
                            {ask.choices.map((choice) => (
                              <button
                                type="button"
                                key={choice.value}
                                className="pick"
                                aria-pressed={answer === choice.value}
                                onClick={() => {
                                  setTyping(null);
                                  setAnswer(ask.id, answer === choice.value ? null : choice.value);
                                }}
                              >
                                <bdi>{choice.label[language]}</bdi>
                              </button>
                            ))}

                            {ask.field === "code" && typing !== ask.id && (
                              <button type="button" className="pick" onClick={() => { setTyping(ask.id); setAnswer(ask.id, null); }}>
                                {text.anotherCourse}
                              </button>
                            )}
                            {typing === ask.id && (
                              <input
                                className="code"
                                dir="ltr"
                                autoFocus
                                inputMode="numeric"
                                placeholder={text.courseCode}
                                aria-label={text.courseCode}
                                onChange={(e) => setAnswer(ask.id, e.target.value.trim())}
                              />
                            )}
                          </div>
                        </td>
                      </tr>
                    )}
                  </tbody>
                );
              })}
            </table>
          </div>

          {/* Totals and confirm */}
          <div className="dock">
            <div><span>{text.gpa}</span><b>{plan.officialGpa}</b></div>
            <div><span>{text.hours}</span><b>{plan.officialHours}</b></div>
            <button type="button" className="btn primary" disabled={questionsLeft > 0} onClick={handleConfirm}>
              {questionsLeft === 0 ? text.confirm : `${text.questionsLeft}: ${questionsLeft}`}
            </button>
          </div>
        </>
      )}
    </div>
  );
}

export default Plan;
