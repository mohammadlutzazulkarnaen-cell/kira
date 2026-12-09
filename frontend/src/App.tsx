import { HashRouter, Navigate, Route, Routes } from "react-router-dom";
import { useAgent } from "./hooks/useAgent";
import { Header } from "./components/Header";
import { Watermark } from "./components/Watermark";
import { ConfirmDialog } from "./components/ConfirmDialog";
import { Dashboard } from "./pages/Dashboard";
import { SettingsPage } from "./pages/Settings";

export default function App() {
  const agent = useAgent();

  return (
    <HashRouter>
      <div className="flex min-h-screen flex-col bg-kira-black">
        <Header agent={agent} />
        <main className="flex-1">
          <Routes>
            <Route path="/" element={<Dashboard agent={agent} />} />
            <Route path="/settings" element={<SettingsPage agent={agent} />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </main>
        <ConfirmDialog pending={agent.pendingConfirm} onConfirm={() => void agent.confirm()} onDeny={() => void agent.deny()} />
        <Watermark />
      </div>
    </HashRouter>
  );
}
