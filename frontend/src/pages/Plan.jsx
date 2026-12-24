import { useState } from "react";
import { Upload } from "lucide-react";
import { answerQuestion, confirmPlan, deletePlan, editPlan, uploadPlan } from "../api";
import { courseName } from "../helpers";
import ErrorBox from "../components/ErrorBox";
import PlanQuestion from "../components/PlanQuestion";
import Courses from "./Courses";

function Plan({ t, language, plan, setPlan, goToTable }) {
  const text = t.planPage;
  const [tab, setTab] = useState(plan?.confirmed ? "courses" : "check");
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const [added, setAdded] = useState({ code: "", grade: "A", term: "" });

  // Runs one server call, then saves the plan it returns
  async function run(action) {
    setBusy(true);
    setError(null);
    try {
      const newPlan = await action();
      setPlan(newPlan);
      return newPlan;
    } catch (e) {
      setError(e);
      return null;
    } finally {
      setBusy(false);
    }
  }

  async function handleUpload(e) {
    const file = e.target.files[0];
    e.target.value = "";
    if (file && await run(() => uploadPlan(file))) setTab("check");
  }

  async function handleDelete() {
    await run(async () => { await deletePlan(); return null; });
    setTab("check");
  }

  async function handleConfirm() {
    if (await run(confirmPlan)) {
      setTab("courses");
      window.scrollTo(0, 0);
    }
  }

  async function handleAdd(e) {
    e.preventDefault();
    if (await run(() => editPlan({ add: added }))) setAdded({ code: "", grade: "A", term: "" });
  }

  const uploadButton = (
    <label className="btn file">
      <Upload size={18} />
      {busy ? text.reading : plan ? text.uploadAnother : text.chooseFile}
      <input type="file" accept=".pdf,.png,.jpg,.jpeg" disabled={busy} onChange={handleUpload} />
    </label>
  );

  /* No plan yet */
  if (!plan) {
    return (
      <div className="sra stack">
        <h2>{text.uploadTitle}</h2>
        <p>{text.uploadText}</p>
        <ErrorBox error={error} t={t} />
        <div>{uploadButton}</div>
      </div>
    );
  }

  const questions = plan.questions ?? [];

  return (
    <div className="sra stack">

      {/* Tabs. The second one asks to confirm the plan first. */}
      <div className="tabs">
        <button type="button" aria-pressed={tab === "check"} onClick={() => setTab("check")}>{text.checkTab}</button>
        <button type="button" aria-pressed={tab === "courses"} onClick={() => setTab("courses")}>{text.coursesTab}</button>
      </div>

      {tab === "courses" ? (
        plan.confirmed ? (
          <Courses t={t} language={language} goToTable={goToTable} />
        ) : (
          <>
            <ErrorBox error={error} t={t} />
            <div className="notice row">
              <strong className="grow">{questions.length > 0 ? t.errors.QUESTIONS_OPEN : t.errors.PLAN_NOT_CONFIRMED}</strong>
              {questions.length > 0
                ? <button type="button" className="btn primary" onClick={() => setTab("check")}>{text.checkTab}</button>
                : <button type="button" className="btn primary" disabled={busy} onClick={handleConfirm}>{text.confirm}</button>}
            </div>
          </>
        )
      ) : (
        <>
          <header className="head">
            <div>
              <h2>{text.title}</h2>
              <p>{text.subtitle}</p>
            </div>
            <div className="row">
              {uploadButton}
              <button type="button" className="link" disabled={busy} onClick={handleDelete}>{text.deletePlan}</button>
            </div>
          </header>

          <ErrorBox error={error} t={t} />

          {/* Questions */}
          {questions.length > 0 && (
            <section className="questions">
              <h3>{text.questionsTitle}: {questions.length}</h3>
              {questions.map((q, i) => (
                <PlanQuestion key={q.id ?? q.question_id ?? i} question={q} t={t} language={language} onAnswer={(id, value) => run(() => answerQuestion(id, value))} />
              ))}
            </section>
          )}

          {/* Courses we read */}
          <div className="tablebox">
            <table>
              <thead>
                <tr>
                  <th>{text.code}</th>
                  <th>{text.course}</th>
                  <th>{text.hours}</th>
                  <th>{text.grade}</th>
                  <th>{text.term}</th>
                  <th><span className="hide">{text.remove}</span></th>
                </tr>
              </thead>
              <tbody>
                {plan.courses.map((c) => {
                  const asked = questions.some((q) => q.row === c.row || q.items?.some((item) => item.row === c.row));
                  const grades = !c.grade || text.grades.includes(c.grade) ? text.grades : [c.grade, ...text.grades];
                  return (
                    <tr key={c.row} className={asked ? "asked" : ""}>
                      <td><bdi>{c.code}</bdi></td>
                      <th scope="row">
                        {courseName(c, language)}
                        {c.status !== "passed" && <small>{text.status[c.status] ?? c.status}</small>}
                      </th>
                      <td>{c.credits}</td>
                      <td>
                        <select className="field grade" dir="ltr" aria-label={`${text.grade}: ${courseName(c, language)}`} value={c.grade ?? ""} disabled={busy} onChange={(e) => run(() => editPlan({ row: c.row, grade: e.target.value }))}>
                          {!c.grade && <option value="">-</option>}
                          {grades.map((g) => <option key={g} value={g}>{g}</option>)}
                        </select>
                      </td>
                      <td><bdi>{c.term}</bdi></td>
                      <td><button type="button" className="link" disabled={busy} aria-label={`${text.remove}: ${courseName(c, language)}`} onClick={() => run(() => editPlan({ row: c.row, remove: true }))}>×</button></td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          {/* Add a course we missed */}
          <details>
            <summary>{text.addTitle}</summary>
            <form className="row" onSubmit={handleAdd}>
              <input className="field short" dir="ltr" required placeholder={text.courseCode} aria-label={text.courseCode} value={added.code} onChange={(e) => setAdded({ ...added, code: e.target.value.trim() })} />
              <select className="field grade" dir="ltr" aria-label={text.grade} value={added.grade} onChange={(e) => setAdded({ ...added, grade: e.target.value })}>
                {text.grades.map((g) => <option key={g} value={g}>{g}</option>)}
              </select>
              <input className="field short" dir="ltr" required placeholder="2025-1" aria-label={text.term} value={added.term} onChange={(e) => setAdded({ ...added, term: e.target.value.trim() })} />
              <button type="submit" className="btn" disabled={busy}>{text.add}</button>
            </form>
          </details>

          {plan.ignored?.length > 0 && (
            <details>
              <summary>{text.ignored} ({plan.ignored.length})</summary>
              <ul>{plan.ignored.map((line, i) => <li key={i} dir="auto" className="small">{line}</li>)}</ul>
            </details>
          )}

          {/* Totals and confirm */}
          <div className="dock">
            <div><span>{t.gpa}</span><b>{plan.computed?.gpa ?? "-"}</b><span>{text.printed}: {plan.printed?.gpa ?? "-"}</span></div>
            <div><span>{text.hours}</span><b>{plan.computed?.hours ?? "-"}</b><span>{text.printed}: {plan.printed?.hours ?? "-"}</span></div>
            <button type="button" className="btn primary" disabled={busy || questions.length > 0 || plan.confirmed} onClick={handleConfirm}>
              {plan.confirmed ? text.confirmed : questions.length > 0 ? `${text.questionsLeft}: ${questions.length}` : text.confirm}
            </button>
          </div>
        </>
      )}
    </div>
  );
}

export default Plan;
