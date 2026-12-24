// Pure workspace gating rules. The server decides; these only mirror its action hints.
export type Section = "submissions" | "reviews" | "comments" | "activity";
export type Actions = Record<Section | "edit" | "assignee" | "reviewer" | "policy" | "start" | "cancel" |
  "reopen" | "work" | "submit" | "comment" | "draft" | "files" | "project" | "directory", boolean>;

export const sections: Section[] = ["submissions", "reviews", "comments", "activity"];
export const sectionNames: Record<Section | "overview", string> = {
  overview: "Overview", submissions: "Submissions", reviews: "Reviews", comments: "Comments", activity: "Activity",
};
export const taskReadPermissions = [
  "project_management.tasks.view_own", "project_management.tasks.view_project", "project_management.tasks.view_all",
];

/** "overview", a permitted section, "forbidden" for a known section without access, or "unknown". */
export function resolveTab(value: string | null, actions: Actions): Section | "overview" | "forbidden" | "unknown" {
  if (!value || value === "overview") return "overview";
  const section = sections.find(item => item === value);
  if (!section) return "unknown";
  return actions[section] ? section : "forbidden";
}

export function visibleTabs(actions: Actions): (Section | "overview")[] {
  return ["overview", ...sections.filter(section => actions[section])];
}

export function workLabel(actions: Actions, latestDecision?: string | null) {
  if (!actions.work) return null;
  if (actions.draft) return "Continue draft";
  return latestDecision === "changes_requested" ? "Resubmit work" : "Submit work";
}

/** One entry per action on screen: Comments toolbar when that tab is open, otherwise More. */
export function commentEntry(actions: Actions, tab: string): "toolbar" | "more" | null {
  if (!actions.comment) return null;
  return tab === "comments" && actions.comments ? "toolbar" : "more";
}

export function hasMoreMenu(actions: Actions, tab: string) {
  return actions.policy || actions.cancel || actions.reopen || commentEntry(actions, tab) === "more";
}
