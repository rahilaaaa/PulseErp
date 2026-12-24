import type { AvailableModule } from "../modules/types";

export const hrmsIcon = "M3 7h18v13H3zM8 7V4h8v3M3 12h18m-10 0v2h2v-2";

export function isHrmsAvailable(module: AvailableModule) {
  return module.key === "hrms" && module.installation_status === "installed" &&
    module.is_enabled && module.can_access && module.status === "available";
}
