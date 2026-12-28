import { useEffect, useState } from "react";
import { apiFetch } from "./api";
import AuthDialog from "./AuthDialog";
import PlatformDashboard from "./PlatformDashboard";
import SchoolAdminDashboard from "./SchoolAdminDashboard";
import TeacherDashboard from "./TeacherDashboard";
import StudentDashboard from "./StudentDashboard";
import ParentDashboard from "./ParentDashboard";
import PasswordRecoveryDialog from "./PasswordRecoveryDialog";
import EmailVerificationPage from "./EmailVerificationPage";
import ContentManagerDashboard from "./ContentManagerDashboard";
import FinanceOfficerDashboard from "./FinanceOfficerDashboard";
import { ArrowRight, BookOpen, BrainCircuit, ClipboardCheck, GraduationCap, Menu, PlayCircle, School, Sparkles, Users } from "lucide-react";

const resources = [
  { icon: BookOpen, title: "Digital Textbooks", text: "Structured learning materials organised by curriculum, form and subject." },
  { icon: ClipboardCheck, title: "Past & Practice Papers", text: "Build examination confidence with practice resources and worked guidance." },
  { icon: PlayCircle, title: "Tutorial Videos", text: "Learn challenging concepts through focused lessons and demonstrations." },
  { icon: BrainCircuit, title: "AI Learning Tutor", text: "Ask questions, explore explanations and get guided revision support." },
  { icon: Sparkles, title: "Interactive Quizzes", text: "Practise topics, receive feedback and track your understanding." },
  { icon: Users, title: "Progress & Support", text: "Bring learners, teachers, schools and parents into one learning journey." },
];

const subjects = ["Mathematics", "English Language", "Combined Science", "Biology", "Chemistry", "Physics", "Commerce", "Geography", "History", "Computer Science", "Agriculture", "Heritage Studies"];

function App() {
  const [authMode, setAuthMode] = useState<"login" | "register" | "recover" | "reset" | null>(null);
  const [resetUid, setResetUid] = useState("");
  const [resetToken, setResetToken] = useState("");
  const [verificationToken, setVerificationToken] = useState("");
  const [storedUser, setStoredUser] = useState<any>(null);
  const [sessionLoading, setSessionLoading] = useState(true);
  useEffect(() => {
    let active = true;
    apiFetch("/auth/me/").then(async response => {
      if (response.ok) {
        const user = await response.json();
        if (active) setStoredUser(user);
      }
    }).catch(() => {
      if (active) setStoredUser(null);
    }).finally(() => {
      if (active) setSessionLoading(false);
    });
    return () => { active = false; };
  }, []);
  useEffect(() => {
    const params = new URLSearchParams(window.location.hash.replace(/^#/, ""));
    if (params.get("email_verify") === "1") {
      setVerificationToken(params.get("token") || "");
      window.history.replaceState({}, document.title, window.location.pathname);
    }
    if (params.get("password_reset") === "1") {
      setResetUid(params.get("uid") || "");
      setResetToken(params.get("token") || "");
      setAuthMode("reset");
      window.history.replaceState({}, document.title, window.location.pathname);
    }
  }, []);
  const isPlatformAdmin = storedUser && (storedUser.role === "super_admin" || storedUser.is_superuser);
  const isSchoolAdmin = storedUser && storedUser.role === "school_admin";
  const isTeacher = storedUser && storedUser.role === "teacher";
  const isStudent = storedUser && storedUser.role === "student";
  const isParent = storedUser && storedUser.role === "parent";
  const isContentManager = storedUser && storedUser.role === "content_manager";
  const isFinanceOfficer = storedUser && storedUser.role === "finance_officer";
  const logout = async () => {
    try { await apiFetch("/auth/logout/", { method: "POST" }); }
    finally { setStoredUser(null); }
  };
  if (verificationToken) return <EmailVerificationPage token={verificationToken} onBackToLogin={() => { setVerificationToken(""); setAuthMode("login"); }} />;
  if (sessionLoading) return <div className="site-shell" aria-live="polite">Loading your secure ZIM EDU session…</div>;
  if (authMode === "recover" || authMode === "reset") return <PasswordRecoveryDialog mode={authMode === "recover" ? "request" : "reset"} uid={resetUid} token={resetToken} onClose={() => setAuthMode(null)} onBackToLogin={() => setAuthMode("login")} />;
  if (isPlatformAdmin) return <PlatformDashboard user={storedUser} onLogout={logout} />;
  if (isSchoolAdmin) return <SchoolAdminDashboard user={storedUser} onLogout={logout} />;
  if (isTeacher) return <TeacherDashboard user={storedUser} onLogout={logout} />;
  if (isStudent) return <StudentDashboard user={storedUser} onLogout={logout} />;
  if (isParent) return <ParentDashboard user={storedUser} onLogout={logout} />;
  if (isContentManager) return <ContentManagerDashboard user={storedUser} onLogout={logout} />;
  if (isFinanceOfficer) return <FinanceOfficerDashboard user={storedUser} onLogout={logout} />;
  return (
    <div className="site-shell">
      <header className="topbar">
        <a className="brand" href="#" aria-label="ZIM EDU home"><span className="brand-mark">Z</span><span>ZIM <b>EDU</b><small>LEARNING WITHOUT LIMITS</small></span></a>
        <nav className="desktop-nav"><a href="#resources">Resources</a><a href="#curriculum">Curriculum</a><a href="#schools">For schools</a><a href="#about">About</a></nav>
        <div className="nav-actions"><button className="login-link" type="button" onClick={() => setAuthMode("login")}>Log in</button><button className="button button-small" type="button" onClick={() => setAuthMode("register")}>Get started <ArrowRight size={16}/></button></div>
        <button className="mobile-menu" aria-label="Open menu"><Menu/></button>
      </header>

      <main>
        <section className="hero">
          <div className="hero-copy">
            <span className="eyebrow"><span className="eyebrow-dot"/> BUILT FOR ZIMBABWEAN LEARNERS</span>
            <h1>Make every learning moment <em>count.</em></h1>
            <p className="hero-lead">One connected learning platform for students, teachers and schools. Explore curriculum-aligned resources, practise with purpose and grow with confidence.</p>
            <div className="hero-actions"><a className="button" href="#get-started">Explore learning <ArrowRight size={18}/></a><a className="text-link" href="#resources">Discover resources</a></div>
            <div className="hero-proof"><span><GraduationCap size={18}/> ZIMSEC & Cambridge pathways</span><span><School size={18}/> Learning built around schools</span></div>
          </div>
          <div className="hero-art" aria-label="Digital learning illustration">
            <div className="art-orbit orbit-one"/><div className="art-orbit orbit-two"/>
            <div className="learning-card card-top"><span className="mini-icon"><BookOpen size={18}/></span><span><b>Learn at your pace</b><small>Resources in one place</small></span></div>
            <div className="device">
              <div className="device-top"><span/><span/><span/></div>
              <div className="device-content"><div className="device-brand">ZIM <b>EDU</b></div><div className="device-line wide"/><div className="device-line"/><div className="device-grid"><span/><span/><span/></div><div className="device-progress"><i/></div><small>Your learning journey</small></div>
            </div>
            <div className="learning-card card-bottom"><span className="mini-icon gold"><BrainCircuit size={18}/></span><span><b>AI-powered guidance</b><small>Understand, practise, improve</small></span></div>
            <div className="art-caption">LEARN <i/> PRACTISE <i/> EXCEL</div>
          </div>
        </section>

        <section className="trust-strip"><span>SUPPORTING YOUR LEARNING JOURNEY</span><b>ZIMSEC</b><b>CAMBRIDGE</b><b>PRIMARY & SECONDARY</b><b>A LEVEL</b></section>

        <section className="section" id="resources">
          <div className="section-heading"><div><span className="eyebrow">THE LEARNING TOOLKIT</span><h2>Everything you need to <em>move forward.</em></h2></div><p>Practical tools that make learning clearer, revision smarter and academic progress easier to follow.</p></div>
          <div className="resource-grid">{resources.map(({icon: Icon, title, text}) => <article className="resource-card" key={title}><span className="resource-icon"><Icon size={22}/></span><h3>{title}</h3><p>{text}</p><a href="#get-started">Explore <ArrowRight size={15}/></a></article>)}</div>
        </section>

        <section className="curriculum-section" id="curriculum"><div><span className="eyebrow light">LEARNING THAT FITS YOUR PATH</span><h2>Relevant subjects.<br/><em>Clear direction.</em></h2><p>Build a learning programme around the curriculum and subjects that matter to you.</p><a className="button button-light" href="#get-started">Explore curriculum <ArrowRight size={17}/></a></div><div className="subject-panel"><div className="subject-panel-head"><b>SUBJECTS ON OFFER</b><span>CURRICULUM-ALIGNED</span></div><div className="subject-list">{subjects.map((subject, index)=><span key={subject}><i>{String(index+1).padStart(2,"0")}</i>{subject}<ArrowRight size={14}/></span>)}</div></div></section>

        <section className="schools-section" id="schools"><div className="school-icon"><School size={30}/></div><div><span className="eyebrow">FOR EDUCATIONAL INSTITUTIONS</span><h2>Stronger schools start with <em>connected learning.</em></h2><p>Give your school a shared digital learning space for resources, teaching support and learner progress.</p></div><button className="button button-outline" type="button" onClick={() => setAuthMode("register")}>Partner with ZIM EDU <ArrowRight size={17}/></button></section>

        <section className="cta-section" id="get-started"><span className="eyebrow light">YOUR NEXT CHAPTER STARTS HERE</span><h2>Ready to learn with <em>purpose?</em></h2><p>Join a learning experience designed to help Zimbabwean learners move forward.</p><button className="button button-light" type="button" onClick={() => setAuthMode("register")}>Register your school <ArrowRight size={17}/></button><small>School registrations are reviewed by the ZIM EDU platform team.</small></section>
      </main>
      {(authMode === "login" || authMode === "register") && <AuthDialog mode={authMode} onClose={() => setAuthMode(null)} onModeChange={setAuthMode} onAuthenticated={setStoredUser} onForgotPassword={() => setAuthMode("recover")}/>}

      <footer id="about"><a className="brand footer-brand" href="#"><span className="brand-mark">Z</span><span>ZIM <b>EDU</b><small>DIGITAL LEARNING FOR ACADEMIC EXCELLENCE</small></span></a><p>Built to support better learning journeys across Zimbabwe.</p><span className="copyright">© {new Date().getFullYear()} ZIM EDU. Platform under development.</span></footer>
    </div>
  );
}

export default App;
