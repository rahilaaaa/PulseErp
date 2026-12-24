export type MembershipStatus =
  | "active"
  | "pending"
  | "suspended"
  | "removed";

export interface AssignedMemberRole {
  id: number;
  name: string;
  slug: string;
}

export interface CompanyMember {
  id: number;
  user_id: number;
  email: string;
  first_name: string;
  last_name: string;
  assigned_roles: AssignedMemberRole[];
  status: MembershipStatus;
  joined_at: string | null;
  created_at: string;
}

export interface UpdateCompanyMemberPayload {
  role_ids?: number[];
  status?: Exclude<MembershipStatus, "pending">;
}