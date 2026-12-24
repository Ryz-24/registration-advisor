import { courseName } from "../helpers";

const TONES = ["red", "black", "grey", "pink", "wine", "silver"];

// "11:30" -> 690 minutes
function minutes(time) {
  const [h, m] = time.split(":").map(Number);
  return h * 60 + m;
}

function isLab(section) {
  return /^lab\b/i.test(section.name_en ?? "") || (section.name ?? "").startsWith("مختبر");
}

// Each course gets a colour. A lab gets the colour of its course, as an outline.
export function getTones(sections) {
  const tones = {};
  const main = sections.filter((s) => !isLab(s));
  main.forEach((s, i) => { tones[s.course] = TONES[i % TONES.length]; });
  sections.filter(isLab).forEach((lab, i) => {
    const partner = main.find((s) => s.name_en && lab.name_en === `Lab ${s.name_en}`);
    tones[lab.course] = `${partner ? tones[partner.course] : TONES[(main.length + i) % TONES.length]} lab`;
  });
  return tones;
}

function Week({ sections, t, language }) {
  const tones = getTones(sections);
  const all = sections.flatMap((s) => s.meetings);
  const first = Math.min(9, ...all.map((m) => Math.floor(minutes(m.start) / 60)));
  const last = Math.max(16, ...all.map((m) => Math.ceil(minutes(m.end) / 60)));
  const hours = Array.from({ length: last - first + 1 }, (_, i) => first + i);
  const total = (last - first) * 60;
  const days = ["SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"].filter((d, i) => i < 5 || all.some((m) => m.day === d));
  const height = (last - first) * 77;
  const noTime = sections.filter((s) => s.meetings.length === 0);

  return (
    <div className="week-scroll" tabIndex={0} role="region" aria-label={t.tablePage.week}>
      <div className="week" style={{ gridTemplateColumns: `44px repeat(${days.length}, minmax(0, 1fr))` }}>

        <div className="hours" style={{ height }}>
          {hours.map((h) => <span key={h} style={{ top: (h - first) * 77 }}>{h}:00</span>)}
        </div>

        {days.map((day) => (
          <div className="day" key={day}>
            <h3>{t.days[day]}</h3>
            <div className="slots" style={{ height }}>
              {hours.slice(1, -1).map((h) => <i key={h} style={{ top: (h - first) * 77 }} />)}

              {sections.flatMap((s) => s.meetings.filter((m) => m.day === day).map((m) => (
                <div
                  key={s.course + m.start}
                  className={`block ${tones[s.course]}`}
                  style={{
                    top: `${((minutes(m.start) - first * 60) / total) * 100}%`,
                    height: `calc(${((minutes(m.end) - minutes(m.start)) / total) * 100}% - 3px)`,
                  }}
                >
                  <strong>{courseName(s, language)}</strong>
                  <span><bdi dir="ltr">{m.start} – {m.end}</bdi></span>
                  <span>{t.tablePage.section} {s.section}</span>
                </div>
              )))}
            </div>
          </div>
        ))}
      </div>

      {noTime.length > 0 && (
        <p className="no-time">{t.tablePage.noTime}: {noTime.map((s) => courseName(s, language)).join(t.comma)}</p>
      )}
    </div>
  );
}

export default Week;
