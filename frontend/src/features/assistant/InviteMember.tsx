import { useState } from "react";
import { Link } from "react-router-dom";
import api from "../../shared/api/axios";

type Role = { id: number; name: string };
type Preview = { email: string; role: string; company: string; challenge: string };

// Not shown until actions are approved (Phase 7, PULSE_AI_WRITES).
export default function InviteMember({ text }: { text: string }) {
  const [email, setEmail] = useState(text.match(/[^\s<>@]+@[^\s<>@]+\.[a-zA-Z]{2,}/)?.[0] ?? "");
  const [roles, setRoles] = useState<Role[]>([]);
  const [roleId, setRoleId] = useState(0);
  const [preview, setPreview] = useState<Preview>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [receipt, setReceipt] = useState("");

  async function act(step: "roles" | "prepare" | "confirm") {
    if (busy) return;
    setBusy(true);
    setError("");
    try {
      const { data } = await api.post("/assistant/invitations/" + (step === "confirm" ? "confirm" : "prepare") + "/",
        step === "roles" ? {} : { email, roleId, challenge: preview?.challenge });
      if (step === "roles") {
        setRoles(data.roles);
        if (!data.roles.length) setError("No eligible custom roles are available.");
      } else if (step === "prepare") {
        setPreview(data);
      } else {
        setReceipt(data.message);
        setPreview(undefined);
      }
    } catch (failure) {
      const response = (failure as { response?: { status: number; data: { email?: string[] | string } } }).response;
      const reason = response?.data?.email;
      if (response?.status === 400 || response?.status === 403 || response?.status === 404) {
        setPreview(undefined);
        setRoles([]);
        setRoleId(0);
        setError((Array.isArray(reason) ? reason[0] : reason) || "Check your access and refresh the invitation details.");
      } else {
        setError(step === "confirm" ? "Check Users → Invitations before retrying. The invitation may already exist." : "Please try again.");
      }
    } finally {
      setBusy(false);
    }
  }

  if (receipt) return <p role="status">{receipt} <Link to="/users">Open Users</Link></p>;
  return <div className="pulse-invite">
    {preview ? <>
      <strong>Invite {preview.email} to {preview.company}?</strong>
      <span>Role · {preview.role} (ID {roleId})</span>
      <button disabled={busy} onClick={() => void act("confirm")}>Confirm and send invitation</button>
      <button disabled={busy} onClick={() => setPreview(undefined)}>Edit</button>
    </> : <>
      <label>Email address<input type="email" value={email} disabled={busy}
        onChange={event => setEmail(event.target.value)} /></label>
      {roles.length > 0 && <label>Assign role<select disabled={busy} value={roleId} onChange={event => setRoleId(Number(event.target.value))}>
        <option value={0}>Choose a role</option>
        {roles.map(role => <option key={role.id} value={role.id}>{role.name} (ID {role.id})</option>)}
      </select></label>}
      <button disabled={busy || !email.trim() || (!!roles.length && !roleId)}
        onClick={() => void act(roles.length ? "prepare" : "roles")}>{roles.length ? "Review invitation" : "Choose role"}</button>
    </>}
    <button disabled={busy} onClick={() => setReceipt("Invitation cancelled.")}>Cancel</button>
    {error && <p role="alert">{error}</p>}
  </div>;
}
