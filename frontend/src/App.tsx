import { Navigate, Route, Routes } from "react-router-dom";
import { NavBar } from "@/components/NavBar";
import { ClientsPage } from "@/pages/ClientsPage";
import { EmployeesPage } from "@/pages/EmployeesPage";
import { TemplatesPage } from "@/pages/TemplatesPage";
import { TemplatePrepPage } from "@/pages/TemplatePrepPage";
import { BatchBuilderPage } from "@/pages/BatchBuilderPage";
import { BatchStatusPage } from "@/pages/BatchStatusPage";

export default function App() {
  return (
    <div className="min-h-full flex flex-col">
      <NavBar />
      <main className="mx-auto max-w-6xl w-full px-4 py-6 flex-1">
        <Routes>
          <Route path="/" element={<Navigate to="/clients" replace />} />
          <Route path="/clients" element={<ClientsPage />} />
          <Route path="/employees" element={<EmployeesPage />} />
          <Route path="/templates" element={<TemplatesPage />} />
          <Route path="/templates/:templateId/prep" element={<TemplatePrepPage />} />
          <Route path="/batches" element={<BatchBuilderPage />} />
          <Route path="/batches/:batchId" element={<BatchStatusPage />} />
        </Routes>
      </main>
    </div>
  );
}
