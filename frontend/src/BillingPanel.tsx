import { useCallback, useEffect, useState } from "react";
import { apiFetch, readApiError } from "./api";
import { CreditCard, FileText, RefreshCw, ShieldCheck, Smartphone } from "lucide-react";
import SchoolRevenueAllocations from "./SchoolRevenueAllocations";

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
type Payment = { id: number; provider: string; provider_reference: string; status: string; verified_at: string | null };
type PaymentInstructions = { provider: string; receiver_number: string; currency_note: string; instructions: string[] };

export default function BillingPanel() {
  const [entitlements, setEntitlements] = useState<Entitlements | null>(null);
  const [invoices, setInvoices] = useState<Invoice[]>([]);
  const [instructions, setInstructions] = useState<PaymentInstructions | null>(null);
  const [paymentStates, setPaymentStates] = useState<Record<number, Payment | null>>({});
  const [references, setReferences] = useState<Record<number, string>>({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [openingReceipt, setOpeningReceipt] = useState<number | null>(null);
  const [submittingPayment, setSubmittingPayment] = useState<number | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [entitlementResponse, invoiceResponse, instructionsResponse] = await Promise.all([
        apiFetch("/schools/billing/entitlements/"),
        apiFetch("/schools/billing/invoices/"),
        apiFetch("/schools/billing/ecocash/instructions/"),
      ]);
      if (!entitlementResponse.ok) throw new Error(await readApiError(entitlementResponse, "Unable to load subscription details."));
      if (!invoiceResponse.ok) throw new Error(await readApiError(invoiceResponse, "Unable to load invoices."));
      if (!instructionsResponse.ok) throw new Error(await readApiError(instructionsResponse, "Unable to load EcoCash payment instructions."));
      const [entitlementData, invoiceData, instructionData] = await Promise.all([
        entitlementResponse.json(), invoiceResponse.json(), instructionsResponse.json(),
      ]);
      const rows = Array.isArray(invoiceData) ? invoiceData as Invoice[] : [];
      setEntitlements(entitlementData as Entitlements);
      setInvoices(rows);
      setInstructions(instructionData as PaymentInstructions);
      const paymentEntries = await Promise.all(rows.map(async invoice => {
        const response = await apiFetch(`/schools/billing/invoices/${invoice.id}/payments/`);
        if (!response.ok) return [invoice.id, null] as const;
        const data = await response.json() as Payment[];
        return [invoice.id, data.find(item => item.status === "pending") || data[0] || null] as const;
      }));
      setPaymentStates(Object.fromEntries(paymentEntries));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load billing information.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  async function submitEcoCashReference(invoice: Invoice) {
    const reference = (references[invoice.id] || "").trim();
    if (!reference) return;
    setSubmittingPayment(invoice.id);
    setError("");
    setNotice("");
    try {
      const response = await apiFetch(`/schools/billing/invoices/${invoice.id}/payments/`, {
        method: "POST",
        body: JSON.stringify({ provider_reference: reference }),
      });
      if (!response.ok) throw new Error(await readApiError(response, "Unable to submit the EcoCash reference."));
      setNotice(`EcoCash reference submitted for ${invoice.number}. It will remain pending until verified by ZIM EDU.`);
      setReferences(current => ({ ...current, [invoice.id]: "" }));
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to submit the EcoCash reference.");
    } finally {
      setSubmittingPayment(null);
    }
  }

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

  return <><section className="admin-panel billing-panel">
    <div className="panel-heading">
      <div><span className="eyebrow">SUBSCRIPTION & FINANCE</span><h2>Billing overview</h2><p>Review your school's subscription and pay invoices using EcoCash.</p></div>
      <button className="admin-refresh" onClick={() => void load()} disabled={loading}><RefreshCw size={16}/> Refresh</button>
    </div>
    {error && <div className="admin-error" role="alert">{error}</div>}
    {notice && <div className="billing-success" role="status">{notice}</div>}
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
      {instructions && <div className="ecocash-instructions">
        <div className="ecocash-heading"><Smartphone/><div><strong>Pay with EcoCash</strong><span>Send payment to this ZIM EDU recipient number</span></div></div>
        <div className="ecocash-number">{instructions.receiver_number}</div>
        <ol>{instructions.instructions.map((step, index) => <li key={index}>{step}</li>)}</ol>
        <small>{instructions.currency_note}</small>
      </div>}
      <div className="school-table-wrap"><table className="school-table">
        <thead><tr><th>INVOICE</th><th>ISSUED</th><th>DUE</th><th>TOTAL</th><th>STATUS</th><th>ECOCASH PAYMENT / RECEIPT</th></tr></thead>
        <tbody>{invoices.length === 0 ? <tr><td colSpan={6} className="table-empty">No invoices have been issued.</td></tr> : invoices.map(invoice => {
          const payment = paymentStates[invoice.id];
          return <tr key={invoice.id}>
            <td><b>{invoice.number}</b></td>
            <td>{invoice.issued_at ? new Date(invoice.issued_at).toLocaleDateString() : "—"}</td>
            <td>{invoice.due_at ? new Date(invoice.due_at).toLocaleDateString() : "—"}</td>
            <td>{invoice.currency} {Number(invoice.total).toFixed(2)}</td>
            <td><span className={"status-pill " + invoice.status}>{invoice.status}</span></td>
            <td>{invoice.status === "paid" ?
              <button className="billing-receipt" disabled={openingReceipt !== null} onClick={() => void openReceipt(invoice)}>{openingReceipt === invoice.id ? "Opening…" : "View receipt"}</button> :
              payment?.status === "pending" ? <span className="payment-pending">Reference {payment.provider_reference} · Awaiting verification</span> :
              invoice.status === "issued" ? <div className="ecocash-submit">
                <input aria-label={`EcoCash reference for ${invoice.number}`} placeholder="EcoCash transaction reference" value={references[invoice.id] || ""} onChange={event => setReferences(current => ({ ...current, [invoice.id]: event.target.value }))}/>
                <button disabled={!references[invoice.id]?.trim() || submittingPayment !== null} onClick={() => void submitEcoCashReference(invoice)}>{submittingPayment === invoice.id ? "Submitting…" : "Submit reference"}</button>
              </div> : "—"}
            </td>
          </tr>;
        })}</tbody>
      </table></div>
      <p className="billing-footnote">Submitting a transaction reference does not automatically confirm payment. ZIM EDU will verify the EcoCash transaction before marking the invoice paid or issuing a receipt.</p>
    </>}
  </section><SchoolRevenueAllocations /></>;
}
