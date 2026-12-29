import { FormEvent, useEffect, useState } from "react";
import {
  createShare, CreatedShare, deleteFile, downloadFile, getMe, listFiles, listShares,
  downloadSharedFile, login, logout, register, revokeShare, Share, StoredFile, uploadFile, User,
} from "./api";

type AuthMode = "login" | "register";

function formatBytes(bytes: number) {
  return bytes < 1024 ? `${bytes} B` : `${(bytes / 1024 / 1024).toFixed(2)} MB`;
}

function formatDate(value: string) {
  return new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }).format(new Date(value));
}

export function App() {
  const publicShareToken = window.location.pathname.startsWith("/share/")
    ? decodeURIComponent(window.location.pathname.slice("/share/".length))
    : "";
  if (publicShareToken) return <PublicShareScreen token={publicShareToken} />;

  const [token, setToken] = useState(() => sessionStorage.getItem("securedrop_token"));
  const [user, setUser] = useState<User | null>(null);
  const [files, setFiles] = useState<StoredFile[]>([]);
  const [shares, setShares] = useState<Share[]>([]);
  const [newShare, setNewShare] = useState<CreatedShare | null>(null);
  const [shareTarget, setShareTarget] = useState<number | null>(null);
  const [sharePassword, setSharePassword] = useState("");
  const [shareBusy, setShareBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  async function refresh(currentToken: string) {
    const [currentUser, currentFiles, currentShares] = await Promise.all([
      getMe(currentToken), listFiles(currentToken), listShares(currentToken),
    ]);
    setUser(currentUser); setFiles(currentFiles); setShares(currentShares);
  }

  useEffect(() => {
    if (!token) return;
    refresh(token).catch((reason: Error) => {
      sessionStorage.removeItem("securedrop_token"); setToken(null); setError(reason.message);
    });
  }, [token]);

  async function handleAuth(email: string, password: string, mode: AuthMode) {
    setError("");
    try {
      if (mode === "register") await register(email, password);
      const response = await login(email, password);
      sessionStorage.setItem("securedrop_token", response.access_token); setToken(response.access_token);
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Authentication failed"); }
  }

  async function handleLogout() {
    if (token) await logout(token).catch(() => undefined);
    sessionStorage.removeItem("securedrop_token"); setToken(null); setUser(null); setFiles([]); setShares([]);
  }

  async function handleUpload(file: File) {
    if (!token) return;
    setError(""); setNotice("");
    try { await uploadFile(token, file); await refresh(token); setNotice(`${file.name} uploaded securely.`); }
    catch (reason) { setError(reason instanceof Error ? reason.message : "Upload failed"); }
  }

  async function handleDelete(file: StoredFile) {
    if (!token || !window.confirm(`Delete ${file.original_name}?`)) return;
    await deleteFile(token, file.id); await refresh(token); setNotice("File deleted.");
  }

  async function handleDownload(file: StoredFile) {
    if (!token) return;
    try { await downloadFile(token, file.id, file.original_name); }
    catch (reason) { setError(reason instanceof Error ? reason.message : "Download failed"); }
  }

  async function handleCreateShare(file: StoredFile, password: string) {
    if (!token) return;
    if (password && password.length < 12) { setError("Share passwords must contain at least 12 characters."); return; }
    setShareBusy(true);
    try {
      const created = await createShare(token, { file_id: file.id, expires_in_seconds: 86400, ...(password ? { password } : {}) });
      setNewShare(created); setShareTarget(null); setSharePassword(""); await refresh(token);
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Could not create share"); }
    finally { setShareBusy(false); }
  }

  async function handleRevoke(share: Share) {
    if (!token || !window.confirm("Revoke this share link?")) return;
    await revokeShare(token, share.id); await refresh(token); setNotice("Share link revoked.");
  }

  if (!token || !user) return <AuthScreen error={error} onSubmit={handleAuth} />;

  return (
    <main className="app-shell">
      <header className="topbar">
        <div><p className="eyebrow">SECUREDROP</p><h1>Controlled file sharing</h1></div>
        <div className="account"><span>{user.email}</span><button className="button secondary" onClick={handleLogout}>Log out</button></div>
      </header>
      {error && <p className="alert error">{error}</p>}
      {notice && <p className="alert success">{notice}</p>}
      {newShare && <section className="panel share-result">
        <div><p className="eyebrow">SHARE CREATED</p><h2>Keep this link private</h2><p>This raw token is shown only once. Copy it before closing this message.</p></div>
        <code>{`${window.location.origin}/share/${newShare.token}`}</code>
        <button className="button secondary" onClick={() => navigator.clipboard.writeText(newShare.token)}>Copy token</button>
      </section>}
      <section className="panel upload-panel">
        <div><p className="eyebrow">PRIVATE STORAGE</p><h2>Upload a file</h2><p>Only PDF, PNG, JPEG, and plain-text files up to 10 MB are accepted locally.</p></div>
        <label className="upload-button button">Choose file<input type="file" accept="application/pdf,image/png,image/jpeg,text/plain" onChange={(event) => { const file = event.target.files?.[0]; if (file) void handleUpload(file); event.currentTarget.value = ""; }} /></label>
      </section>
      <section className="panel">
        <div className="section-heading"><div><p className="eyebrow">YOUR FILES</p><h2>Files</h2></div><span>{files.length} total</span></div>
        {files.length === 0 ? <p className="empty">No files yet. Upload one to begin.</p> : <div className="file-list">{files.map((file) => <article className="file-row" key={file.id}>
          <div><strong>{file.original_name}</strong><span>{formatBytes(file.size_bytes)} · {formatDate(file.created_at)}</span></div>
          <div className="row-actions"><button className="button secondary" onClick={() => void handleDownload(file)}>Download</button><button className="button secondary" onClick={() => { setShareTarget(file.id); setError(""); }}>Share</button><button className="button danger" onClick={() => void handleDelete(file)}>Delete</button></div>
          {shareTarget === file.id && <form className="share-form" onSubmit={(event) => { event.preventDefault(); void handleCreateShare(file, sharePassword); }}>
            <label>Optional password (12+ characters)<input type="password" value={sharePassword} onChange={(event) => setSharePassword(event.target.value)} placeholder="Leave blank for link-only access" /></label>
            <div className="row-actions"><button className="button primary" type="submit" disabled={shareBusy}>{shareBusy ? "Creating…" : "Create link"}</button><button className="button secondary" type="button" onClick={() => { setShareTarget(null); setSharePassword(""); }}>Cancel</button></div>
          </form>}
        </article>)}</div>}
      </section>
      <section className="panel">
        <div className="section-heading"><div><p className="eyebrow">ACCESS CONTROL</p><h2>Share links</h2></div><span>{shares.length} total</span></div>
        {shares.length === 0 ? <p className="empty">No share links created yet.</p> : <div className="file-list">{shares.map((share) => <article className="file-row" key={share.id}>
          <div><strong>File #{share.file_id}</strong><span>Expires {formatDate(share.expires_at)} · {share.download_count} downloads</span></div>
          {share.revoked_at ? <span className="badge revoked">Revoked</span> : <button className="button danger" onClick={() => void handleRevoke(share)}>Revoke</button>}
        </article>)}</div>}
      </section>
    </main>
  );
}

function PublicShareScreen({ token }: { token: string }) {
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setError(""); setBusy(true);
    try { await downloadSharedFile(token, password); }
    catch (reason) { setError(reason instanceof Error ? reason.message : "Download failed"); }
    finally { setBusy(false); }
  }

  return <main className="auth-shell"><section className="auth-card">
    <p className="eyebrow">SECUREDROP / SHARED FILE</p>
    <h1>Download a shared file.</h1>
    <p className="lead">This link is controlled by its owner and may expire or be revoked.</p>
    {error && <p className="alert error">{error}</p>}
    <form onSubmit={submit}>
      <label>Share password (if required)<input type="password" value={password} onChange={(event) => setPassword(event.target.value)} placeholder="Leave blank if no password was set" /></label>
      <button className="button primary" type="submit" disabled={busy}>{busy ? "Checking link…" : "Download file"}</button>
    </form>
  </section></main>;
}

function AuthScreen({ error, onSubmit }: { error: string; onSubmit: (email: string, password: string, mode: AuthMode) => Promise<void> }) {
  const [mode, setMode] = useState<AuthMode>("login"); const [email, setEmail] = useState(""); const [password, setPassword] = useState("");
  function submit(event: FormEvent) { event.preventDefault(); void onSubmit(email, password, mode); }
  return <main className="auth-shell"><section className="auth-card">
    <p className="eyebrow">SECUREDROP / LOCAL</p><h1>{mode === "login" ? "Welcome back." : "Create your workspace."}</h1>
    <p className="lead">Share files with explicit controls, expiring access, and an audit trail.</p>
    {error && <p className="alert error">{error}</p>}
    <form onSubmit={submit}><label>Email<input type="email" required value={email} onChange={(event) => setEmail(event.target.value)} /></label><label>Password<input type="password" required minLength={mode === "register" ? 12 : 1} value={password} onChange={(event) => setPassword(event.target.value)} /></label><button className="button primary" type="submit">{mode === "login" ? "Log in" : "Register"}</button></form>
    <button className="text-button" onClick={() => setMode(mode === "login" ? "register" : "login")}>{mode === "login" ? "Need an account? Register" : "Already registered? Log in"}</button>
  </section></main>;
}
