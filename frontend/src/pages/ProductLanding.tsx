import { useState } from "react";
import {
  ArrowDownRight, ArrowLeft, ArrowRight, ArrowUpRight, Banknote, Boxes, Check,
  CircleCheck, ClipboardCheck, FileCheck2, FileText, GitBranch, Layers, LockKeyhole,
  Package, Search, ShieldCheck, ShoppingBag, Truck, Wallet, Workflow,
} from "lucide-react";
import { OrderFlowLogo } from "../components/layout/OrderFlowLogo";
import { demoStages, moveDemoStage, type DemoMode } from "./publicDemo";
import type { Portal } from "./PublicEntry";
import "./productLanding.css";

const capabilities = [
  { icon: FileText, title: "Purchase orders", detail: "Draft, submit and accept cross-company purchase orders with agreed prices and payment terms." },
  { icon: Boxes, title: "Inventory & fulfillment", detail: "Reserve stock safely, record partial shipments and confirm goods receipts." },
  { icon: FileCheck2, title: "Invoice verification", detail: "Match purchase orders, receipts and invoices; exceptions block independent checker approval." },
  { icon: Banknote, title: "Invoice financing", detail: "Compare competing simulated financier offers, accept one and record funding." },
  { icon: Wallet, title: "Settlement & reconciliation", detail: "Track partial and full payments, match statement references and inspect discrepancies." },
  { icon: ClipboardCheck, title: "Ledger & audit", detail: "Explore scoped double-entry journals, business events, trial balances and review history." },
  { icon: ShieldCheck, title: "Risk & agent visibility", detail: "Review fraud holds, operational risk flags, agent traces, notifications and recovery controls." },
  { icon: ShoppingBag, title: "Storefront & customer tracking", detail: "Publish a catalog, browse products, check out and follow recorded shipment events." },
];

const roles = [
  { title: "Buyer", detail: "Issue purchase orders, confirm receipts, approve matched invoices and record settlement.", icon: FileText },
  { title: "Supplier", detail: "Accept orders, reserve stock, ship goods, issue invoices and compare financing offers.", icon: Package },
  { title: "Financier", detail: "Review eligible invoice requests, submit offers and record simulated funding.", icon: Banknote },
  { title: "Customer", detail: "Browse the catalog, check out and track your own orders.", icon: ShoppingBag },
];

function goToSection(id: string) {
  document.getElementById(id)?.scrollIntoView({
    behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth", block: "start",
  });
}

export function ProductLanding({ onPortal, onCatalog }: { onPortal: (portal: Portal) => void; onCatalog: () => void }) {
  const [mode, setMode] = useState<DemoMode>("b2b");
  const [stage, setStage] = useState(0);
  const stages = demoStages[mode];
  const current = stages[stage];
  function chooseMode(next: DemoMode) { setMode(next); setStage(0); }
  function openDemo() { chooseMode("b2b"); goToSection("orderflow-demo"); }
  return (
    <div className="of-product">
      <header className="of-product-header">
        <a href="#/" aria-label="OrderFlow home"><OrderFlowLogo /></a>
        <nav aria-label="Public navigation">
          <button onClick={() => goToSection("orderflow-capabilities")}>Platform</button>
          <button onClick={openDemo}>Explore demo</button>
          <button onClick={() => goToSection("orderflow-architecture")}>Architecture</button>
          <a href="#/catalog" onClick={(event) => { event.preventDefault(); onCatalog(); }}>Catalog</a>
        </nav>
        <button className="of-btn of-btn--outline of-product-signin" onClick={() => onPortal("company")}>Company sign in <ArrowRight size={16}/></button>
      </header>
      <main className="of-product-main">
        <section className="of-product-hero" aria-labelledby="product-title">
          <div className="of-product-hero-copy">
            <p className="of-product-eyebrow"><span/> B2B procurement · E-commerce fulfillment</p>
            <h1 id="product-title">Every order.<br/> From purchase<br/> <em>to payment.</em></h1>
            <p className="of-product-lead">A connected workspace for purchasing, inventory, invoice verification, simulated financing and settlement — alongside the full customer order journey.</p>
            <div className="of-product-actions">
              <button className="of-btn of-btn--primary" onClick={openDemo}>Explore demo <ArrowRight size={17}/></button>
              <button className="of-btn of-btn--outline" onClick={() => onPortal("company")}>Open company workspace</button>
            </div>
            <div className="of-product-customer">
              <button onClick={onCatalog}>Browse catalog <ArrowUpRight size={14}/></button>
              <span aria-hidden="true">·</span>
              <button onClick={() => onPortal("customer")}>Track my orders <ArrowUpRight size={14}/></button>
            </div>
            <p className="of-product-note"><LockKeyhole size={15}/> No account needed for the illustrative demo. No real money moves.</p>
          </div>
          <div className="of-product-visual"><img className="of-product-hero-art" src="/procurement-editorial.webp" alt="Editorial still life of procurement documents and shipping equipment" fetchPriority="high"/><div className="of-product-preview" aria-label="Illustrative purchase-to-payment transaction">
            <div className="of-preview-top"><span><Workflow size={19}/> Transaction overview</span><span className="of-preview-label">Sample data</span></div>
            <div className="of-preview-head">
              <div><small>PO-DEMO-001</small><h2>Equipment procurement</h2><p>Buyer → Supplier → Financier</p></div>
              <span className="of-preview-pill"><CircleCheck size={15}/> Partially settled</span>
            </div>
            <div className="of-preview-money">
              <div><small>Invoice value</small><strong>₹1,00,000</strong></div>
              <div><small>Outstanding</small><strong>₹60,000</strong></div>
            </div>
            <div className="of-preview-progress" role="img" aria-label="40 percent of the sample invoice settled"><div/></div>
            <div className="of-preview-bar-label"><span>₹40,000 paid</span><span>60% remaining</span></div>
            <div className="of-preview-flow">
              {[
                ["PO accepted", "10 units"], ["Goods received", "2 shipments"], ["Invoice matched", "Independent approval"],
                ["Financed", "₹98,913.70 payout"], ["Payment recorded", "₹40,000 settled"],
              ].map(([label, value]) => <div className="of-preview-event" key={label}><Check size={15}/><span>{label}</span><small>{value}</small></div>)}
            </div>
            <button className="of-preview-link" onClick={openDemo}>Walk through this transaction <ArrowDownRight size={16}/></button>
          </div></div>
        </section>
        <div className="of-product-trust">
          <span><ShieldCheck size={18}/> Workspace-scoped access</span><span><LockKeyhole size={18}/> Transactional inventory</span><span><ClipboardCheck size={18}/> Independent invoice approval</span><span><GitBranch size={18}/> Auditable business events</span>
        </div>
        <section className="of-product-section" id="orderflow-demo" aria-labelledby="demo-title">
          <div className="of-section-heading"><div><p className="of-product-eyebrow">Interactive walkthrough</p><h2 id="demo-title">Follow the complete transaction.</h2></div><p>Switch between business procurement and retail fulfillment. See what the system records and protects at each stage, using fictional data only.</p></div>
          <div className="of-demo-shell">
            <div className="of-demo-top">
              <div className="of-demo-tabs" role="group" aria-label="Demo workflow">
                <button aria-pressed={mode === "b2b"} onClick={() => chooseMode("b2b")}><Layers size={17}/> B2B purchase-to-pay</button>
                <button aria-pressed={mode === "retail"} onClick={() => chooseMode("retail")}><Truck size={17}/> Retail fulfillment</button>
              </div>
              <span className="of-readonly"><LockKeyhole size={14}/> Read-only · Illustrative data</span>
            </div>
            <div className="of-demo-grid">
              <div className="of-demo-steps" role="group" aria-label="Transaction stages">
                {stages.map((item, index) => <button key={item.name} aria-pressed={stage === index} onClick={() => setStage(index)}><span className="of-demo-number" aria-hidden="true">{index < stage ? <Check size={13}/> : index + 1}</span><span>{item.name}</span>{stage === index && <ArrowRight size={15} className="of-demo-arrow" aria-hidden="true"/>}</button>)}
              </div>
              <div className="of-demo-detail" aria-live="polite">
                <div className="of-demo-detail-top"><span>{current.actor}</span><span className="of-demo-status">{current.status}</span></div>
                <h3>{current.title}</h3>
                <p>{current.detail}</p>
                <dl className="of-demo-facts">{current.facts.map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl>
                <div className="of-demo-evidence"><ShieldCheck size={20}/><div><strong>Engineering behind the step</strong><p>{current.evidence}</p></div></div>
                <div className="of-demo-controls">
                  <button className="of-btn of-btn--outline" disabled={stage === 0} onClick={() => setStage(moveDemoStage(mode, stage, -1))}><ArrowLeft size={16}/> Previous</button>
                  <span>Stage {stage + 1} of {stages.length}</span>
                  {stage === stages.length - 1 ? <button className="of-btn of-btn--primary" onClick={() => setStage(0)}>Replay walkthrough</button> : <button className="of-btn of-btn--primary" onClick={() => setStage(moveDemoStage(mode, stage, 1))}>Next stage <ArrowRight size={16}/></button>}
                </div>
              </div>
            </div>
          </div>
        </section>
        <section className="of-product-section" id="orderflow-capabilities" aria-labelledby="capabilities-title">
          <div className="of-section-heading"><div><p className="of-product-eyebrow">Platform capabilities</p><h2 id="capabilities-title">One platform. Two connected workflows.</h2></div><p>From operational order processing to the financial records behind B2B trade.</p></div>
          <div className="of-capability-groups">
            <div className="of-feature-group of-feature-group--business">
              <div className="of-feature-intro">
                <img src="/finance-editorial.webp" loading="lazy" alt="Invoice documents, calculator and payment records"/>
                <div><h3>Business operations & finance</h3><p>From approved purchase to reconciled payment.</p></div>
              </div>
              <div className="of-capability-grid">{[capabilities[0], capabilities[2], capabilities[3], capabilities[4], capabilities[5]].map(({icon: Icon, title, detail}) => <article className="of-capability" key={title}><div className="of-card-icon"><Icon size={21}/></div><div><h3>{title}</h3><p>{detail}</p></div></article>)}</div>
            </div>
            <div className="of-feature-group of-feature-group--retail">
              <div className="of-feature-intro">
                <img src="/warehouse-editorial.webp" loading="lazy" alt="Architectural illustration of a warehouse and dispatch center"/>
                <div><h3>Fulfillment & storefront</h3><p>From product selection through accountable dispatch.</p></div>
              </div>
              <div className="of-capability-grid">{[capabilities[1], capabilities[6], capabilities[7]].map(({icon: Icon, title, detail}) => <article className="of-capability" key={title}><div className="of-card-icon"><Icon size={21}/></div><div><h3>{title}</h3><p>{detail}</p></div></article>)}</div>
            </div>
          </div>
        </section>
        <section className="of-product-section of-product-roles" aria-labelledby="roles-title">
          <div className="of-role-intro"><div><p className="of-product-eyebrow">Role-based workspaces</p><h2 id="roles-title">Different roles. Shared visibility where it matters.</h2><p>Company members have scoped permissions; enrolled businesses share only the purchase contracts and activities they are authorized to see.</p></div><img src="/doorstep-editorial.webp" loading="lazy" alt="Editorial illustration of a delivery reaching a customer" /></div>
          <div className="of-role-grid">{roles.map(({title, detail, icon: Icon}) => <article key={title}><Icon size={23}/><h3>{title}</h3><p>{detail}</p></article>)}</div>
        </section>
        <section className="of-product-section" id="orderflow-architecture" aria-labelledby="architecture-title">
          <div className="of-section-heading"><div><p className="of-product-eyebrow">System architecture</p><h2 id="architecture-title">Built around data integrity.</h2></div><p>Explore the engineering behind the UI, from the authenticated API to transactional processing.</p></div>
          <div className="of-arch">
            <div className="of-arch-layer"><Search size={20}/><strong>React + TypeScript</strong><span>Storefront and company workspaces</span></div>
            <ArrowDownRight size={21} className="of-arch-arrow"/>
            <div className="of-arch-layer"><ShieldCheck size={20}/><strong>FastAPI</strong><span>JWT sessions · Role checks · Workspace scope</span></div>
            <ArrowDownRight size={21} className="of-arch-arrow"/>
            <div className="of-arch-pair"><div className="of-arch-layer"><Workflow size={20}/><strong>Order orchestration</strong><span>Validation · Inventory · Risk · Pricing · Dispatch</span></div><div className="of-arch-layer"><FileCheck2 size={20}/><strong>Procurement & finance</strong><span>State transitions · Invoice match · Settlement · Journal</span></div></div>
            <ArrowDownRight size={21} className="of-arch-arrow"/>
            <div className="of-arch-pair"><div className="of-arch-layer"><LockKeyhole size={20}/><strong>PostgreSQL + Alembic</strong><span>Transactions · Row locks · Private schemas</span></div><div className="of-arch-layer"><Boxes size={20}/><strong>Redis + Celery / Outbox</strong><span>Queued fulfillment supported locally; live checkout runs synchronously</span></div></div>
          </div>
          <div className="of-arch-links"><a href="https://github.com/ayushdwivedi230/OrderFlow" target="_blank" rel="noreferrer">View source code <ArrowUpRight size={16}/></a><a href="https://github.com/ayushdwivedi230/OrderFlow/blob/main/docs/SYSTEM_DESIGN.md" target="_blank" rel="noreferrer">Read system design <ArrowUpRight size={16}/></a><a href="https://ecommerce-backend-2hjr.onrender.com/docs" target="_blank" rel="noreferrer">API documentation <ArrowUpRight size={16}/></a></div>
        </section>
        <section className="of-product-cta">
          <div><h2>Ready to explore the real workspace?</h2><p>Sign in or create an account to use authorized workflows. Financing, payments and carrier dispatch are simulated.</p></div>
          <div className="of-product-actions"><button className="of-btn of-btn--primary" onClick={() => onPortal("company")}>Company workspace <ArrowRight size={17}/></button><button className="of-btn of-btn--outline" onClick={() => onPortal("customer")}>Customer sign in</button></div>
        </section>
      </main>
      <footer className="of-product-footer"><OrderFlowLogo/><span>OrderFlow · E-commerce and B2B operations</span><a href="https://github.com/ayushdwivedi230/OrderFlow" target="_blank" rel="noreferrer">GitHub <ArrowUpRight size={15}/></a></footer>
    </div>
  );
}
