import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AppShell } from "./components/Layout";
import { AuthProvider, useAuth } from "./features/auth/AuthContext";
import { AdminLoginPage } from "./features/auth/AdminLoginPage";
import { CitizenHomePage } from "./features/citizen/CitizenHomePage";
import { TrackTicketPage } from "./features/citizen/TrackTicketPage";
import { AdminDashboardPage } from "./features/admin/AdminDashboardPage";
import { TicketDetailPage } from "./features/admin/TicketDetailPage";

function RequireAdmin({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();
  if (loading) {
    return <div className="py-12 text-center text-sm text-slate-500">Checking session...</div>;
  }
  if (!user) return <Navigate to="/admin/login" replace />;
  return <>{children}</>;
}

export function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <AppShell>
          <Routes>
            <Route path="/" element={<CitizenHomePage />} />
            <Route path="/track" element={<TrackTicketPage />} />
            <Route path="/track/:ticketCode" element={<TrackTicketPage />} />
            <Route path="/admin/login" element={<AdminLoginPage />} />
            <Route
              path="/admin"
              element={
                <RequireAdmin>
                  <AdminDashboardPage />
                </RequireAdmin>
              }
            />
            <Route
              path="/admin/reports/:id"
              element={
                <RequireAdmin>
                  <TicketDetailPage />
                </RequireAdmin>
              }
            />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </AppShell>
      </BrowserRouter>
    </AuthProvider>
  );
}

export default App;
