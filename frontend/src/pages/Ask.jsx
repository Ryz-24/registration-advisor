import { useState } from "react";
import { askGuide } from "../api";
import { answers as examples } from "../sampleData";

function Ask({ t, language }) {
  const text = t.askPage;
  const [question, setQuestion] = useState("");
  const [chat, setChat] = useState(examples.slice(0, 1));

  async function send(value) {
    if (!value.trim()) return;
    setQuestion("");
    const reply = await askGuide(value.trim());
    setChat((old) => [...old, reply]);
  }

  // Example questions that were not asked yet
  const suggestions = examples.filter((e) => !chat.some((c) => c.question === e.question));

  return (
    <div className="sra chat">
      <h2>{text.title}</h2>

      {/* Messages */}
      <div className="messages" aria-live="polite">
        {chat.map((message, i) => (
          <article key={i}>
            <p className="mine" dir="auto">{message.question}</p>
            <div className="reply">
              <p>{message.answer[language]}</p>
              {message.quote && (
                <div className="rule">
                  <p lang="ar" dir="rtl">{message.quote}</p>
                  <span className="small">{message.source[language]}</span>
                </div>
              )}
            </div>
          </article>
        ))}
      </div>

      {/* Question box */}
      <div className="composer">
        <div className="chips">
          {suggestions.map((e) => (
            <button type="button" className="chip" key={e.question} dir="auto" onClick={() => send(e.question)}>
              {e.question}
            </button>
          ))}
        </div>
        <form onSubmit={(e) => { e.preventDefault(); send(question); }}>
          <input
            dir="auto"
            aria-label={text.label}
            placeholder={text.placeholder}
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
          />
          <button type="submit" className="btn primary">{text.send}</button>
        </form>
      </div>
    </div>
  );
}

export default Ask;
