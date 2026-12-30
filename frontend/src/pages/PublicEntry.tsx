import { useState, type FormEvent } from "react";
import { ArrowLeft, ArrowRight, Box, Check, Eye, EyeOff, PackageCheck, ScanLine, Truck } from "lucide-react";
import { loginAccount, registerAccount } from "../api";
import { apiConfiguration } from "../api/config";
import { OrderFlowLogo } from "../components/layout/OrderFlowLogo";
import type { AuthSession } from "../types";

export type Portal = "company" | "customer";
const warehouseImage = "/procurement-editorial.webp";
const journey = [
  { name: "Receive", detail: "Capture an order and check its details before work starts.", icon: ScanLine },
  { name: "Reserve", detail: "Hold available stock against the confirmed order.", icon: Box },
  { name: "Review", detail: "Route flagged orders to an authorized reviewer.", icon: PackageCheck },
  { name: "Dispatch", detail: "Record dispatch and share the confirmed status with the customer.", icon: Truck },
];

export { ProductLanding as PublicLanding } from "./ProductLanding";

export function AccessPage({ portal, onPortal, onAuthenticated }: {
  portal: Portal;
  onPortal: (portal: Portal) => void;
  onAuthenticated: (session: AuthSession) => void;
}) {
  const [mode, setMode] = useState<"login" | "register" | "recovery">("login");
  const [shown, setShown] = useState(false);
  const [error, setError] = useState("");
  const [pending, setPending] = useState(false);
  const registering = mode === "register";
  const title = mode === "recovery" ? "Reset your password" : registering ? (portal === "company" ? "Create your company account" : "Create a customer account") : portal === "company" ? "Sign in to your workspace" : "Sign in to track your orders";

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending) return;
    const fields = new FormData(event.currentTarget);
    const email = String(fields.get("email")).trim();
    const password = String(fields.get("password"));
    setPending(true);
    setError("");
    try {
      const session = registering
        ? await registerAccount(email, String(fields.get("name")).trim(), password)
        : await loginAccount(email, password);
      onAuthenticated(session);
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "Unable to sign in. Try again.");
    } finally {
      setPending(false);
    }
  }

  return (
    <main className="of-access">
      <section className="of-access__art">
        <a href="#/" aria-label="OrderFlow home"><OrderFlowLogo /></a>
        <div><h2>{portal === "company" ? <>From purchase<br />to payment.</> : <>From shelf<br />to doorstep.</>}</h2><p>{portal === "company" ? "Manage purchasing, fulfillment and finance in one workspace." : "Follow the work behind every delivery."}</p></div>
        <img src={portal === "company" ? warehouseImage : "/doorstep-editorial.webp"} alt="" fetchPriority="high" />
        <ol aria-label="Fulfillment stages">{journey.map(({ name }) => <li key={name}><Check size={13} /> {name}</li>)}</ol>
      </section>
      <section className="of-access__form">
        <a className="of-back" href="#/"><ArrowLeft size={16} /> Back to home</a>
        <div className="of-access__fields">
          <div className="of-switch" aria-label="Portal" role="group">
            {(["company", "customer"] as const).map((name) => (
              <button key={name} aria-pressed={name === portal} onClick={() => onPortal(name)}>{name === "company" ? "Company" : "Customer"}</button>
            ))}
          </div>
          <h1>{title}</h1>
          {mode === "recovery" ? (
            <div className="of-form">
              <p>Ask your workspace administrator for a secure, single-use password reset link.</p>
              <button type="button" className="of-btn of-btn--outline" onClick={() => setMode("login")}>Back to sign in</button>
            </div>
          ) : (
            <form className="of-form" onSubmit={submit}>
              {registering && <label>Full name<input name="name" autoComplete="name" minLength={2} maxLength={120} required /></label>}
              <label>Email address<input name="email" type="email" autoComplete="username" required /></label>
              <label>Password
                <span className="of-password">
                  <input name="password" type={shown ? "text" : "password"} minLength={registering ? 15 : undefined} maxLength={128} autoComplete={registering ? "new-password" : "current-password"} required />
                  <button type="button" onClick={() => setShown((value) => !value)} aria-label={shown ? "Hide password" : "Show password"}>{shown ? <EyeOff size={17} /> : <Eye size={17} />}</button>
                </span>
              </label>
              {registering && <small>Use at least 15 characters.</small>}
              {!registering && <button className="of-text-action" type="button" onClick={() => setMode("recovery")}>Forgot password?</button>}
              {(error || apiConfiguration.problem) && <p className="of-form__error" role="alert">{error || apiConfiguration.problem}</p>}
              <button className="of-btn of-btn--primary of-form__submit" disabled={pending || Boolean(apiConfiguration.problem)}>{pending ? "Please wait…" : registering ? "Create account" : "Sign in"} <ArrowRight size={17} /></button>
            </form>
          )}
          {mode !== "recovery" && (
            <button className="of-text-action" type="button" onClick={() => { setError(""); setMode(registering ? "login" : "register"); }}>{registering ? "Already have an account? Sign in" : portal === "company" ? "New to OrderFlow? Create an account" : "New customer? Create an account"}</button>
          )}

        </div>
      </section>
    </main>
  );
}
