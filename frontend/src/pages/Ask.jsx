import { useState } from "react";
import { askGuide } from "../api";
import { errorText } from "../helpers";
import Source from "../components/Source";

function Ask({ t }) {
  const text = t.askPage;
  const [question, setQuestion] = useState("");
  const [chat, setChat] = useState([]); // [{ question, reply }] and reply is null while waiting

  async function send(value) {
    const asked = value.trim();
    if (!asked) return;
    setQuestion("");
    const id = Date.now();
    setChat((old) => [...old, { id, question: asked, reply: null }]);
    let reply;
    try {
      reply = await askGuide(asked);
    } catch (error) {
      reply = { error };
    }
    setChat((old) => old.map((m) => (m.id === id ? { ...m, reply } : m)));
  }

  function replyText(reply) {
    if (!reply) return t.loading;
    if (reply.error) return errorText(reply.error, t);
    return reply.found ? reply.answer : text.notInGuide;
  }

  return (
    <div className="sra chat">
      <h2>{text.title}</h2>

      {/* Messages */}
      <div className="messages" aria-live="polite">
        {chat.map((m) => (
          <article key={m.id}>
            <p className="mine" dir="auto">{m.question}</p>
            <div className="reply">
              {replyText(m.reply) && <p dir="auto">{replyText(m.reply)}</p>}
              {m.reply?.found && <Source source={m.reply.source} t={t} />}
            </div>
          </article>
        ))}
      </div>

      {/* Question box */}
      <div className="composer">
        {chat.length === 0 && (
          <div className="chips">
            {text.examples.map((example) => <button type="button" className="chip" key={example} onClick={() => send(example)}>{example}</button>)}
          </div>
        )}
        <form onSubmit={(e) => { e.preventDefault(); send(question); }}>
          <input dir="auto" aria-label={text.label} placeholder={text.placeholder} value={question} onChange={(e) => setQuestion(e.target.value)} />
          <button type="submit" className="btn primary">{text.send}</button>
        </form>
      </div>
    </div>
  );
}

export default Ask;
