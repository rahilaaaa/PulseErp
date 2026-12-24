
export type ModuleKey = string;

export type ModuleStatus = "installed" | "uninstalled";

export type ModuleLifecycleStatus =
  | "coming_soon"
  | "available"
  | "disabled"
  | "maintenance"
  | "retired";

export type ModuleInstallationStatus =
  | "installed"
  | "uninstalled"
  | "not_installed";

export interface AvailableModule {
  key: ModuleKey;
  name: string;
  version: string;
  description: string;

  // Global platform lifecycle
  status: ModuleLifecycleStatus;
  is_registered: boolean;
  requires_subscription: boolean;
  monthly_price: string | null;
  yearly_price: string | null;
  currency: string | null;

  // Company-specific state
  installation_status: ModuleInstallationStatus;
  is_enabled: boolean;

  can_install: boolean;
  can_enable: boolean;
  can_disable: boolean;
  can_access: boolean;
}

export interface CompanyModule {
  module_key: ModuleKey;
  status: ModuleStatus;
  is_enabled: boolean;
  installed_at: string;
  uninstalled_at: string | null;
}
