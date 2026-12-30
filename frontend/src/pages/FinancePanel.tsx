import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  acceptInvoiceOffer, cancelInvoiceFinance, createInvoiceOffer, fundInvoice, getOrderFinance,
  getProcurementLedger, listBankRecords, listFinanceOpportunities, matchBankRecord,
  requestInvoiceFinance, settleInvoice, type ProcurementOrder, type ProcurementOrganization, type FinanceOffer,
} from "../api";

const panel="of-procurement-panel of-finance-panel rounded-lg border border-[var(--border-default)] bg-[var(--bg-surface)] p-5 space-y-4";
const btn="rounded-md bg-[var(--accent-primary)] text-[var(--text-on-accent)] px-4 py-2 text-sm font-semibold disabled:opacity-50";
const secondary="rounded-md border border-[var(--border-default)] px-3 py-2 text-sm disabled:opacity-50";
const field="w-full rounded-md border border-[var(--border-default)] bg-[var(--bg-surface)] px-3 py-2 text-sm";
const money=(value:string|undefined|null)=>value==null?"—":`₹${Number(value).toLocaleString("en-IN",{minimumFractionDigits:2,maximumFractionDigits:2})}`;
const status=(value:string|null)=>value?.replaceAll("_"," ")??"Not requested";

function OfferCard({offer,action}:{offer:FinanceOffer;action?:React.ReactNode}) {
  return <div className="border border-[var(--border-default)] rounded-lg p-4 space-y-2">
    <div className="flex justify-between gap-2"><strong>{offer.rate}% annual discount</strong><span>{offer.days} days</span></div>
    <dl className="grid grid-cols-2 gap-2 text-sm">
      <div><dt>Simulated payout</dt><dd className="font-semibold">{money(offer.payout)}</dd></div>
      <div><dt>Discount charge</dt><dd>{money(offer.charge)}</dd></div>
      <div><dt>Fee</dt><dd>{money(offer.fee)}</dd></div>
      <div><dt>Offer expires</dt><dd>{new Date(offer.expires_at).toLocaleString()}</dd></div>
    </dl>{action}
  </div>;
}

export default function FinancePanel({workspaceId,org,order}:{workspaceId:string;org:ProcurementOrganization;order?:ProcurementOrder}) {
  const qc=useQueryClient();
  const [tab,setTab]=useState<"overview"|"ledger"|"reconciliation">("overview");
  const [error,setError]=useState("");
  const [busy,setBusy]=useState(false);
  const [rate,setRate]=useState("12");
  const [fee,setFee]=useState("100");
  const [reference,setReference]=useState("");
  const [amount,setAmount]=useState("");
  const [offset,setOffset]=useState(0);
  const canWrite=["owner","admin"].includes(org.role);
  const prefix=["procurement",workspaceId];
  const finance=useQuery({queryKey:[...prefix,"finance",order?.id],queryFn:()=>getOrderFinance(order!.id),enabled:org.kind!=="financier"&&order?.invoice?.status==="approved"});
  const opportunities=useQuery({queryKey:[...prefix,"opportunities",offset],queryFn:()=>listFinanceOpportunities(offset),enabled:org.kind==="financier"});
  const ledger=useQuery({queryKey:[...prefix,"ledger"],queryFn:getProcurementLedger,enabled:tab==="ledger"});
  const bank=useQuery({queryKey:[...prefix,"bank"],queryFn:listBankRecords,enabled:tab==="reconciliation"});
  async function run(work:()=>Promise<unknown>) {
    setBusy(true);setError("");
    try{await work();await qc.invalidateQueries({queryKey:prefix});}
    catch(e){setError(e instanceof Error?e.message:"Action failed");}
    finally{setBusy(false);}
  }
  const f=finance.data;
  const err=finance.error||opportunities.error||ledger.error||bank.error;
  return <section className={panel}>
    <div className="flex flex-wrap items-center justify-between gap-3"><div><h3 className="text-lg font-semibold">Financial operations</h3><p className="text-sm">Simulated invoice discounting and accounting. No money moves.</p></div>
      <div className="flex gap-2 flex-wrap">{(["overview","ledger","reconciliation"] as const).filter(t=>t!=="reconciliation"||org.kind==="buyer").map(t=><button key={t} aria-pressed={tab===t} className={tab===t?btn:secondary} onClick={()=>{setTab(t);setReference("");setAmount("");}}>{t==="overview"?"Finance":t==="ledger"?"Ledger":"Reconciliation"}</button>)}</div>
    </div>
    {(error||err)&&<p role="alert" className="text-red-600 text-sm">{error||err?.message}</p>}
    {tab==="overview"&&org.kind==="financier"&&<>
      <h4 className="font-semibold">Financing opportunities</h4>
      {opportunities.isLoading&&<p>Loading opportunities…</p>}
      {!opportunities.data?.length&&!opportunities.isLoading&&<p className="text-sm">No open supplier requests.</p>}
      {opportunities.data?.map(op=><div key={op.id} className="border border-[var(--border-default)] rounded-lg p-4 space-y-3">
        <div className="flex flex-wrap justify-between gap-2"><strong>{money(op.amount)}</strong><span className="capitalize">{status(op.status)}</span></div><p className="text-sm">Due {new Date(op.due_at).toLocaleDateString()} · Request {op.id.slice(0,12)}</p>
        {op.offer?<OfferCard offer={op.offer}/>:canWrite&&op.status==="open"&&<form className="flex flex-wrap items-end gap-2" onSubmit={e=>{e.preventDefault();void run(()=>createInvoiceOffer(op.id,rate,fee));}}>
          <label>Annual rate (%)<input className={field} type="number" min="0" max="100" step="0.01" value={rate} onChange={e=>setRate(e.target.value)} required/></label>
          <label>Additional fee (INR)<input className={field} type="number" min="0" step="0.01" value={fee} onChange={e=>setFee(e.target.value)} required/></label>
          <button className={btn} disabled={busy}>Create offer</button></form>}
        {op.selected&&op.status==="accepted"&&canWrite&&<button className={btn} disabled={busy} onClick={()=>run(()=>fundInvoice(op.id))}>Confirm simulated funding</button>}
        {op.selected&&op.outstanding!=null&&<p>Outstanding receivable: {money(op.outstanding)}</p>}
      </div>)}
      <div className="flex gap-2"><button className={secondary} disabled={offset===0} onClick={()=>setOffset(x=>Math.max(0,x-50))}>Previous</button><button className={secondary} disabled={(opportunities.data?.length??0)<50} onClick={()=>setOffset(x=>x+50)}>Next</button></div>
    </>}
    {tab==="overview"&&org.kind!=="financier"&&<>
      {!order||order.invoice?.status!=="approved"?<p className="text-sm">Select a purchase order with an approved invoice to view financing and payments.</p>:finance.isLoading?<p>Loading finance…</p>:f&&<>
        <div className="grid sm:grid-cols-3 gap-3"><div><small>Invoice</small><p className="text-lg font-semibold">{money(order.invoice.total)}</p></div><div><small>Outstanding</small><p className="text-lg font-semibold">{money(f.outstanding)}</p></div><div><small>Financing status</small><p className="capitalize font-semibold">{status(f.status)}</p></div></div>
        {org.kind==="supplier"&&canWrite&&!f.status&&Number(f.outstanding)===Number(order.invoice.total)&&<button className={btn} disabled={busy} onClick={()=>run(()=>requestInvoiceFinance(order.id))}>Request full invoice financing</button>}
        {org.kind==="supplier"&&f.status==="open"&&<><h4 className="font-semibold">Compare offers</h4>{!f.offers.length&&<p>No offers yet.</p>}<div className="grid lg:grid-cols-2 gap-3">{f.offers.map(o=><OfferCard key={o.id} offer={o} action={canWrite&&<button className={btn} disabled={busy||Date.parse(o.expires_at)<=Date.now()} onClick={()=>run(()=>acceptInvoiceOffer(order.id,o.id))}>Accept simulated offer</button>}/>)}</div>{canWrite&&<button className={secondary} disabled={busy} onClick={()=>run(()=>cancelInvoiceFinance(order.id))}>Cancel request</button>}</>}
        {org.kind==="supplier"&&f.accepted_offer_id&&f.offers.filter(o=>o.id===f.accepted_offer_id).map(o=><OfferCard key={o.id} offer={o}/>)}
        {org.kind==="buyer"&&canWrite&&Number(f.outstanding)>0&&!["open","accepted"].includes(f.status??"")&&<form className="flex flex-wrap items-end gap-3" onSubmit={e=>{e.preventDefault();void run(async()=>{await settleInvoice(order.id,reference,amount);setReference("");setAmount("");});}}>
          <label>Payment reference<input className={field} minLength={8} maxLength={64} value={reference} onChange={e=>setReference(e.target.value)} required/></label>
          <label>Amount (INR)<input className={field} type="number" min="0.01" max={f.outstanding} step="0.01" value={amount} onChange={e=>setAmount(e.target.value)} required/></label>
          <button className={btn} disabled={busy}>Record simulated payment</button>
        </form>}
        <h4 className="font-semibold">Payment records</h4>{!f.payments.length?<p className="text-sm">No payments yet.</p>:<div className="overflow-x-auto"><table className="w-full text-sm text-left"><thead><tr><th>Reference</th><th>Amount</th><th>Recorded</th></tr></thead><tbody>{f.payments.map(p=><tr key={p.reference}><td>{p.reference}</td><td>{money(p.amount)}</td><td>{new Date(p.created_at).toLocaleString()}</td></tr>)}</tbody></table></div>}
      </>}
    </>}
    {tab==="ledger"&&<>{ledger.isLoading?<p>Loading ledger…</p>:ledger.data&&<>
      <div className="grid sm:grid-cols-3 gap-2"><div>Total debits<p className="font-semibold">{money(ledger.data.total_debit)}</p></div><div>Total credits<p className="font-semibold">{money(ledger.data.total_credit)}</p></div><div>Trial balance<p className="font-semibold">{ledger.data.balanced?"Balanced":"Discrepancy"}</p></div></div>
      <div className="overflow-auto"><table className="w-full text-left text-sm"><thead><tr><th>Account</th><th>Debits</th><th>Credits</th><th>Net debit</th></tr></thead><tbody>{ledger.data.accounts.map(a=><tr key={a.account}><td>{a.account.replaceAll("_"," ")}</td><td>{money(a.debit)}</td><td>{money(a.credit)}</td><td>{money(a.balance)}</td></tr>)}</tbody></table></div>
      <h4 className="font-semibold">Journal entries</h4>{ledger.data.journals.map(j=><details key={j.id} className="border-t border-[var(--border-default)] pt-2"><summary className="cursor-pointer capitalize">{j.event.replaceAll("_"," ")} · {new Date(j.created_at).toLocaleDateString()}</summary><p className="text-xs">Invoice {j.invoice_id}</p><table className="w-full text-left text-sm"><thead><tr><th>Account</th><th>Debit</th><th>Credit</th></tr></thead><tbody>{j.lines.map((l,i)=><tr key={i}><td>{l.account}</td><td>{money(l.debit)}</td><td>{money(l.credit)}</td></tr>)}</tbody></table></details>)}
    </>}</>}
    {tab==="reconciliation"&&org.kind==="buyer"&&<>
      {canWrite&&<form className="flex flex-wrap gap-3 items-end" onSubmit={e=>{e.preventDefault();void run(async()=>{await matchBankRecord(reference,amount);setReference("");setAmount("");});}}>
        <label>Statement reference<input className={field} value={reference} minLength={8} maxLength={64} required onChange={e=>setReference(e.target.value)}/></label><label>Statement amount<input className={field} value={amount} type="number" min="0.01" step="0.01" required onChange={e=>setAmount(e.target.value)}/></label><button className={btn} disabled={busy}>Import & reconcile</button>
      </form>}
      <div className="overflow-auto"><table className="w-full text-sm text-left"><thead><tr><th>Reference</th><th>Statement amount</th><th>Status</th></tr></thead><tbody>{bank.data?.map(r=><tr key={r.id}><td>{r.reference}</td><td>{money(r.amount)}</td><td className="capitalize">{r.status}</td></tr>)}</tbody></table></div>
    </>}
  </section>;
}
