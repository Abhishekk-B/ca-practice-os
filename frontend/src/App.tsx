import type { ReactNode } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";

import { LoadingSkeleton } from "@/components/ui/Primitives";
import { LoginPage } from "@/features/auth/LoginPage";
import { useAuthBootstrap } from "@/features/auth/useAuthBootstrap";
import { DashboardHomePage } from "@/features/dashboard/DashboardHomePage";
import { DashboardLayout } from "@/features/dashboard/DashboardLayout";
import { BillingPage } from "@/features/dashboard/billing/BillingPage";
import { AssistantPage } from "@/features/dashboard/assistant/AssistantPage";
import { ClientsPage } from "@/features/dashboard/clients/ClientsPage";
import { ComplianceCalendarPage } from "@/features/dashboard/compliance/ComplianceCalendarPage";
import { DocumentVaultPage } from "@/features/dashboard/documents/DocumentVaultPage";
import { DocumentsIndexPage } from "@/features/dashboard/documents/DocumentsIndexPage";
import { GSTReconPage } from "@/features/dashboard/gst_recon/GSTReconPage";
import { InvoiceHITLPage } from "@/features/dashboard/invoice_ai/InvoiceHITLPage";
import { ServicesPage } from "@/features/dashboard/services/ServicesPage";
import { TaskBoardPage } from "@/features/dashboard/tasks/TaskBoardPage";
import { PortalAssistantPage } from "@/features/portal/PortalAssistantPage";
import { PortalBillingPage } from "@/features/portal/PortalBillingPage";
import { PortalDocumentsPage } from "@/features/portal/PortalDocumentsPage";
import { PortalHomePage } from "@/features/portal/PortalHomePage";
import { PortalLayout } from "@/features/portal/PortalLayout";
import { PortalTasksPage } from "@/features/portal/PortalTasksPage";
import { PublicHomePage } from "@/features/public/PublicHomePage";
import { PublicLayout } from "@/features/public/PublicLayout";
import { useAuthStore } from "@/stores/authStore";

interface ProtectedRouteProps {
  children: ReactNode;
  requireScope: "staff" | "client";
}

function ProtectedRoute({ children, requireScope }: ProtectedRouteProps) {
  const user = useAuthStore((state) => state.user);
  const isBootstrapping = useAuthStore((state) => state.isBootstrapping);

  if (isBootstrapping) {
    return (
      <div className="mx-auto max-w-4xl space-y-4 p-8">
        <LoadingSkeleton className="h-10 w-1/3" />
        <LoadingSkeleton className="h-32 w-full" />
      </div>
    );
  }

  if (!user) {
    return <Navigate to="/login" replace />;
  }
  if (requireScope === "staff" && !user.is_ca_staff) {
    return <Navigate to="/portal" replace />;
  }
  if (requireScope === "client" && !user.is_client_user) {
    return <Navigate to="/dashboard" replace />;
  }
  return <>{children}</>;
}

function AppRoutes() {
  useAuthBootstrap();

  return (
    <Routes>
      {/* 1. Public CA Portfolio */}
      <Route element={<PublicLayout />}>
        <Route path="/" element={<PublicHomePage />} />
      </Route>

      {/* Auth */}
      <Route path="/login" element={<LoginPage />} />

      {/* 2. CA Staff Dashboard */}
      <Route
        path="/dashboard"
        element={
          <ProtectedRoute requireScope="staff">
            <DashboardLayout />
          </ProtectedRoute>
        }
      >
        <Route index element={<DashboardHomePage />} />
        <Route path="clients" element={<ClientsPage />} />
        <Route path="clients/:clientId/documents" element={<DocumentVaultPage />} />
        <Route path="clients/:clientId/gst-recon" element={<GSTReconPage />} />
        <Route path="clients/:clientId/invoices" element={<InvoiceHITLPage />} />
        <Route path="clients/:clientId/assistant" element={<AssistantPage />} />
        <Route path="services" element={<ServicesPage />} />
        <Route path="compliance" element={<ComplianceCalendarPage />} />
        <Route path="tasks" element={<TaskBoardPage />} />
        <Route path="documents" element={<DocumentsIndexPage />} />
        <Route path="billing" element={<BillingPage />} />
      </Route>

      {/* 3. Client Portal */}
      <Route
        path="/portal"
        element={
          <ProtectedRoute requireScope="client">
            <PortalLayout />
          </ProtectedRoute>
        }
      >
        <Route index element={<PortalHomePage />} />
        <Route path="documents" element={<PortalDocumentsPage />} />
        <Route path="tasks" element={<PortalTasksPage />} />
        <Route path="billing" element={<PortalBillingPage />} />
        <Route path="assistant" element={<PortalAssistantPage />} />
      </Route>

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

export function App() {
  return (
    <BrowserRouter>
      <AppRoutes />
    </BrowserRouter>
  );
}

export default App;
