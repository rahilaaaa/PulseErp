
import axios from "axios";
import type {
  AxiosError,
  InternalAxiosRequestConfig,
} from "axios";

import {
  getStoredCompanyId,
  setStoredCompanyId,
} from "../utils/companySession";

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL ||
  "http://127.0.0.1:8000/api";

const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 15000,
  withCredentials: true,
  withXSRFToken: true,
  xsrfCookieName: "csrftoken",
  xsrfHeaderName: "X-CSRFToken",
  headers: {
    Accept: "application/json",
  },
});

// Access token stays in memory.
let accessToken: string | null = null;

// Prevent multiple simultaneous refresh requests.
let refreshPromise: Promise<string | null> | null = null;

export function setAccessToken(token: string | null): void {
  accessToken = token;
}

export function getAccessToken(): string | null {
  return accessToken;
}

// Attach access token to outgoing requests.
api.interceptors.request.use((config) => {
  if (accessToken) {
    config.headers.Authorization = `Bearer ${accessToken}`;
  }

  return config;
});

api.interceptors.response.use(
  (response) => response,

  async (error: AxiosError) => {
    const originalRequest = error.config as
      | (InternalAxiosRequestConfig & { _retry?: boolean })
      | undefined;

    const responseData = error.response?.data as
      | {
          code?: string;
          detail?: string;
        }
      | undefined;

    const requestUrl = originalRequest?.url || "";

    const isLoginRequest = requestUrl.includes(
      "/accounts/login/",
    );

    // --------------------------------------------------
    // 1. Handle suspended company membership.
    // --------------------------------------------------
    //
    // Do not redirect to login.
    // The user should remain authenticated and return
    // to the company-selection page.
    //
    // Login requests are excluded so LoginPage can handle
    // any login validation response itself.
    //
    if (
      responseData?.code === "membership_suspended" &&
      !isLoginRequest
    ) {
      setAccessToken(null);
      setStoredCompanyId(null);

      window.dispatchEvent(
        new Event("pulse:membership-suspended"),
      );

      window.location.replace("/companies");

      return Promise.reject(error);
    }

    // --------------------------------------------------
    // 2. Handle ordinary 401 responses.
    // --------------------------------------------------

    if (!originalRequest || error.response?.status !== 401) {
      return Promise.reject(error);
    }

    const excludedEndpoints = [
      "/accounts/login/",
      "/accounts/google/",
      "/accounts/register/",
      "/accounts/token/refresh/",
      "/accounts/csrf/",
    ];

    if (
      originalRequest._retry ||
      excludedEndpoints.some((endpoint) =>
        requestUrl.includes(endpoint),
      )
    ) {
      return Promise.reject(error);
    }

    originalRequest._retry = true;

    try {
      // --------------------------------------------------
      // 3. Refresh the access token.
      // --------------------------------------------------

      if (!refreshPromise) {
        refreshPromise = (async () => {
          try {
            await api.get("/accounts/csrf/");

            const companyId = getStoredCompanyId();

            const response = await api.post(
              "/accounts/token/refresh/",
              companyId !== null
                ? { company_id: companyId }
                : {},
            );

            const newToken = response.data.access as
              | string
              | undefined;

            if (!newToken) {
              throw new Error(
                "Refresh response did not contain an access token.",
              );
            }

            setAccessToken(newToken);

            return newToken;
          } catch {
            setAccessToken(null);
            setStoredCompanyId(null);

            window.dispatchEvent(
              new Event("pulse:auth-expired"),
            );

            return null;
          } finally {
            refreshPromise = null;
          }
        })();
      }

      const newToken = await refreshPromise;

      if (!newToken) {
        return Promise.reject(error);
      }

      // --------------------------------------------------
      // 4. Retry original request.
      // --------------------------------------------------

      originalRequest.headers.Authorization =
        `Bearer ${newToken}`;

      return api(originalRequest);
    } catch (refreshError) {
      setAccessToken(null);
      setStoredCompanyId(null);

      window.dispatchEvent(
        new Event("pulse:auth-expired"),
      );

      return Promise.reject(refreshError);
    }
  },
);

export default api;
