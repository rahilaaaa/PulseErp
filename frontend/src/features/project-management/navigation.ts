import type { AvailableModule } from "../modules/types";

export const projectManagementIcon = "M4 5h16v14H4zM8 9h8M8 13h5M7 3v4m10-4v4";

export function isProjectManagementAvailable(module: AvailableModule) {
  return module.key === "project_management" && module.installation_status === "installed" &&
    module.is_enabled && module.can_access && module.status === "available";
}
