import { useEffect, useState } from "react";
import { apiFetch, readApiError } from "./api";
import { BarChart3, CalendarClock, CircleDollarSign, RefreshCw } from "lucide-react";

type CurrencySummary = {
  currency: string; invoice_count: number; issued_total: string; paid_total: string;
  outstanding_total: string; overdue_count: number; received_total: string;
  pending_payment_total: string; rejected_payment_total: string; payment_count: number;
};
type Payment = {
  id: number; school_name: string; invoice_number: string; provider: string;
  provider_reference: string; amount: string; currency: string; status: string;
  submitted_at: string; verified_at: string | null; verified_by: string | null;
};
type OutstandingInvoice = {
  id: number; school_name: string; number: string; currency: string;
  total: string; due_at: string | null; overdue: boolean;
};
type Renewal = {
  id: number; school_name: string; plan_name: string; status: string;
  ends_at: string; days_remaining: number; expired: boolean; auto_renew: boolean;
};
const money = (amount: string, currency: string) =>
  new Intl.NumberFormat(undefined, { style: "currency", currency, minimumFractionDigits: 2 }).format(Number(amount));

export default function FinanceManagementPanel() {
  const [summaries, setSummaries] = useState<CurrencySummary[]>([]);
  const [payments, setPayments] = useState<Payment[]>([]);
  const [invoices, setInvoices] = useState<OutstandingInvoice[]>([]);
  const [renewals, setRenewals] = useState<Renewal[]>([]);
  const [days, setDays] = useState("30");
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function load() {
    setLoading(true); setError("");
    try {
      const params = new URLSearchParams();
      if (from) params.set("from", from);
      if (to) params.set("to", to);
      const [financeResponse, renewalResponse] = await Promise.all([
        apiFetch(`/schools/billing/reports/finance/${params.toString() ? `?${params.toString()}` : ""}`),
        apiFetch(`/schools/billing/subscriptions/renewal-watch/?days=${days}`),
      ]);
      if (!financeResponse.ok) throw new Error(await readApiError(financeResponse, "Unable to load finance report."));
      if (!renewalResponse.ok) throw new Error(await readApiError(renewalResponse, "Unable to load subscription renewals."));
      const [finance, renewalData] = await Promise.all([financeResponse.json(), renewalResponse.json()]);
      setSummaries(Array.isArray(finance.currency_summaries) ? finance.currency_summaries : []);
      setPayments(Array.isArray(finance.recent_payments) ? finance.recent_payments : []);
      setInvoices(Array.isArray(finance.outstanding_invoices) ? finance.outstanding_invoices : []);
      setRenewals(Array.isArray(renewalData.subscriptions) ? renewalData.subscriptions : []);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Unable to load finance management data.");
    } finally { setLoading(false); }
  }

  useEffect(() => { void load(); }, []);

  return <section className="admin-panel finance-management">
    <div className="panel-heading">
      <div><span className="eyebrow">FINANCE / REPORTING</span><h2>Financial overview & reconciliation</h2>
        <p>Read-only totals from issued invoices and recorded payment transactions, grouped by currency.</p></div>
      <button className="admin-refresh" onClick={() => void load()} disabled={loading}><RefreshCw size={15}/> Refresh</button>
    </div>
    <div className="finance-filters">
      <label>From <input type="date" value={from} onChange={e => setFrom(e.target.value)}/></label>
      <label>To <input type="date" value={to} onChange={e => setTo(e.target.value)}/></label>
      <button className="approve" onClick={() => void load()} disabled={loading}>Apply dates</button>
    </div>
    {error && <div className="admin-error" role="alert">{error}</div>}
    {loading && summaries.length === 0 ? <p className="table-empty">Loading finance report…</p> : <>
      <div className="finance-currency-grid">
        {summaries.map(row => <article className="finance-currency-card" key={row.currency}>
          <span className="eyebrow">{row.currency} LEDGER</span>
          <div><small>Invoiced / issued</small><strong>{money(row.issued_total, row.currency)}</strong></div>
          <div><small>Paid invoices</small><strong>{money(row.paid_total, row.currency)}</strong></div>
          <div><small>Outstanding</small><strong>{money(row.outstanding_total, row.currency)}</strong></div>
          <div><small>Verified receipts</small><strong>{money(row.received_total, row.currency)}</strong></div>
          <div><small>Pending references</small><strong>{money(row.pending_payment_total, row.currency)}</strong></div>
          <footer>{row.invoice_count} invoices · {row.overdue_count} overdue · {row.payment_count} payment records</footer>
        </article>)}
        {summaries.length === 0 && <p className="table-empty">No invoice or payment records match the selected period.</p>}
      </div>
      <div className="finance-subheading"><BarChart3 size={17}/><h3>Outstanding invoices</h3></div>
      <div className="school-table-wrap"><table className="school-table"><thead><tr><th>SCHOOL</th><th>INVOICE</th><th>AMOUNT</th><th>DUE DATE</th><th>STATUS</th></tr></thead>
        <tbody>{invoices.length === 0 ? <tr><td colSpan={5} className="table-empty">No outstanding invoices.</td></tr> : invoices.map(invoice =>
          <tr key={invoice.id}><td>{invoice.school_name}</td><td>{invoice.number}</td><td>{money(invoice.total, invoice.currency)}</td>
            <td>{invoice.due_at ? new Date(invoice.due_at).toLocaleDateString() : "Not set"}</td>
            <td><span className={"status-pill " + (invoice.overdue ? "suspended" : "pending")}>{invoice.overdue ? "Overdue" : "Outstanding"}</span></td></tr>)}</tbody>
      </table></div>
      <div className="finance-subheading"><CircleDollarSign size={17}/><h3>Recent payment activity</h3></div>
      <div className="school-table-wrap"><table className="school-table"><thead><tr><th>SCHOOL / INVOICE</th><th>REFERENCE</th><th>AMOUNT</th><th>STATUS</th><th>VERIFIED BY</th></tr></thead>
        <tbody>{payments.length === 0 ? <tr><td colSpan={5} className="table-empty">No payment activity in this period.</td></tr> : payments.map(payment =>
          <tr key={payment.id}><td><b>{payment.school_name}</b><small>{payment.invoice_number}</small></td><td>{payment.provider_reference}</td>
            <td>{money(payment.amount, payment.currency)}</td><td><span className={"status-pill " + (payment.status === "succeeded" ? "approved" : payment.status === "pending" ? "pending" : "rejected")}>{payment.status}</span></td>
            <td>{payment.verified_by || "Not verified"}</td></tr>)}</tbody>
      </table></div>
      <div className="finance-subheading"><CalendarClock size={17}/><h3>Subscription renewal watchlist</h3>
        <label className="finance-window">Window <select value={days} onChange={e => setDays(e.target.value)}><option value="7">7 days</option><option value="30">30 days</option><option value="60">60 days</option><option value="90">90 days</option></select></label>
        <button className="admin-refresh" onClick={() => void load()} disabled={loading}>Update</button>
      </div>
      <div className="school-table-wrap"><table className="school-table"><thead><tr><th>SCHOOL</th><th>PLAN</th><th>ENDS</th><th>REMAINING</th><th>AUTO RENEW</th></tr></thead>
        <tbody>{renewals.length === 0 ? <tr><td colSpan={5} className="table-empty">No subscriptions expire in this window.</td></tr> : renewals.map(item =>
          <tr key={item.id}><td>{item.school_name}</td><td>{item.plan_name}</td><td>{new Date(item.ends_at).toLocaleDateString()}</td>
            <td><span className={"status-pill " + (item.expired ? "suspended" : "pending")}>{item.expired ? "Expired" : `${item.days_remaining} days`}</span></td><td>{item.auto_renew ? "Enabled" : "Manual renewal"}</td></tr>)}</tbody>
      </table></div>
    </>}
  </section>;
}
