// Small functions that turn server data into sentences.

export function courseName(course, language) {
  return (language === "en" && course.name_en) || course.name || course.code || course.course;
}

// { "151002240": course, ... } so a code can be shown as a name
export function makeNames(courses) {
  return Object.fromEntries(courses.map((c) => [c.code, c]));
}

export function errorText(error, t) {
  return t.errors[error.code] ?? `${t.errors.OTHER} (${error.code ?? error.message})`;
}

// "You have not passed the prerequisite: Physics 1 (W)"
export function reasonText(reason, names, t, language) {
  const params = reason.params ?? {};
  const codes = Object.values(params).flat().filter((v) => names[v] || /^\d{9,10}$/.test(v));
  const details = codes.map((code) => (names[code] ? courseName(names[code], language) : code)).join(t.comma);
  // The invisible marks keep C+ from turning into +C in Arabic
  const grade = params.grade ? ` (\u200E${params.grade}\u200E)` : "";
  const sentence = t.reasons[reason.code] ?? reason.code;
  return details ? `${sentence}: ${details}${grade}` : sentence + grade;
}

// "Approved" and "rejected" are only for schedules above 18 hours.
// For the others the advisor gives an opinion: "looks good" or "needs changes".
export function reviewStatus(status, needsApproval, t) {
  return (needsApproval ? t.tablePage.reviewStatus : t.tablePage.adviceStatus)[status];
}

export function wishText(wish, names, t, language) {
  const name = names[wish.course] ? courseName(names[wish.course], language) : wish.course;
  return (t.wishes[wish.type] ?? wish.type)
    .replace("{value}", wish.value)
    .replace("{from}", wish.from)
    .replace("{to}", wish.to)
    .replace("{time}", wish.time)
    .replace("{day}", t.days[wish.day])
    .replace("{course}", name);
}
