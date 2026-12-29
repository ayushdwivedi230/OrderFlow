import { editProcurementDraft } from "../api";
import ProcurementInsights from "./ProcurementInsights";
import FinancePanel from "./FinancePanel";
import { useRef, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  createProcurementOrder, enrollProcurement, getProcurementOrganization, getProcurementOrder,
  listProcurementOrders, listProcurementSuppliers, transitionProcurementOrder,
  type ProcurementLine, type ProcurementOrganization, type InvoiceLine, submitProcurementInvoice, decideProcurementInvoice,
  reserveProcurementOrder, releaseProcurementOrder, shipProcurementOrder, receiveProcurementShipment,
} from "../api";

const freshLine = (): ProcurementLine => ({ sku: "", description: "", quantity: 1, unit_price: "", tax_percent: "0", discount_percent: "0" });
const inputClass = "w-full rounded-md border border-[var(--border-default)] bg-[var(--bg-surface)] px-3 py-2 text-sm";
const button = "rounded-md px-4 py-2 text-sm font-semibold bg-[var(--accent-primary)] text-[var(--text-on-accent)] disabled:opacity-50 disabled:cursor-not-allowed";
const secondary = "rounded-md border border-[var(--border-default)] px-3 py-2 text-sm disabled:opacity-50";
const panel = "rounded-xl border border-[var(--border-default)] bg-[var(--bg-surface)] p-5 space-y-4";

export default function ProcurementPage({ workspaceId }: { workspaceId: string | null }) {
  const qc = useQueryClient();
  const [kind, setKind] = useState<NonNullable<ProcurementOrganization["kind"]>>("buyer");
  const [supplier, setSupplier] = useState("");
  const [address, setAddress] = useState("");
  const [terms, setTerms] = useState(30);
  const [lines, setLines] = useState([freshLine()]);
  const [offset, setOffset] = useState(0);
  const [selected, setSelected] = useState("");
  const [editing, setEditing] = useState("");
  const [comment, setComment] = useState("");
  const [shipmentRef, setShipmentRef] = useState("");
  const [invoiceRef, setInvoiceRef] = useState("");
  const [invoiceLines, setInvoiceLines] = useState<InvoiceLine[]>([]);
  const [shipmentQty, setShipmentQty] = useState<Record<string, number>>({});
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const retry = useRef({ payload: "", key: "" });
  const org = useQuery({ queryKey: ["procurement", workspaceId, "organization"], queryFn: getProcurementOrganization, enabled: !!workspaceId });
  const enrolled = !!org.data?.kind;
  const orders = useQuery({ queryKey: ["procurement", workspaceId, "orders", offset], queryFn: () => listProcurementOrders(offset), enabled: enrolled });
  const suppliers = useQuery({ queryKey: ["procurement", workspaceId, "suppliers"], queryFn: listProcurementSuppliers, enabled: org.data?.kind === "buyer" });
  const detail = useQuery({ queryKey: ["procurement", workspaceId, "order", selected], queryFn: () => getProcurementOrder(selected), enabled: enrolled && !!selected });
  const writable = ["owner", "admin", "operator"].includes(org.data?.role ?? "");
  const refresh = () => qc.invalidateQueries({ queryKey: ["procurement", workspaceId] });
  async function run(task: () => Promise<unknown>) {
    setBusy(true); setError("");
    try { await task(); await refresh(); }
    catch (e) { setError(e instanceof Error ? e.message : "Operation failed"); }
    finally { setBusy(false); }
  }
  function updateLine(index: number, patch: Partial<ProcurementLine>) {
    setLines(old => old.map((line, i) => i === index ? { ...line, ...patch } : line));
  }
  if (!workspaceId) return <section className={panel}>Open a company workspace to use B2B procurement.</section>;
  if (org.isLoading) return <section className={panel}>Loading procurement workspace…</section>;
  if (org.error) return <section className={panel}>{org.error.message}<button className={secondary} onClick={() => org.refetch()}>Retry</button></section>;
  const po = detail.data;
  const actions = !writable || !po ? [] : po.buyer_id === workspaceId
    ? po.status === "draft" ? ["submit", "cancel"] : po.status === "submitted" ? ["cancel"] : []
    : po.status === "submitted" ? ["accept", "reject"] : [];
  return <div className="space-y-5">
    <div className={panel}><h2 className="text-lg font-semibold">B2B procurement</h2><p className="text-sm">Create and manage contractual purchase orders between enrolled workspaces. Simulated operations only.</p>
      {error && <p role="alert" className="text-sm text-red-600">{error}</p>}
      {!enrolled ? org.data?.role === "owner" ? <div className="flex flex-wrap items-center gap-3">
        <label>Organization type <select className={inputClass} value={kind} onChange={e => setKind(e.target.value as typeof kind)}><option value="buyer">Buyer</option><option value="supplier">Supplier</option><option value="financier">Financier</option></select></label>
        <button className={button} disabled={busy} onClick={() => run(() => enrollProcurement(kind))}>Enroll workspace</button>
      </div> : <p>A workspace owner must enroll this company.</p> : <p className="text-sm">Organization: <strong className="capitalize">{org.data?.kind}</strong> · {org.data?.role}</p>}
    </div>
    {enrolled && org.data && <ProcurementInsights workspaceId={workspaceId} org={org.data} onSelect={setSelected}/>}
    {enrolled && org.data && <FinancePanel key={workspaceId+":"+selected} workspaceId={workspaceId} org={org.data} order={po}/> }
    {enrolled && org.data?.kind !== "financier" && <>
      {org.data?.kind === "buyer" && writable && <form className={panel} onSubmit={e => {
        e.preventDefault(); const data = { supplier_id: supplier, delivery_address: address, payment_terms_days: terms, items: lines };
        const serialized = JSON.stringify(data);
        if (retry.current.payload !== serialized) retry.current = { payload: serialized, key: crypto.randomUUID() };
        void run(async () => { const created = editing ? await editProcurementDraft(editing,data) : await createProcurementOrder(data, retry.current.key); setEditing(""); setSelected(created.id); setOffset(0); setLines([freshLine()]); setAddress(""); retry.current = { payload: "", key: "" }; });
      }}>
        <h3 className="font-semibold">{editing?"Edit draft purchase order":"New purchase order"}</h3>{editing&&<button type="button" className={secondary} onClick={()=>{setEditing("");setLines([freshLine()]);setAddress("");}}>Cancel edit</button>}
        {suppliers.error && <p role="alert">{suppliers.error.message}</p>}
        <div className="grid gap-3 md:grid-cols-3">
          <label>Supplier<select className={inputClass} value={supplier} required onChange={e => setSupplier(e.target.value)}><option value="">Choose supplier</option>{suppliers.data?.map(s => <option value={s.id} key={s.id}>{s.name}</option>)}</select></label>
          <label>Delivery address<input className={inputClass} value={address} minLength={5} maxLength={500} required onChange={e => setAddress(e.target.value)}/></label>
          <label>Payment terms (days)<input className={inputClass} type="number" value={terms} min={0} max={180} required onChange={e => setTerms(Number(e.target.value))}/></label>
        </div>
        {lines.map((line, i) => <div key={i} className="grid grid-cols-2 md:grid-cols-7 gap-2 items-end">
          <label>SKU<input className={inputClass} value={line.sku} required maxLength={50} onChange={e => updateLine(i,{sku:e.target.value})}/></label>
          <label>Item<input className={inputClass} value={line.description} required maxLength={200} onChange={e => updateLine(i,{description:e.target.value})}/></label>
          <label>Quantity<input className={inputClass} type="number" value={line.quantity} min={1} max={100000} required onChange={e => updateLine(i,{quantity:Number(e.target.value)})}/></label>
          <label>Unit INR<input className={inputClass} type="number" value={line.unit_price} min="0.01" step="0.01" required onChange={e => updateLine(i,{unit_price:e.target.value})}/></label>
          <label>Tax %<input className={inputClass} type="number" value={line.tax_percent} min="0" max="100" step="0.01" required onChange={e => updateLine(i,{tax_percent:e.target.value})}/></label>
          <label>Discount %<input className={inputClass} type="number" value={line.discount_percent} min="0" max="100" step="0.01" required onChange={e => updateLine(i,{discount_percent:e.target.value})}/></label>
          <button type="button" className={secondary} disabled={lines.length === 1} onClick={() => setLines(old=>old.filter((_, index)=>index!==i))}>Remove</button>
        </div>)}
        <div className="flex gap-2"><button type="button" disabled={lines.length >= 50} className={secondary} onClick={()=>setLines(old=>[...old,freshLine()])}>Add item</button><button type="submit" className={button} disabled={busy || !supplier}>{editing?"Save draft":"Create draft"}</button></div>
      </form>}
      <section className={panel}><h3 className="font-semibold">Purchase orders</h3>
        {orders.isLoading ? <p>Loading…</p> : orders.error ? <p role="alert">{orders.error.message}</p> : !orders.data?.length ? <p>No purchase orders on this page.</p> :
          <div className="overflow-x-auto"><table className="w-full text-left text-sm"><thead><tr><th>Reference</th><th>Status</th><th>Amount (INR)</th><th>Created</th><th>Action</th></tr></thead><tbody>
          {orders.data.map(order=><tr className="border-t border-[var(--border-default)]" key={order.id}><td className="py-3">{order.id.slice(0,12)}</td><td className="capitalize">{order.status}</td><td>{order.total}</td><td>{new Date(order.created_at).toLocaleDateString()}</td><td><button className={secondary} onClick={()=>{setSelected(order.id);setComment("");setShipmentQty({});setShipmentRef("");setInvoiceRef("");setInvoiceLines([]);}}>Open</button></td></tr>)}
          </tbody></table></div>}
        <div className="flex gap-2"><button className={secondary} disabled={offset===0} onClick={()=>setOffset(v=>Math.max(0,v-50))}>Previous</button><button className={secondary} disabled={(orders.data?.length??0)<50} onClick={()=>setOffset(v=>v+50)}>Next</button></div>
      </section>
      {selected && <section className={panel}><h3 className="font-semibold">Purchase order detail</h3>
        {po?.status==="draft"&&po.buyer_id===workspaceId&&writable&&<button className={secondary} onClick={()=>{setEditing(po.id);setSupplier(po.supplier_id);setAddress(po.delivery_address);setTerms(po.payment_terms_days);setLines(po.items?.map(i=>({sku:i.sku,description:i.description,quantity:i.quantity,unit_price:i.unit_price,tax_percent:i.tax_percent,discount_percent:i.discount_percent}))??[freshLine()]);}}>Edit draft</button>}
        {po&&<button className={secondary} onClick={()=>window.print()}>Print transaction / Save PDF</button>}

        {detail.isLoading ? <p>Loading…</p> : detail.error ? <p role="alert">{detail.error.message}</p> : po && <>
          <div className="grid gap-3 md:grid-cols-3"><div><small>Reference</small><p className="break-all">{po.id}</p></div><div><small>Status</small><p className="capitalize">{po.status}</p></div><div><small>Total</small><p>INR {po.total}</p></div></div>
          <p>Delivery: {po.delivery_address} · Payment terms: {po.payment_terms_days} days</p>
          <div className="overflow-auto"><table className="w-full text-left text-sm"><thead><tr><th>SKU</th><th>Item</th><th>Quantity</th><th>Unit INR</th><th>Tax %</th><th>Discount %</th><th>Total</th></tr></thead><tbody>{po.items?.map(item=><tr key={item.sku}><td>{item.sku}</td><td>{item.description}</td><td>{item.quantity}</td><td>{item.unit_price}</td><td>{item.tax_percent}</td><td>{item.discount_percent}</td><td>{item.total}</td></tr>)}</tbody></table></div>
          {actions.length>0 && <div className="space-y-2"><label>Action comment<input className={inputClass} value={comment} maxLength={500} onChange={e=>setComment(e.target.value)}/></label><div className="flex gap-2">{actions.map(action=><button key={action} disabled={busy} className={secondary+" capitalize"} onClick={()=>run(async()=>{await transitionProcurementOrder(po.id,action,comment);setComment("");})}>{action}</button>)}</div></div>}
          {po.status === "accepted" && po.fulfillment && <div className="border rounded-lg p-4 space-y-4 border-[var(--border-default)]">
            <h4 className="font-semibold">Fulfillment · {po.fulfillment.status.replaceAll("_"," ")}</h4>
            <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
              {["ordered","reserved","dispatched","received"].map(metric=><div key={metric}><small className="capitalize">{metric}</small><p className="text-xl font-semibold">{po.fulfillment?.[metric as "ordered"|"reserved"|"dispatched"|"received"]}</p></div>)}
            </div>
            {writable && po.supplier_id===workspaceId && <div className="space-y-3">
              {po.fulfillment.reserved===0 ? <button className={button} disabled={busy} onClick={()=>run(()=>reserveProcurementOrder(po.id))}>Reserve inventory</button> : <>
                {po.fulfillment.dispatched===0 && <button className={secondary} disabled={busy} onClick={()=>run(()=>releaseProcurementOrder(po.id))}>Release inventory</button>}
                {po.fulfillment.dispatched<po.fulfillment.ordered && <form className="space-y-2" onSubmit={e=>{e.preventDefault();void run(async()=>{await shipProcurementOrder(po.id,shipmentRef,Object.entries(shipmentQty).filter(([,q])=>q>0).map(([item_id,quantity])=>({item_id,quantity})));setShipmentRef("");setShipmentQty({});});}}>
                  <label>Shipment reference<input className={inputClass} required minLength={3} maxLength={64} value={shipmentRef} onChange={e=>setShipmentRef(e.target.value)}/></label>
                  {po.items?.map(item=>{
                    const itemId=item.id??"";
                    const used=po.fulfillment?.shipments.flatMap(shipment=>shipment.items).filter(line=>line.item_id===itemId).reduce((sum,line)=>sum+line.quantity,0)??0;
                    return <label className="block" key={itemId}>{item.sku} · remaining {item.quantity-used}<input className={inputClass} type="number" min={0} max={item.quantity-used} value={shipmentQty[itemId]??0} onChange={e=>setShipmentQty(old=>({...old,[itemId]:Number(e.target.value)}))}/></label>;
                  })}
                  <button className={button} disabled={busy || !Object.values(shipmentQty).some(q=>q>0)}>Dispatch shipment</button>
                </form>}
              </>}
            </div>}
            <h5 className="font-semibold text-sm">Shipments and goods receipts</h5>
            {!po.fulfillment.shipments.length && <p className="text-sm">No shipments yet.</p>}
            {po.fulfillment.shipments.map(shipment=><div key={shipment.id} className="flex flex-wrap justify-between items-center gap-2 border-t border-[var(--border-default)] pt-3 text-sm">
              <div><strong>{shipment.reference}</strong><p>{shipment.items.reduce((sum,line)=>sum+line.quantity,0)} units · {shipment.received_at?"Received":"Dispatched"}</p>{shipment.grn_reference && <p>{shipment.grn_reference}</p>}</div>
              {writable && po.buyer_id===workspaceId && !shipment.received_at && <button className={secondary} disabled={busy} onClick={()=>run(()=>receiveProcurementShipment(po.id,shipment.id))}>Confirm goods receipt</button>}
            </div>)}
          </div>}
          {po.fulfillment?.status==="fulfilled" && <section className="border rounded-lg p-4 space-y-4 border-[var(--border-default)]">
            <h4 className="font-semibold">Invoice and three-way matching</h4>
            {!po.invoice ? writable && po.supplier_id===workspaceId ? <>
              {!invoiceLines.length ? <button className={button} onClick={()=>setInvoiceLines(po.items?.map(item=>({item_id:item.id??"",quantity:item.quantity,unit_price:item.unit_price,tax_percent:item.tax_percent,discount_percent:item.discount_percent}))??[])}>Prepare invoice</button> :
                <form className="space-y-3" onSubmit={e=>{e.preventDefault();void run(async()=>{await submitProcurementInvoice(po.id,invoiceRef,invoiceLines);setInvoiceLines([]);setInvoiceRef("");});}}>
                  <label>Invoice reference<input className={inputClass} value={invoiceRef} required minLength={3} maxLength={64} onChange={e=>setInvoiceRef(e.target.value)}/></label>
                  {invoiceLines.map((line,i)=><div key={line.item_id} className="grid md:grid-cols-5 grid-cols-2 gap-2 items-end">
                    <p className="text-sm">{po.items?.find(item=>item.id===line.item_id)?.sku}</p>
                    <label>Qty<input className={inputClass} type="number" min={1} required value={line.quantity} onChange={e=>setInvoiceLines(old=>old.map((x,j)=>i===j?{...x,quantity:Number(e.target.value)}:x))}/></label>
                    {(["unit_price","tax_percent","discount_percent"] as const).map(field=><label key={field}>{field.replaceAll("_"," ")}<input className={inputClass} min={field==="unit_price"?"0.01":"0"} max={field==="unit_price"?undefined:"100"} step="0.01" type="number" required value={line[field]} onChange={e=>setInvoiceLines(old=>old.map((x,j)=>i===j?{...x,[field]:e.target.value}:x))}/></label>)}
                  </div>)}
                  <button className={button} disabled={busy}>Submit and validate invoice</button>
                </form>}
            </> : <p className="text-sm">Waiting for supplier invoice.</p> : <>
              <div className="grid gap-2 sm:grid-cols-3"><div><small>Invoice</small><p>{po.invoice.reference}</p></div><div><small>Status</small><p className="capitalize">{po.invoice.status.replaceAll("_"," ")}</p></div><div><small>Invoice amount</small><p>INR {po.invoice.total}</p></div></div>
              <p className="text-sm">Due {new Date(po.invoice.due_at).toLocaleDateString()}</p>
              {po.invoice.items.map(line=><div key={line.item_id} className="border-t border-[var(--border-default)] pt-2 text-sm">
                <strong>{po.items?.find(item=>item.id===line.item_id)?.sku}</strong> · Qty {line.quantity} · INR {line.total}
                {line.discrepancies.length ? line.discrepancies.map(d=><p key={d.field} className="text-red-600">{d.field}: expected {d.expected}, received {d.actual}</p>):<p className="text-green-600">Exact match with order and goods receipt</p>}
              </div>)}
              {po.invoice.decision_comment && <p>Decision: {po.invoice.decision_comment}</p>}
              {writable && po.buyer_id===workspaceId && ["owner","admin"].includes(org.data?.role??"") && ["pending_approval","exception"].includes(po.invoice.status) && <div className="space-y-2">
                <p className="text-sm">Approval requires a separate buyer checker, not the order creator or invoice author.</p>
                <label>Decision comment<input className={inputClass} maxLength={500} value={comment} onChange={e=>setComment(e.target.value)}/></label>
                <div className="flex gap-2">
                  {po.invoice.status==="pending_approval" && <button className={button} disabled={busy} onClick={()=>run(()=>decideProcurementInvoice(po.id,"approve",comment))}>Approve</button>}
                  <button className={secondary} disabled={busy || !comment.trim()} onClick={()=>run(()=>decideProcurementInvoice(po.id,"reject",comment))}>Reject</button>
                </div>
              </div>}
            </>}
          </section>}
          <h4 className="font-semibold">Activity history</h4><ol className="space-y-2">{po.events?.map((event,i)=><li key={i} className="border-l-2 pl-3 text-sm"><strong className="capitalize">{event.action}</strong> · {event.new_status} · {new Date(event.created_at).toLocaleString()}{event.comment && <p>{event.comment}</p>}</li>)}</ol>
        </>}
      </section>}
    </>}
  </div>;
}





