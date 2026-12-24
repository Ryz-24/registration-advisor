// Shows where a reason came from. A guide source also has the exact quote.
function Source({ source, t }) {
  if (!source) return null;

  if (source.type === "guide") {
    return (
      <div className="rule">
        {source.quote && <p lang="ar" dir="rtl">«{source.quote}»</p>}
        <span className="small">{t.source.guide}{t.comma}{t.source.article} {source.article}{t.comma}{t.source.page} {source.page}</span>
      </div>
    );
  }

  return (
    <span className="small">
      {t.source[source.type] ?? source.type}
      {source.row ? `${t.comma}${t.source.row} ${source.row}` : ""}
    </span>
  );
}

export default Source;
