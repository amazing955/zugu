import React from "react";
import ReactDOM from "react-dom/client";
import App from "./App";
import "./theme/index.css";
import { AuthProvider } from "./context/AuthContext";
import { AdminApp } from "./Admin/AdminApp";

const isAdminPath = window.location.pathname.startsWith("/admin");

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    {isAdminPath ? (
      <AdminApp />
    ) : (
      <AuthProvider>
        <App />
      </AuthProvider>
    )}
  </React.StrictMode>,
);
