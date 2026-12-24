import { useEffect, useState } from "react";
import { buildSchedules, getEligibility, getSchedule, getSchedules, sendFeedback, understand } from "../api";
import { makeNames, reasonText, wishText } from "../helpers";
import AddWish from "../components/AddWish";
import ErrorBox from "../components/ErrorBox";
import ScheduleView from "../components/ScheduleView";
import Source from "../components/Source";

function Table({ t, language }) {
  const text = t.tablePage;
  const [courses, setCourses] = useState([]);
  const [request, setRequest] = useState("");
  const [conditions, setConditions] = useState([]); // must happen
  const [preferences, setPreferences] = useState([]); // if possible
  const [notes, setNotes] = useState(null); // what the server refused or did not understand
  const [result, setResult] = useState(null); // the last BuildResult
  const [schedules, setSchedules] = useState([]);
  const [selected, setSelected] = useState(0);
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  // On open: course names, and schedules the student already confirmed or sent to the advisor
  useEffect(() => {
    getEligibility().then((data) => setCourses(data.courses), setError);
    getSchedules().then((data) => setSchedules(data.schedules.filter((s) => s.status !== "suggested" || s.review)), setError);
  }, []);

  // While the advisor has not answered, check every 10 seconds
  const current = schedules[selected];
  const waitingId = current?.review?.status === "pending" ? current.id : null;
  useEffect(() => {
    if (!waitingId) return;
    const timer = setInterval(() => getSchedule(waitingId).then(replaceSchedule, () => {}), 10000);
    return () => clearInterval(timer);
  }, [waitingId]);

  const names = makeNames(courses);

  function replaceSchedule(changed) {
    setSchedules((old) => old.map((s) => (s.id === changed.id ? changed : s)));
  }

  async function run(action) {
    setBusy(true);
    setError(null);
    try {
      await action();
    } catch (e) {
      setError(e);
    } finally {
      setBusy(false);
    }
  }

  const handleRead = () => run(async () => {
    const data = await understand(request);
    setConditions(data.conditions);
    setPreferences(data.preferences);
    setNotes(data);
    setResult(null); // the old schedules answer an older request
    setSchedules((old) => old.filter((s) => s.status !== "suggested" || s.review));
    setSelected(0);
  });

  async function build(must, wanted, page) {
    const data = await buildSchedules(must, wanted, page);
    setResult(data);
    setSchedules((old) => (page > 0 ? [...old, ...data.schedules] : data.schedules));
    if (page === 0) setSelected(0);
  }

  const handleBuild = () => run(async () => {
    await build(conditions, preferences, 0);
    // The server checked the wishes again, so its answer replaces the first one
    setNotes((old) => old && { ...old, refused: [] });
  });
  const handleMore = () => run(() => build(conditions, preferences, result.page + 1));
  const handleFeedback = (reasons, why) => run(async () => {
    const wishes = await sendFeedback(current.id, reasons, why);
    setNotes({ not_understood: wishes.not_understood });
    setConditions(wishes.conditions);
    setPreferences(wishes.preferences);
    await build(wishes.conditions, wishes.preferences, 0);
    window.scrollTo(0, 0);
  });

  function addWish(wish, must) {
    // Only one "hours" wish makes sense, so a new one replaces the old one
    const keep = (w) => wish.type !== "credits" || w.type !== "credits";
    setConditions([...conditions.filter(keep), ...(must ? [wish] : [])]);
    setPreferences([...preferences.filter(keep), ...(must ? [] : [wish])]);
  }

  function showChips(list, setList, className) {
    return list.map((wish, i) => (
      <button type="button" key={i} className={className} aria-label={`${text.remove}: ${wishText(wish, names, t, language)}`} onClick={() => setList(list.filter((w) => w !== wish))}>
        {wishText(wish, names, t, language)}
        <span aria-hidden="true">×</span>
      </button>
    ));
  }

  const refused = [...(notes?.refused ?? []), ...(result?.refused ?? [])];

  return (
    <div className="sra builder">

      {/* What the student wants */}
      <section className="ask-panel">
        <h2 className="title">{text.title}</h2>
        <textarea dir="auto" rows={3} aria-label={text.requestLabel} placeholder={text.requestPlaceholder} value={request} onChange={(e) => setRequest(e.target.value)} />
        <button type="button" className="btn" disabled={busy || !request.trim()} onClick={handleRead}>{text.readRequest}</button>

        {conditions.length > 0 && <div><h3>{text.must}</h3><div className="chips">{showChips(conditions, setConditions, "chip must")}</div></div>}
        {preferences.length > 0 && <div><h3>{text.ifPossible}</h3><div className="chips">{showChips(preferences, setPreferences, "chip")}</div></div>}
        {conditions.length + preferences.length > 0 && <p className="small">{text.removeHint}</p>}
        {notes?.not_understood?.length > 0 && <div><h3>{text.notUnderstood}</h3>{notes.not_understood.map((x, i) => <p key={i} dir="auto" className="small">{String(x.text ?? x)}</p>)}</div>}

        <div><h3>{text.addWish}</h3><AddWish onAdd={addWish} courses={courses.filter((c) => ["allowed", "conditional"].includes(c.status))} t={t} language={language} /></div>
        <button type="button" className="btn primary" disabled={busy} onClick={handleBuild}>{busy ? text.working : text.build}</button>
      </section>

      {/* Schedules */}
      <section className="result">
        <ErrorBox error={error} t={t} />

        {refused.map((r, i) => (
          <div className="notice" key={i}>
            <strong>{text.refused}: {reasonText(r, names, t, language)}</strong>
            <Source source={r.source} t={t} />
          </div>
        ))}
        {result?.shortfall && (
          <div className="notice"><strong>{text.shortfall.replace("{asked}", result.shortfall.asked).replace("{possible}", result.shortfall.possible)}</strong></div>
        )}
        {result?.blocked_by?.map((b, i) => (
          <div className="notice" key={i}>
            <strong>{text.blockedBy}: {wishText(b.condition, names, t, language)}.</strong>{" "}
            {text.mostHours.replace("{hours}", b.most_hours_with_it).replace("{minimum}", b.minimum)}
          </div>
        ))}

        {!current && refused.length === 0 && <div className="empty">{result ? text.noSchedules : text.start}</div>}

        {current && (
          <>
            <div className="options">
              {schedules.map((s, i) => (
                <button type="button" key={s.id} aria-pressed={i === selected} onClick={() => setSelected(i)}>
                  <strong>{text.option} {i + 1}</strong>
                  <span>{s.credits} {t.coursesPage.hours}{t.comma}{text.status[s.status]}</span>
                </button>
              ))}
            </div>
            {result?.more && <div><button type="button" className="btn" disabled={busy} onClick={handleMore}>{text.more}</button></div>}
            <ScheduleView key={current.id} schedule={current} onChange={replaceSchedule} onFeedback={handleFeedback} names={names} t={t} language={language} />
          </>
        )}
      </section>
    </div>
  );
}

export default Table;
