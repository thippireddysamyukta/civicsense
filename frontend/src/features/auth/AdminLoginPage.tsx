import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { AlertCircle, ShieldCheck } from "lucide-react";
import { ApiError } from "../../api/client";
import { useAuth } from "./AuthContext";

export function AdminLoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await login(email.trim(), password);
      navigate("/admin");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Sign-in failed.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="mx-auto mt-6 max-w-md rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
      <div className="flex items-center gap-2.5">
        <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-slatecore-900 text-teal-300">
          <ShieldCheck className="h-5 w-5" />
        </div>
        <div>
          <h1 className="text-lg font-bold text-slatecore-900">Admin Operations Portal</h1>
          <p className="text-xs text-slate-500">Simulated municipal demo login</p>
        </div>
      </div>

      <p className="mt-4 rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs text-slate-600">
        Credentials are never hardcoded in the app. Use the{" "}
        <code className="rounded bg-slate-200 px-1 py-0.5 font-mono text-[11px]">
          SEED_ADMIN_EMAIL
        </code>{" "}
        and{" "}
        <code className="rounded bg-slate-200 px-1 py-0.5 font-mono text-[11px]">
          SEED_ADMIN_PASSWORD
        </code>{" "}
        configured in your local <code className="font-mono">.env</code> file.
      </p>

      <form onSubmit={handleSubmit} className="mt-5 space-y-4">
        <div>
          <label className="mb-1 block text-xs font-semibold text-slate-700">Email</label>
          <input
            type="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="admin@civicsense.local"
            className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm outline-none focus:border-civic-500 focus:ring-2 focus:ring-civic-500/20"
          />
        </div>
        <div>
          <label className="mb-1 block text-xs font-semibold text-slate-700">Password</label>
          <input
            type="password"
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="Enter password"
            className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm outline-none focus:border-civic-500 focus:ring-2 focus:ring-civic-500/20"
          />
        </div>

        {error && (
          <div className="flex items-center gap-2 rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800">
            <AlertCircle className="h-4 w-4 shrink-0" />
            {error}
          </div>
        )}

        <button
          type="submit"
          disabled={busy}
          className="w-full rounded-xl bg-slatecore-900 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-slatecore-800 disabled:opacity-60"
        >
          {busy ? "Signing in..." : "Sign in to Demo Admin Portal"}
        </button>
      </form>
    </div>
  );
}
