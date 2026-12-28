import { useEffect, useState } from "react";
import { Bell, Check, RefreshCw } from "lucide-react";
import { apiFetch, readApiError } from "./api";

type Notice = {
  id: number; event_type: string; title: string; message: string;
  created_at: string; read_at: string | null; email_status: string;
  plan_name: string; ends_at: string | null;
};

export default function BillingNotifications() {
  const [items, setItems] = useState<Notice[]>([]);
  const [unread, setUnread] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState<number | null>(null);

  async function load() {
    setLoading(true); setError("");
    try {
      const response = await apiFetch("/schools/billing/notifications/");
      if (!response.ok) throw new Error(await readApiError(response, "Unable to load subscription notifications."));
      const data = await response.json();
      setItems(Array.isArray(data.notifications) ? data.notifications : []);
      setUnread(Number(data.unread_count || 0));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Unable to load notifications.");
    } finally { setLoading(false); }
  }

  useEffect(() => { void load(); }, []);

  async function markRead(id: number) {
    setBusy(id); setError("");
    try {
      const response = await apiFetch(`/schools/billing/notifications/${id}/read/`, { method: "POST" });
      if (!response.ok) throw new Error(await readApiError(response, "Unable to update this notification."));
      setItems(current => current.map(item => item.id === id ? { ...item, read_at: new Date().toISOString() } : item));
      setUnread(current => Math.max(0, current - 1));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Unable to update notifications.");
    } finally { setBusy(null); }
  }

  return <section className="admin-panel billing-notifications">
    <div className="panel-heading">
      <div><span className="eyebrow">SUBSCRIPTION / REMINDERS</span><h2><Bell size={19}/> Notifications {unread > 0 && <span className="notification-count">{unread}</span>}</h2>
        <p>Renewal and expiry reminders for your school's subscription.</p></div>
      <button className="admin-refresh" onClick={() => void load()} disabled={loading}><RefreshCw size={15}/> Refresh</button>
    </div>
    {error && <div className="admin-error" role="alert">{error}</div>}
    {loading ? <p className="table-empty">Loading notifications…</p> : items.length === 0 ? <p className="table-empty">You have no subscription notifications.</p> :
      <div className="notification-list">{items.map(item => <article className={"notification-item " + (item.read_at ? "is-read" : "is-unread")} key={item.id}>
        <div className="notification-copy"><div className="notification-title">{item.title}<span className="notification-date">{new Date(item.created_at).toLocaleDateString()}</span></div>
          <p>{item.message}</p><small>Plan: {item.plan_name} · Email: {item.email_status.replace("_", " ")}</small></div>
        {!item.read_at && <button className="approve notification-read" disabled={busy === item.id} onClick={() => void markRead(item.id)}><Check size={14}/> {busy === item.id ? "Saving…" : "Mark read"}</button>}
      </article>)}</div>}
  </section>;
}
