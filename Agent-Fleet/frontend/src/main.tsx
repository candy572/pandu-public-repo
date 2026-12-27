import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter, NavLink, Route, Routes } from "react-router-dom";

import AgentDetailPage from "./pages/AgentDetail";
import DashboardPage from "./pages/Dashboard";
import DataQualityPage from "./pages/DataQuality";
import ImportPage from "./pages/Import";
import RegisterPage from "./pages/Register";
import ReviewQueuePage from "./pages/ReviewQueue";
import "./styles.css";

const NAV = [
  ["/", "Dashboard"],
  ["/register", "Register"],
  ["/queue", "Review queue"],
  ["/data-quality", "Data quality"],
  ["/import", "Import"],
];

function App() {
  return (
    <BrowserRouter>
      <header className="topbar">
        <span className="brand">Fleetwatch</span>
        <nav>
          {NAV.map(([to, label]) => (
            <NavLink key={to} to={to} end={to === "/"}>
              {label}
            </NavLink>
          ))}
        </nav>
      </header>
      <main>
        <Routes>
          <Route path="/" element={<DashboardPage />} />
          <Route path="/register" element={<RegisterPage />} />
          <Route path="/agents/:agentId" element={<AgentDetailPage />} />
          <Route path="/queue" element={<ReviewQueuePage />} />
          <Route path="/data-quality" element={<DataQualityPage />} />
          <Route path="/import" element={<ImportPage />} />
          <Route path="*" element={<p>Page not found.</p>} />
        </Routes>
      </main>
    </BrowserRouter>
  );
}

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
);
