import { LogOut, ShieldCheck } from "lucide-react";
import MfaSettings from "./MfaSettings";
import SchoolCashbookPanel from "./SchoolCashbookPanel";
import FeeManagementPanel from "./FeeManagementPanel";

type User={username:string;first_name?:string;school_name?:string;role:string};
export default function FinanceOfficerDashboard({user,onLogout}:{user:User;onLogout:()=>void}){
 return <div className="admin-shell"><aside className="admin-sidebar"><a className="brand" href="#"><span className="brand-mark">Z</span><span>ZIM <b>EDU</b><small>SCHOOL FINANCE</small></span></a><div className="admin-nav-label">WORKSPACE</div><a className="admin-nav active">School cashbook</a><div className="admin-sidebar-bottom"><div className="admin-avatar">{(user.first_name||user.username).slice(0,1).toUpperCase()}</div><div><b>{user.first_name||user.username}</b><small>Finance officer</small></div><button title="Sign out" onClick={onLogout}><LogOut size={17}/></button></div></aside><main className="admin-main"><MfaSettings/><header className="admin-topbar"><div><span className="eyebrow">ZIM EDU / SCHOOL FINANCE</span><h1>{user.school_name||"School workspace"}</h1></div><span className="admin-secure"><ShieldCheck size={15}/> Finance access</span></header><section className="admin-welcome"><div><span className="eyebrow light">FINANCE WORKSPACE</span><h2>Welcome, {user.first_name||"Finance Officer"}.</h2><p>Record and review your school's income and operating expenses.</p></div></section><FeeManagementPanel role="finance_officer"/><SchoolCashbookPanel/><footer className="admin-footer">ZIM EDU School Finance <span>Financial access is restricted to your institution.</span></footer></main></div>;
}
