import { createContext, useContext } from "react";
import type { ActiveCompany, CompanyMembership, LoginRequest, User } from "./types";
import type { OnboardingStatusResponse } from "../companies/types/onboarding";

interface AuthContextType {
  user: User | null;
  activeCompany: ActiveCompany | null;
  companies: CompanyMembership[];
  onboardingStatus: OnboardingStatusResponse | null;
  loading: boolean;
  isAuthenticated: boolean;

  // Destination chosen at sign-in. GuestRoute redirects to it.
  postSignInRoute: string | null;

  login: (
    data: LoginRequest,
    options?: { resolveRoute?: boolean },
  ) => Promise<void>;
  googleLogin: (credential: string, password?: string) => Promise<void>;
  logout: () => Promise<void>;

  loadCompanies: () => Promise<CompanyMembership[]>;
  ensureCompanies: () => Promise<CompanyMembership[]>;
  chooseCompany: (companyId: number) => Promise<void>;

  updateProfile: (data: Pick<User, "first_name" | "last_name">) => Promise<void>;

  completeInvitationRegistration: (
    invitedUser: User,
    access: string,
    companyId: number
  ) => Promise<void>;

  refreshOnboardingStatus: () => Promise<OnboardingStatusResponse>;
}

export const AuthContext = createContext<AuthContextType | undefined>(undefined);

export function useAuth() {
  const context = useContext(AuthContext);

  if (!context) {
    throw new Error("useAuth must be used inside AuthProvider");
  }

  return context;
}
