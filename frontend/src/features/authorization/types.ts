
import type { CompanyMembership } from "../auth/types";

export interface CompanyContextResponse {
  company: {
    id: number;
    name: string;
  };
  membership: {
    id: number;
    role: CompanyMembership["role"];
  };
  permissions: string[];
}

export interface Permission {
  id: number;
  codename: string;
  name: string;
  description: string;
  module_key: string;
  source: "CORE" | "PLUGIN";
  category?: string;
  category_label?: string;
  presentation: {
    resource_key: string;
    resource_label: string;
    action_key: string;
    action_label: string;
    scope: "none" | "own" | "team" | "project" | "assigned" | "company" | "legacy";
    scope_note: string;
  };
}
export interface CompanyRole {
  id: number;
  name: string;
  slug: string;
  description: string;
  is_system: boolean;
  is_protected: boolean;
  permissions: Permission[];
  created_at: string;
  updated_at: string;
}

export interface CreateCompanyRolePayload {
  name: string;
  description?: string;
}

export interface UpdateCompanyRolePayload {
  name?: string;
  description?: string;
}

export interface ReplaceRolePermissionsPayload {
  permission_ids: number[];
}
