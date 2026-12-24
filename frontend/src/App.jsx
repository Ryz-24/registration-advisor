import { useState } from "react";
import { GraduationCap, LockKeyhole, UserRound, Eye, EyeOff, Menu, X } from "lucide-react";
import "./App.css";
import Home from "./pages/Home";
import Ask from "./pages/Ask";
import Plan from "./pages/Plan";
import Table from "./pages/Table";
import "./pages/Pages.css";
import Sidebar from "./components/Sidebar";
import en from "./translations/en";
import ar from "./translations/ar";

function App() {

  const [isLoggedIn, setIsLoggedIn] = useState(false);
  const [activePage, setActivePage] = useState("home");
  const [showPassword, setShowPassword] = useState(false);
  const [language, setLanguage] = useState("en");
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const isArabic = language === "ar";
  const t = isArabic ? ar : en;

  function handleLogin(e) {
    e.preventDefault();
    setIsLoggedIn(true);
  }

  return (
    <div className="app" dir={isArabic ? "rtl" : "ltr"}>

      {/* Language switcher */}
      {!isLoggedIn && (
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

      {!isLoggedIn ? (
        /* Login page */
        <main className="login-page">
          <section className="login-card">

            <div className="login-brand">
              <div className="brand-icon">
                <GraduationCap size={38} />
              </div>
              <h1>SRA.</h1>
              <p>{t.title}</p>
            </div>

            <div className="login-form-section">
              <h2>{t.login}</h2>
              <p className="login-description">{t.description}</p>

              <form onSubmit={handleLogin}>
                <label>{t.universityId}</label>
                <div className="input-group">
                  <UserRound size={19} />
                  <input
                    type="text"
                    dir={isArabic ? "rtl" : "ltr"}
                    placeholder={t.idPlaceholder}
                    required
                  />
                </div>

                <label>{t.password}</label>
                <div className="input-group">
                  <LockKeyhole size={19} />
                  <input
                    type={showPassword ? "text" : "password"}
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

                <button type="submit" className="login-button">
                  {t.button}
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
              <button
                className="menu-button"
                onClick={() => setSidebarOpen(!sidebarOpen)}
              >
                {sidebarOpen ? <X size={25} /> : <Menu size={25} />}
              </button>

              <div className="dashboard-brand">
                <GraduationCap size={30} />
                <h1>SRA.</h1>
              </div>
            </div>

            <div className="header-actions">
              <button onClick={() => setLanguage(isArabic ? "en" : "ar")}>
                {isArabic ? "EN" : "عربي"}
              </button>
              <button onClick={() => {
                setIsLoggedIn(false);
                setSidebarOpen(false);
              }}>
                {t.logout}
              </button>
            </div>

          </header>

          {/* Sidebar and page content */}
          <div className="dashboard-layout">

            <Sidebar
              activePage={activePage}
              setActivePage={setActivePage}
              isOpen={sidebarOpen}
              setIsOpen={setSidebarOpen}
              t={t}
            />

            <main className="dashboard-content">
              {/* All pages stay loaded and only one is visible, so answers and chat are not lost when switching */}
              <div hidden={activePage !== "home"}><Home t={t} /></div>
              <div hidden={activePage !== "ask"}><Ask t={t} language={language} /></div>
              <div hidden={activePage !== "plan"}><Plan t={t} language={language} goToTable={() => { setActivePage("table"); window.scrollTo(0, 0); }} /></div>
              <div hidden={activePage !== "table"}><Table t={t} language={language} /></div>
            </main>

          </div>

        </div>

      )}
    </div>
  );
}

export default App;
