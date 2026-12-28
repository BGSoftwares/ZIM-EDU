import { useCallback, useEffect, useState } from "react";
import { apiFetch, readApiError } from "./api";
import { CreditCard, FileText, RefreshCw, ShieldCheck } from "lucide-react";

type Entitlements = {
  enforcement_enabled: boolean;
  subscription_status: string;
  plan: null | { code: string; name: string; currency: string; billing_interval: string; max_students: number | null };
  features: string[] | Record<string, boolean>;
  max_students: number | null;
};
type Invoice = {
  id: number; number: string; currency: string; subtotal: string; tax: string;
  total: string; status: string; issued_at: string | null; due_at: string | null; paid_at: string | null;
};

export default function BillingPanel() {
  const [entitlements, setEntitlements] = useState<Entitlements | null>(null);
  const [invoices, setInvoices] = useState<Invoice[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [openingReceipt, setOpeningReceipt] = useState<number | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [entitlementResponse, invoiceResponse] = await Promise.all([
        apiFetch("/schools/billing/entitlements/"),
        apiFetch("/schools/billing/invoices/"),
      ]);
      if (!entitlementResponse.ok) throw new Error(await readApiError(entitlementResponse, "Unable to load subscription details."));
      if (!invoiceResponse.ok) throw new Error(await readApiError(invoiceResponse, "Unable to load invoices."));
      const [entitlementData, invoiceData] = await Promise.all([entitlementResponse.json(), invoiceResponse.json()]);
      setEntitlements(entitlementData as Entitlements);
      setInvoices(Array.isArray(invoiceData) ? invoiceData as Invoice[] : []);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load billing information.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  async function openReceipt(invoice: Invoice) {
    const popup = window.open("", "_blank");
    if (!popup) {
      setError("Allow pop-ups to view the receipt.");
      return;
    }
    setOpeningReceipt(invoice.id);
    setError("");
    try {
      const response = await apiFetch(`/schools/billing/invoices/${invoice.id}/receipt/`);
      if (!response.ok) throw new Error(await readApiError(response, "Receipt is not available."));
      popup.document.open();
      popup.document.write(await response.text());
      popup.document.close();
    } catch (err) {
      popup.close();
      setError(err instanceof Error ? err.message : "Unable to open receipt.");
    } finally {
      setOpeningReceipt(null);
    }
  }
  return <section className="admin-panel billing-panel">
    <div className="panel-heading">
      <div><span className="eyebrow">SUBSCRIPTION & FINANCE</span><h2>Billing overview</h2><p>Review your school's subscription and issued invoices.</p></div>
      <button className="admin-refresh" onClick={() => void load()} disabled={loading}><RefreshCw size={16}/> Refresh</button>
    </div>
    {error && <div className="admin-error" role="alert">{error}</div>}
    {loading ? <p className="billing-empty">Loading billing information…</p> : <>
      <div className="billing-summary">
        <article><span className="stat-icon"><ShieldCheck/></span><small>Subscription</small><strong>{entitlements?.plan?.name || "Not assigned"}</strong><em>{entitlements?.subscription_status?.replace("_", " ") || "Unknown status"}</em></article>
        <article><span className="stat-icon amber"><CreditCard/></span><small>Billing cycle</small><strong>{entitlements?.plan?.billing_interval || "—"}</strong><em>{entitlements?.plan ? `${entitlements.plan.currency} plan` : "Contact platform administrator"}</em></article>
        <article><span className="stat-icon green"><FileText/></span><small>Invoices</small><strong>{invoices.length}</strong><em>{invoices.filter(item => item.status === "paid").length} paid</em></article>
      </div>
      {entitlements?.enforcement_enabled && entitlements.subscription_status === "required" &&
        <div className="billing-notice" role="status">A subscription is required. Contact the ZIM EDU platform administrator to activate a plan.</div>}
      {entitlements?.plan && <p className="billing-plan-meta">
        {entitlements.max_students == null ? "Learner limit: Unlimited" : `Learner limit: ${entitlements.max_students}`}
        {Array.isArray(entitlements.features) && entitlements.features.length > 0 ? ` · Included features: ${entitlements.features.join(", ")}` : ""}
      </p>}
      <div className="school-table-wrap"><table className="school-table">
        <thead><tr><th>INVOICE</th><th>ISSUED</th><th>DUE</th><th>TOTAL</th><th>STATUS</th><th>RECEIPT</th></tr></thead>
        <tbody>{invoices.length === 0 ? <tr><td colSpan={6} className="table-empty">No invoices have been issued.</td></tr> : invoices.map(invoice =>
          <tr key={invoice.id}><td><b>{invoice.number}</b></td><td>{invoice.issued_at ? new Date(invoice.issued_at).toLocaleDateString() : "—"}</td>
          <td>{invoice.due_at ? new Date(invoice.due_at).toLocaleDateString() : "—"}</td>
          <td>{invoice.currency} {Number(invoice.total).toFixed(2)}</td><td><span className={"status-pill " + invoice.status}>{invoice.status}</span></td>
          <td>{invoice.status === "paid" ? <button className="billing-receipt" disabled={openingReceipt !== null} onClick={() => void openReceipt(invoice)}>{openingReceipt === invoice.id ? "Opening…" : "View receipt"}</button> : "—"}</td></tr>
        )}</tbody>
      </table></div>
    </>}
  </section>;
}
