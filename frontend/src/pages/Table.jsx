import { useEffect, useState } from "react";
import { askAdvisor, buildSchedules, confirmSchedule, readRequest } from "../api";
import Week from "../components/Week";

const EXAMPLE = "بدي أسجل 15 ساعة هالفصل، وما بدي محاضرات الساعة 8، والخميس فاضي إذا بتقدر";

function Table({ t, language }) {
  const text = t.tablePage;
  const [request, setRequest] = useState(EXAMPLE);
  const [rules, setRules] = useState([]);
  const [result, setResult] = useState(null);
  const [selected, setSelected] = useState(0);
  const [confirmed, setConfirmed] = useState(null); // number of the confirmed option
  const [sent, setSent] = useState(null); // number of the option sent to the advisor

  async function handleRead() {
    setRules(await readRequest(request));
  }

  async function handleBuild(list) {
    setResult(await buildSchedules(list));
    setSelected(0);
    setConfirmed(null);
    setSent(null);
  }

  // Shows the example result when the page first opens. Delete this to start empty.
  useEffect(() => {
    readRequest(EXAMPLE).then((list) => {
      setRules(list);
      handleBuild(list);
    });
  }, []);

  const option = result?.options[selected];
  const mustRules = rules.filter((rule) => rule.must);
  const softRules = rules.filter((rule) => !rule.must);

  function showRule(rule) {
    return (
      <button
        type="button"
        key={rule.id}
        className={rule.must ? "chip must" : "chip"}
        aria-label={`${text.remove}: ${rule.text[language]}`}
        onClick={() => setRules(rules.filter((r) => r.id !== rule.id))}
      >
        {rule.text[language]}
        <span aria-hidden="true">×</span>
      </button>
    );
  }

  return (
    <div className="sra builder">

      {/* The student's request */}
      <section className="ask-panel">
        <h2 className="title">{text.title}</h2>
        <textarea dir="auto" rows={4} aria-label={text.requestLabel} value={request} onChange={(e) => setRequest(e.target.value)} />
        <button type="button" className="btn" onClick={handleRead}>{text.readRequest}</button>

        {mustRules.length > 0 && (
          <div>
            <h3>{text.must}</h3>
            <div className="chips">{mustRules.map(showRule)}</div>
          </div>
        )}
        {softRules.length > 0 && (
          <div>
            <h3>{text.ifPossible}</h3>
            <div className="chips">{softRules.map(showRule)}</div>
          </div>
        )}

        <p className="small">{text.removeHint}</p>
        <button type="button" className="btn primary" onClick={() => handleBuild(rules)}>{text.build}</button>
      </section>

      {/* The schedules */}
      {option && (
        <section className="result">
          <div className="options">
            {result.options.map((o, i) => (
              <button type="button" key={i} aria-pressed={i === selected} onClick={() => setSelected(i)}>
                <strong>{text.option} {i + 1}</strong>
                <span>{o.note[language]}</span>
              </button>
            ))}
          </div>

          <Week t={t} language={language} sections={option.sections} />

          <div className="decide">
            <div>
              <h3>{result.summary[language]}</h3>
              <p className="small">{text.suggestion}</p>
            </div>
            <button type="button" className="btn" disabled={sent === selected} onClick={async () => { await askAdvisor(option); setSent(selected); }}>
              {sent === selected ? text.sent : text.askAdvisor}
            </button>
            <button type="button" className="btn primary" disabled={confirmed === selected} onClick={async () => { await confirmSchedule(option); setConfirmed(selected); }}>
              {confirmed === selected ? text.confirmed : text.confirm}
            </button>
          </div>

          {result.problem && (
            <div className="notice">
              <strong>{result.problem.title[language]}</strong> {result.problem.text[language]}
            </div>
          )}

          <h3>{text.why}</h3>
          <ul className="why">
            {option.why.map((reason) => (
              <li key={reason.name.en}>
                <i className={`swatch ${reason.tone}`} />
                <strong>{reason.name[language]}</strong>
                <p>{reason.text[language]}</p>
              </li>
            ))}
          </ul>

          <div className="rule">
            <p lang="ar" dir="rtl">{result.quote}</p>
            <span className="small">{result.source[language]}</span>
          </div>
        </section>
      )}
    </div>
  );
}

export default Table;
