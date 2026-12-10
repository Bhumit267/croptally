"use client";

import { useEffect, useState, type FormEvent } from "react";
import { createClient, type Session } from "@supabase/supabase-js";
import { dateLabel, request, rupees } from "./data";
import { Notice } from "./notice";

const authUrl = process.env.NEXT_PUBLIC_SUPABASE_URL;
const authKey = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY;
const auth = authUrl && authKey ? createClient(authUrl, authKey) : null;
type Run = { id: number; source: string; started_at: string; status: string; counts: Record<string, number>; error: string | null };
type Health = { runs: Run[]; last_success: string | null; models: {as_of: string; model: string; predictions: number; mean_mae: string}[] };

export function AccountPanel() {
  const [session, setSession] = useState<Session | null>(null);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [register, setRegister] = useState(false);
  const [status, setStatus] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [role, setRole] = useState("");
  const [health, setHealth] = useState<Health>();

  useEffect(() => {
    const subscription = auth?.auth.onAuthStateChange((_event, next) => setSession(next)).data.subscription;
    return () => subscription?.unsubscribe();
  }, []);

  useEffect(() => {
    if (!session) return;
    const controller = new AbortController();
    const init = { signal: controller.signal, headers: { authorization: `Bearer ${session.access_token}` } };
    request<{role: string}>("account", init).then(user => {
      setRole(user.role);
      if (user.role === "admin") return request<Health>("admin/health", init).then(setHealth);
    }).catch(failure => { if (!controller.signal.aborted) setError(failure.message); });
    return () => controller.abort();
  }, [session]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!auth) return;
    setError(""); setStatus(""); setBusy(true);
    try {
      if (register) {
        const result = await auth.auth.signUp({ email, password, options: { emailRedirectTo: `${window.location.origin}/account` } });
        if (result.error) throw result.error;
        if (!result.data.session) setStatus("Check your inbox to confirm your email address.");
      } else {
        const result = await auth.auth.signInWithPassword({ email, password });
        if (result.error) throw result.error;
      }
    } catch (failure) { setError(failure instanceof Error ? failure.message : "Sign-in failed."); }
    finally { setBusy(false); }
  }

  return <>
    <div className="page-intro"><div><h1>Account</h1><p>Manage access to the CropTally workspace.</p></div></div>
    {!auth ? <Notice>Account sign-in is unavailable on this instance. Market tools are open to visitors.</Notice> :
      <section className="panel account-panel">{session ? <>
        <div className="panel-head"><div><h2>Signed in</h2><p>{session.user.email} {role && `· ${role}`}</p></div>
          <button className="button secondary" type="button" onClick={async () => {
            const result = await auth.auth.signOut();
            if (result.error) setError(result.error.message);
            else { setRole(""); setHealth(undefined); setPassword(""); setError(""); }
          }}>Sign out</button></div>
      </> : <><div className="panel-head"><div><h2>{register ? "Create an account" : "Sign in"}</h2></div></div>
        <form className="account-form" onSubmit={submit}><label>Email<input type="email" autoComplete="email" value={email} onChange={e => setEmail(e.target.value)} required /></label>
          <label>Password<input type="password" minLength={register ? 8 : undefined} autoComplete={register ? "new-password" : "current-password"} value={password} onChange={e => setPassword(e.target.value)} required /></label>
          <div className="scenario-actions"><button className="button primary" disabled={busy}>{register ? "Register" : "Sign in"}</button>
            <button className="button secondary" type="button" onClick={() => { setRegister(!register); setError(""); }}>{register ? "Use an existing account" : "Create an account"}</button></div></form>
      </>}{status && <Notice>{status}</Notice>}{error && <Notice error>{error}</Notice>}</section>}
    {session && role === "admin" && health && <section className="panel">
      <div className="panel-head"><div><h2>Data and model health</h2><p>Last successful import · {dateLabel(health.last_success, true)}</p></div></div>
      <div className="table-scroll"><table><thead><tr><th>Run</th><th>Source</th><th>Date</th><th>Status</th><th>Accepted</th><th>Rejected</th><th>Detail</th></tr></thead>
        <tbody>{health.runs.map(run => <tr key={run.id}><td>{run.id}</td><td>{run.source}</td><td>{dateLabel(run.started_at, true)}</td><td>{run.status}</td><td>{run.counts.accepted ?? "—"}</td><td>{run.counts.rejected ?? "—"}</td><td>{run.error ?? "—"}</td></tr>)}</tbody></table></div>
      <div className="table-scroll"><table><thead><tr><th>Cutoff</th><th>Model</th><th>Forecasts</th><th>Mean holdout MAE</th></tr></thead>
        <tbody>{health.models.map(model => <tr key={`${model.as_of}-${model.model}`}><td>{dateLabel(model.as_of, true)}</td><td>{model.model}</td><td>{model.predictions}</td><td>{rupees(model.mean_mae, 2)}</td></tr>)}</tbody></table></div>
    </section>}
  </>;
}
