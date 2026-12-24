// Every call to the server. Addresses and shapes: PLAN.md, section 6.
// When something fails, these throw an Error with: error.code, error.params, error.rows

async function call(method, path, body) {
  const options = { method };
  if (body instanceof FormData) {
    options.body = body;
  } else if (body) {
    options.headers = { "Content-Type": "application/json" };
    options.body = JSON.stringify(body);
  }

  let response;
  try {
    response = await fetch(`/api${path}`, options);
  } catch {
    throw makeError("SERVER_OFF");
  }

  const data = await response.json().catch(() => null);
  if (response.ok && data !== null) return data;
  if (data?.error) throw makeError(data.error, data);
  if (response.status === 404 || response.status === 405) throw makeError("NOT_READY");
  if (response.status === 422) throw makeError("BAD_REQUEST");
  throw makeError("SERVER_OFF");
}

function makeError(code, data = {}) {
  const error = new Error(code);
  error.code = code;
  error.params = data.params ?? {};
  error.rows = data.rows ?? [];
  return error;
}

function fileForm(file) {
  const form = new FormData();
  form.append("file", file);
  return form;
}

// Account
export const register = (username, name, password) => call("POST", "/auth/register", { username, name, password });
export const login = (username, password) => call("POST", "/auth/login", { username, password });
export const logout = () => call("POST", "/auth/logout");
export const getMe = () => call("GET", "/auth/me");

// Plan
export const getPlan = () => call("GET", "/plan");
export const uploadPlan = (file) => call("POST", "/plan/upload", fileForm(file));
export const answerQuestion = (question_id, value) => call("POST", "/plan/answer", { question_id, value });
export const editPlan = (change) => call("POST", "/plan/edit", change);
export const confirmPlan = () => call("POST", "/plan/confirm");
export const deletePlan = () => call("DELETE", "/plan");

// Courses and schedules
export const getEligibility = () => call("GET", "/courses/eligibility");
export const understand = (text) => call("POST", "/schedule/understand", { text });
export const buildSchedules = (conditions, preferences, page) => call("POST", "/schedule/build", { conditions, preferences, page });
export const getSchedules = () => call("GET", "/schedule");
export const getSchedule = (id) => call("GET", `/schedule/${id}`);
export const confirmSchedule = (id) => call("POST", `/schedule/${id}/confirm`);
export const sendFeedback = (id, reasons, text) => call("POST", `/schedule/${id}/feedback`, { reasons, text });
export const askAdvisor = (id, message, share_plan) => call("POST", `/schedule/${id}/review`, { message, share_plan });

// Ask the guide
export const askGuide = (text) => call("POST", "/ask", { text });

// Admin and advisor
export const getAdminStatus = () => call("GET", "/admin/status");
export const uploadData = (kind, file) => call("POST", `/admin/upload/${kind}`, fileForm(file));
export const getReviews = () => call("GET", "/reviews");
export const decideReview = (id, decision, note) => call("POST", `/reviews/${id}/decision`, { decision, note });
