import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {getProcurementMetrics,getProcurementRisk,reviewProcurementRisk,getProcurementNotices,readProcurementNotice,type ProcurementOrganization} from "../api";

const panel="of-procurement-panel rounded-lg border border-[var(--border-default)] bg-[var(--bg-surface)] p-5 space-y-4";
const btn="rounded-md border border-[var(--border-default)] px-3 py-2 text-sm disabled:opacity-50";
const money=(x:string)=>`₹${Number(x).toLocaleString("en-IN",{minimumFractionDigits:2})}`;
function exportCsv(rows:string[][],filename:string) {
  const escape=(s:string)=>'"'+( /^[=+\-@\t\r]/.test(s)?"'"+s:s).replaceAll('"','""')+'"';
  const csv=rows.map(r=>r.map(escape).join(",")).join("\r\n");
  const url=URL.createObjectURL(new Blob([csv],{type:"text/csv;charset=utf-8"}));
  const a=document.createElement("a");a.href=url;a.download=filename;a.click();URL.revokeObjectURL(url);
}

export default function ProcurementInsights({workspaceId,org,onSelect}:{workspaceId:string;org:ProcurementOrganization;onSelect:(id:string)=>void}) {
  const qc=useQueryClient();
  const [view,setView]=useState<"overview"|"risk"|"activity">("overview");
  const [comment,setComment]=useState("");
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  const key=["procurement",workspaceId];
  const metrics=useQuery({queryKey:[...key,"metrics"],queryFn:getProcurementMetrics});
  const risk=useQuery({queryKey:[...key,"risk"],queryFn:getProcurementRisk,enabled:view==="risk"});
  const activity=useQuery({queryKey:[...key,"activity"],queryFn:getProcurementNotices,enabled:view==="activity"});
  async function run(work:()=>Promise<unknown>){setBusy(true);setError("");try{await work();await qc.invalidateQueries({queryKey:key});}catch(e){setError(e instanceof Error?e.message:"Action failed");}finally{setBusy(false);}}
  const canReview=["owner","admin"].includes(org.role);
  const data=metrics.data;
  return <section className={panel}>
    <div className="flex flex-wrap items-center justify-between gap-2"><h2 className="text-lg font-semibold">Operations overview</h2><div className="flex gap-2">{(["overview","risk","activity"] as const).map(v=><button key={v} aria-pressed={view===v} className={btn+(view===v?" font-bold border-[var(--accent-primary)]":"")} onClick={()=>setView(v)}>{v==="overview"?"Analytics":v==="risk"?"Risk review":"Notifications"}</button>)}</div></div>
    {(error||metrics.error||risk.error||activity.error)&&<p role="alert" className="text-red-600">{error||metrics.error?.message||risk.error?.message||activity.error?.message}</p>}
    {view==="overview"&&data&&<>
      <div className="of-procurement-metrics grid grid-cols-2 lg:grid-cols-4 gap-3">
        {[[ "Purchase orders",String(data.orders) ],["Open payables",money(data.payable)],["Open receivables",money(data.receivable)],["Overdue obligations",money(data.overdue)],["Contract volume",money(data.purchase_volume)],["Upcoming amount",money(data.upcoming)],["Finance "+(org.kind==="financier"?"income":"cost"),money(data.financing_cost_or_income)],["Active risk rules",String(data.risk_count)]].map(([label,value])=><div className="of-procurement-metric rounded-lg p-3 border border-[var(--border-default)]" key={label}><p className="text-sm">{label}</p><p className="font-semibold text-lg">{value}</p></div>)}
      </div>
      <div className="of-procurement-distributions grid md:grid-cols-3 gap-3">{([["Purchase orders",data.order_status],["Invoices",data.invoice_status],["Financing",data.financing_status]] as const).map(([label,counts])=><div key={label} className="space-y-2"><h3 className="font-semibold">{label}</h3>{Object.keys(counts).length?Object.entries(counts).map(([state,n])=><div key={state}><div className="flex justify-between text-sm"><span>{state.replaceAll("_"," ")}</span><span>{n}</span></div><div className="h-2 rounded bg-[var(--bg-subtle)]"><div className="h-2 rounded bg-[var(--accent-primary)]" style={{width:(n/Math.max(1,...Object.values(counts))*100)+"%"}}/></div></div>):<p className="text-sm">No records.</p>}</div>)}</div>
      <button className={btn} onClick={()=>exportCsv([["Metric","Value"],["Orders",String(data.orders)],["Purchase volume",data.purchase_volume],["Payables",data.payable],["Receivables",data.receivable],["Overdue",data.overdue],["Risk rules",String(data.risk_count)]],"orderflow-metrics.csv")}>Export metrics CSV</button>
    </>}
    {view==="risk"&&<><p className="text-sm">Explainable operational rules only; not real credit scores.</p>{!risk.data?.length&&!risk.isLoading&&<p>No active flags.</p>}{risk.data?.map(r=><article key={r.key} className="border border-[var(--border-default)] rounded-lg p-3 space-y-2">
      <div className="flex justify-between"><strong>{r.rule.replaceAll("_"," ")}</strong><span className={r.severity==="high"?"text-red-600":"text-amber-600"}>{r.severity} · {r.score}/100</span></div><p>{r.detail}</p><p className="text-sm">{r.reference} · {r.reviewed?"Reviewed":"Needs review"}</p>{r.comment&&<p>{r.comment}</p>}
      {r.order_id&&<button className={btn} onClick={()=>onSelect(r.order_id!)}>View transaction</button>}
      {canReview&&!r.reviewed&&<form className="flex flex-wrap gap-2" onSubmit={e=>{e.preventDefault();void run(async()=>{await reviewProcurementRisk(r.key,comment);setComment("");});}}><input value={comment} onChange={e=>setComment(e.target.value)} placeholder="Review comment" className="border rounded px-2 py-1" minLength={3} maxLength={500} required/><button className={btn} disabled={busy}>Record review</button></form>}
    </article>)}</>}
    {view==="activity"&&<>{!activity.data?.length&&!activity.isLoading&&<p>No activity yet.</p>}{activity.data?.map(n=><div key={n.id} className="flex flex-wrap justify-between gap-2 border-t border-[var(--border-default)] pt-3 text-sm"><div><strong className="capitalize">{n.action.replaceAll("_"," ")}</strong><p>{new Date(n.created_at).toLocaleString()} · {n.read?"Read":"Unread"}</p></div><div className="flex gap-2">{n.order_id&&org.kind!=="financier"&&<button className={btn} onClick={()=>onSelect(n.order_id!)}>Open</button>}{!n.read&&<button className={btn} disabled={busy} onClick={()=>run(()=>readProcurementNotice(n.id))}>Mark read</button>}</div></div>)}</>}
  </section>;
}
