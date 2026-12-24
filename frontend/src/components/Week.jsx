// The grid shows 9:00 to 16:00. All times are minutes after midnight (9:30 = 570).
const FIRST = 9 * 60;
const LAST = 16 * 60;
const HOURS = [9, 10, 11, 12, 13, 14, 15, 16];

function clock(minutes) {
  return `${Math.floor(minutes / 60)}:${String(minutes % 60).padStart(2, "0")}`;
}

function percent(minutes) {
  return (minutes / (LAST - FIRST)) * 100;
}

function Week({ t, language, sections }) {
  const text = t.tablePage;

  return (
    <div className="week-scroll" tabIndex={0} role="region" aria-label={text.week}>
      <div className="week">

        <div className="hours">
          {HOURS.map((h) => <span key={h} style={{ top: `${percent(h * 60 - FIRST)}%` }}>{h}:00</span>)}
        </div>

        {text.days.map((dayName, day) => (
          <div className="day" key={day}>
            <h3>{dayName}</h3>
            <div className="slots">
              {HOURS.slice(1, -1).map((h) => <i key={h} style={{ top: `${percent(h * 60 - FIRST)}%` }} />)}

              {sections.filter((s) => s.days.includes(day)).map((s) => (
                <div
                  key={s.name.en}
                  className={`block ${s.tone} ${s.lab ? "lab" : ""}`}
                  style={{ top: `${percent(s.start - FIRST)}%`, height: `calc(${percent(s.end - s.start)}% - 3px)` }}
                >
                  <strong>{s.name[language]}</strong>
                  <span><bdi dir="ltr">{clock(s.start)} – {clock(s.end)}</bdi></span>
                  <span>{text.section} {s.section}</span>
                </div>
              ))}
            </div>
          </div>
        ))}

      </div>
    </div>
  );
}

export default Week;
