
import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import { GoogleOAuthProvider } from "@react-oauth/google";

import "./app/styles/theme.css";
import "./app/styles/index.css";
import App from "./app/App";
import { AuthProvider } from "./features/auth/AuthContext";
import { PermissionProvider } from "./features/authorization/PermissionContext";

import "./shared/components/controls.css";
import "./app/styles/pages.css";
import ThemeSwitch from "./app/ThemeSwitch";

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <BrowserRouter>
    <GoogleOAuthProvider
      clientId={import.meta.env.VITE_GOOGLE_CLIENT_ID}
  >
      <AuthProvider>
        <PermissionProvider>
          <ThemeSwitch placement="guest" />
          <App />
        </PermissionProvider>
      </AuthProvider>
      </GoogleOAuthProvider>
    </BrowserRouter>
  </React.StrictMode>,
);
