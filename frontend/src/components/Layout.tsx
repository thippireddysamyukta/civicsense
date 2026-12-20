import { AlertTriangle, ShieldCheck, LogOut } from "lucide-react";
import { Link, useLocation } from "react-router-dom";
import { useAuth } from "../features/auth/AuthContext";

export function EmergencyBanner() {
  return (
    <div className="border-b border-amber-200 bg-amber-50 px-4 py-2 text-xs text-amber-900">
      <div className="mx-auto flex max-w-6xl items-center gap-2">
        <AlertTriangle className="h-3.5 w-3.5 shrink-0 text-amber-600" />
        <span>
          <strong>Non-emergency demo portal:</strong> For immediate life-safety, fire, or medical
          emergencies, contact local emergency services directly. This MVP does not dispatch
          municipal crews.
        </span>
      </div>
    </div>
  );
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const { user, logout } = useAuth();
  const location = useLocation();
  const isAdmin = location.pathname.startsWith("/admin");

  return (
    <div className="flex min-h-screen flex-col">
      <header className="sticky top-0 z-30 border-b border-slate-700/40 bg-slatecore-900 text-white shadow-sm">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3">
          <Link to="/" className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-civic-500 font-bold text-white shadow-sm">
              CS
            </div>
            <div>
              <div className="text-base font-semibold leading-tight tracking-tight">CivicSense</div>
              <div className="text-[11px] text-teal-200/80">Smart Civic Issue Triage</div>
            </div>
          </Link>

          <nav className="flex items-center gap-2 text-sm">
            <Link
              to="/"
              className={`rounded-lg px-3 py-1.5 font-medium transition ${
                location.pathname === "/" ? "bg-white/15 text-white" : "text-slate-200 hover:bg-white/10"
              }`}
            >
              Report
            </Link>
            <Link
              to="/track"
              className={`rounded-lg px-3 py-1.5 font-medium transition ${
                location.pathname.startsWith("/track")
                  ? "bg-white/15 text-white"
                  : "text-slate-200 hover:bg-white/10"
              }`}
            >
              Track Ticket
            </Link>
            <Link
              to="/admin"
              className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 font-medium transition ${
                isAdmin ? "bg-civic-500 text-white" : "text-slate-200 hover:bg-white/10"
              }`}
            >
              <ShieldCheck className="h-4 w-4" />
              Admin Demo
            </Link>
            {user && (
              <button
                onClick={logout}
                className="ml-1 inline-flex items-center gap-1 rounded-lg border border-white/20 px-2.5 py-1.5 text-xs text-slate-100 hover:bg-white/10"
                title="Sign out"
              >
                <LogOut className="h-3.5 w-3.5" />
                Sign out
              </button>
            )}
          </nav>
        </div>
      </header>

      <EmergencyBanner />

      <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-6">{children}</main>

      <footer className="border-t border-slate-200 bg-white px-4 py-4 text-center text-xs text-slate-500">
        CivicSense MVP · Map data ©{" "}
        <a
          href="https://www.openstreetmap.org/copyright"
          target="_blank"
          rel="noreferrer"
          className="underline hover:text-slate-700"
        >
          OpenStreetMap
        </a>{" "}
        contributors · Simulated municipal operations (no live government submission).
      </footer>
    </div>
  );
}
