import { useEffect, useState } from "react";
import { GraduationCap, LockKeyhole, UserRound, Eye, EyeOff, Menu, X } from "lucide-react";
import "./App.css";
import Home from "./pages/Home";
import Ask from "./pages/Ask";
import Plan from "./pages/Plan";
import Table from "./pages/Table";
import Admin from "./pages/Admin";
import Reviews from "./pages/Reviews";
import "./pages/Pages.css";
import { getMe, getPlan, login, logout, register } from "./api";
import ErrorBox from "./components/ErrorBox";
import Sidebar from "./components/Sidebar";
import en from "./translations/en";
import ar from "./translations/ar";

// Asks the browser to save the username AND the password. A page that logs in
// without reloading has to say so itself. Chrome and Edge only; others ignore it.
function offerToSave(username, password) {
  if (!window.PasswordCredential) return;
  try {
    navigator.credentials.store(new window.PasswordCredential({ id: username, password })).catch(() => {});
  } catch {
    // Saving is only a help: a problem here must never stop the login
  }
}

function App() {

  const [user, setUser] = useState(undefined); // undefined = checking, null = not logged in
  const [plan, setPlan] = useState(null);
  const [planReady, setPlanReady] = useState(false);
  const [isNew, setIsNew] = useState(false); // true = "create account" form
  const [form, setForm] = useState({ username: "", name: "", password: "" });
  const [error, setError] = useState(null);
  const [activePage, setActivePage] = useState("home");
  const [showPassword, setShowPassword] = useState(false);
  const [language, setLanguage] = useState("en");
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const isArabic = language === "ar";
  const t = isArabic ? ar : en;

  const isStudent = user?.role === "student";

  // Is someone already logged in? The cookie is sent by the browser.
  useEffect(() => {
    getMe().then(setUser, (e) => {
      setUser(null);
      if (e.code === "SERVER_OFF") setError(e);
    });
  }, []);

  // A student's plan is used by Home, Plan and Table
  useEffect(() => {
    if (!isStudent) return;
    getPlan()
      .then(setPlan, (e) => { if (e.code !== "NO_PLAN") setError(e); })
      .finally(() => setPlanReady(true));
  }, [isStudent]);

  function handleChange(e) {
    const { name, value } = e.target;
    setForm((old) => ({ ...old, [name]: value }));
  }

  async function handleLogin(e) {
    e.preventDefault();
    setError(null);
    try {
      const username = form.username.trim();
      setUser(isNew ? await register(username, form.name.trim(), form.password) : await login(username, form.password));
      offerToSave(username, form.password);
      setForm({ username: "", name: "", password: "" });
    } catch (loginError) {
      setError(loginError);
    }
  }

  async function handleLogout() {
    setError(null);
    try {
      await logout();
    } catch (logoutError) {
      if (logoutError.code !== "LOGIN_NEEDED") {
        setError(logoutError);
        return;
      }
    }
    setUser(null);
    setPlan(null);
    setPlanReady(false);
    setIsNew(false);
    setActivePage("home");
    setSidebarOpen(false);
  }

  function goTo(page) {
    setActivePage(page);
    window.scrollTo(0, 0);
  }

  if (user === undefined) return null;

  return (
    <div className="app" dir={isArabic ? "rtl" : "ltr"}>

      {/* Language switcher */}
      {!user && (
        <div className="language-switcher">
          <button
            className={language === "en" ? "selected" : ""}
            onClick={() => setLanguage("en")}
          >
            EN
          </button>
          <button
            className={language === "ar" ? "selected" : ""}
            onClick={() => setLanguage("ar")}
          >
            عربي
          </button>
        </div>
      )}

      {!user ? (
        /* Login page */
        <main className="login-page">
          <section className="login-card">

            <div className="login-brand">
              <div className="brand-icon">
                <GraduationCap size={38} />
              </div>
              <h1>RA</h1>
              <p>{t.title}</p>
            </div>

            <div className="login-form-section">
              <h2>{isNew ? t.loginPage.newTitle : t.login}</h2>
              <p className="login-description">{t.description}</p>

              <form onSubmit={handleLogin}>
                {isNew && (
                  <>
                    <label htmlFor="name">{t.loginPage.name}</label>
                    <div className="input-group">
                      <UserRound size={19} />
                      <input id="name" name="name" type="text" autoComplete="name" value={form.name} onChange={handleChange} required />
                    </div>
                  </>
                )}

                <label htmlFor="username">{t.universityId}</label>
                <div className="input-group">
                  <UserRound size={19} />
                  <input
                    id="username"
                    name="username"
                    type="text"
                    autoComplete="username"
                    value={form.username}
                    onChange={handleChange}
                    dir={isArabic ? "rtl" : "ltr"}
                    placeholder={t.idPlaceholder}
                    required
                  />
                </div>

                <label htmlFor="password">{t.password}</label>
                <div className="input-group">
                  <LockKeyhole size={19} />
                  <input
                    id="password"
                    name="password"
                    type={showPassword ? "text" : "password"}
                    autoComplete={isNew ? "new-password" : "current-password"}
                    minLength={isNew ? 8 : undefined}
                    value={form.password}
                    onChange={handleChange}
                    dir="ltr"
                    lang="en"
                    placeholder={t.passwordPlaceholder}
                    required
                  />
                  <button
                    type="button"
                    className="password-toggle"
                    onClick={() => setShowPassword(!showPassword)}
                  >
                    {showPassword ? <EyeOff size={19} /> : <Eye size={19} />}
                  </button>
                </div>

                <ErrorBox error={error} t={t} />

                <button type="submit" className="login-button">
                  {isNew ? t.loginPage.create : t.button}
                </button>
                <button type="button" className="switch-form" onClick={() => { setIsNew(!isNew); setError(null); }}>
                  {isNew ? t.loginPage.haveAccount : t.loginPage.noAccount}
                </button>
              </form>
            </div>

            <div className="login-footer">
              {t.subtitle}
            </div>

          </section>
        </main>
      ) : (
        /* Main application */

        <div className="dashboard">

          <header className="top-header">

            <div className="header-left">
              {isStudent && (
                <button
                  type="button"
                  className="menu-button"
                  aria-label={t.menu}
                  aria-expanded={sidebarOpen}
                  onClick={() => setSidebarOpen(!sidebarOpen)}
                >
                  {sidebarOpen ? <X size={25} /> : <Menu size={25} />}
                </button>
              )}

              <div className="dashboard-brand">
                <GraduationCap size={30} />
                <h1>RA</h1>
              </div>
            </div>

            <div className="header-actions">
              <button onClick={() => setLanguage(isArabic ? "en" : "ar")}>
                {isArabic ? "EN" : "عربي"}
              </button>
              <button onClick={handleLogout}>
                {t.logout}
              </button>
            </div>

          </header>

          {/* Sidebar and page content */}
          <div className="dashboard-layout">

            {isStudent && (
              <Sidebar
                activePage={activePage}
                setActivePage={setActivePage}
                isOpen={sidebarOpen}
                setIsOpen={setSidebarOpen}
                t={t}
              />
            )}

            <main className="dashboard-content">
              <ErrorBox error={error} t={t} />

              {user.role === "admin" && <Admin t={t} />}
              {user.role === "advisor" && <Reviews t={t} language={language} />}

              {/* All student pages stay loaded and only one is visible, so chat and wishes are not lost when switching */}
              {isStudent && planReady && (
                <>
                  <div hidden={activePage !== "home"}><Home t={t} language={language} plan={plan} active={activePage === "home"} goToPlan={() => goTo("plan")} goToTable={() => goTo("table")} /></div>
                  <div hidden={activePage !== "ask"}><Ask t={t} /></div>
                  <div hidden={activePage !== "plan"}><Plan t={t} language={language} plan={plan} setPlan={setPlan} goToTable={() => goTo("table")} /></div>
                  <div hidden={activePage !== "table"}>
                    {plan?.confirmed ? (
                      <Table t={t} language={language} />
                    ) : (
                      <div className="sra stack">
                        <h2>{t.tablePage.planFirst}</h2>
                        <div><button type="button" className="btn primary" onClick={() => goTo("plan")}>{t.plan}</button></div>
                      </div>
                    )}
                  </div>
                </>
              )}
            </main>

          </div>

        </div>

      )}
    </div>
  );
}

export default App;