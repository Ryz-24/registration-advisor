import { useEffect, useState } from "react";
import { getAdminStatus, uploadData } from "../api";
import { errorText } from "../helpers";
import ErrorBox from "../components/ErrorBox";

function Admin({ t }) {
  const text = t.adminPage;
  const [status, setStatus] = useState(null);
  const [error, setError] = useState(null);
  const [results, setResults] = useState({}); // { catalog: { ok } or { error }, ... }
  const [busy, setBusy] = useState("");

  useEffect(() => {
    getAdminStatus().then(setStatus, setError);
  }, []);

  async function handleUpload(kind, e) {
    const file = e.target.files[0];
    e.target.value = "";
    if (!file) return;
    setBusy(kind);
    try {
      const result = await uploadData(kind, file);
      if (result.status) setStatus(result.status);
      setResults((old) => ({ ...old, [kind]: result }));
    } catch (uploadError) {
      setResults((old) => ({ ...old, [kind]: { error: uploadError } }));
    } finally {
      setBusy("");
    }
  }

  const warningText = (w) => {
    const code = w.code ?? w.warning ?? w.error ?? w;
    return `${t.warnings[code] ?? code}${w.row ? ` (${text.row} ${w.row})` : ""}`;
  };

  return (
    <div className="sra stack">
      <header className="head">
        <div>
          <h2>{text.title}</h2>
          <p>{text.subtitle}</p>
        </div>
      </header>
      <ErrorBox error={error} t={t} />

      <div className="files">
        {["catalog", "timetable", "guide"].map((kind) => {
          const now = status?.[kind];
          const result = results[kind];
          return (
            <section key={kind}>
              <div>
                <h3>{text[kind]}</h3>
                {now?.filename && <p className="small"><bdi>{now.filename}</bdi></p>}
              </div>
              <p>{now?.count ? <>{text.inUse}: <strong>{now.count} {text.unit[kind]}</strong>{now.term && <>{t.comma}<bdi>{now.term}</bdi></>}</> : text.nothing}</p>
              <label className="btn file">
                {busy === kind ? t.loading : text.upload}
                <input type="file" accept={kind === "guide" ? ".md,.txt" : ".csv"} disabled={busy !== ""} aria-label={`${text.upload}: ${text[kind]}`} onChange={(e) => handleUpload(kind, e)} />
              </label>

              {result?.ok && (
                <div className="rule" role="status">
                  <p><strong>{text.accepted}</strong></p>
                  {result.schedules_outdated > 0 && <p>{text.outdated}: {result.schedules_outdated}</p>}
                  {result.warnings?.map((w, i) => <p key={i} className="small">{warningText(w)}</p>)}
                </div>
              )}

              {result?.error && (
                <div className="notice" role="alert">
                  <strong>{errorText(result.error, t)}</strong> {text.unchanged}
                  {result.error.params.looks_like && <p>{text.looksLike}: {text[result.error.params.looks_like] ?? result.error.params.looks_like}</p>}
                  {result.error.rows.length > 0 && (
                    <table>
                      <thead><tr><th>{text.row}</th><th>{text.value}</th><th>{text.problem}</th></tr></thead>
                      <tbody>
                        {result.error.rows.map((r, i) => (
                          <tr key={i}><th scope="row">{r.row}</th><td><bdi dir="ltr">{r.value}</bdi></td><td>{t.rowErrors[r.error] ?? r.error}</td></tr>
                        ))}
                      </tbody>
                    </table>
                  )}
                </div>
              )}
            </section>
          );
        })}
      </div>

      {status?.courses_without_section?.length > 0 && (
        <details>
          <summary>{text.withoutSection}: {status.courses_without_section.length}</summary>
          <p className="small"><bdi>{status.courses_without_section.map((c) => c.code ?? c).join(", ")}</bdi></p>
        </details>
      )}
    </div>
  );
}

export default Admin;
