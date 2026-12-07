import { useState } from "react";
import { Archive, ArchiveRestore, CheckCircle2, FolderOpen, FolderPlus, Pencil, Trash2 } from "lucide-react";
import type { ApprovalStatus, ProjectWorkspace } from "../types";
import { Badge, Button, Card } from "./ui";

const APPROVAL_LABEL: Record<ApprovalStatus, string> = {
  draft: "Draft (Pending approval)",
  approved: "Client Approved",
  changes_requested: "Changes Requested",
  rejected: "Rejected",
};

interface ProjectDashboardProps {
  projects: ProjectWorkspace[];
  activeProjectId: string;
  onSelectProject: (id: string) => void;
  onCreateProject: (name: string, clientName: string) => void;
  onRenameProject: (id: string, name: string, clientName: string) => void;
  onToggleArchive: (id: string) => void;
  onDeleteProject: (id: string) => void;
}

export function ProjectDashboard({
  projects,
  activeProjectId,
  onSelectProject,
  onCreateProject,
  onRenameProject,
  onToggleArchive,
  onDeleteProject,
}: ProjectDashboardProps) {
  const [newName, setNewName] = useState("");
  const [newClient, setNewClient] = useState("");
  const [showArchived, setShowArchived] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editName, setEditName] = useState("");
  const [editClient, setEditClient] = useState("");

  const activeProjects = projects.filter((p) => !p.archived);
  const archivedProjects = projects.filter((p) => p.archived);
  const shown = showArchived ? projects : activeProjects;

  return (
    <section aria-label="Projects dashboard" className="dashboard-container">
      <Card>
        <div style={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", alignItems: "center", gap: "12px" }}>
          <div>
            <h2 style={{ margin: 0, fontSize: "var(--fs-20)" }}>Project Workspaces Dashboard</h2>
            <p style={{ margin: "4px 0 0", fontSize: "var(--fs-14)", color: "var(--text-secondary)" }}>
              Each project keeps its own client request, traceability, risk report, approvals, and scope history in isolated browser storage.
            </p>
          </div>
          <div style={{ display: "flex", gap: "8px", alignItems: "center", flexWrap: "wrap" }}>
            <Badge tone="brand">{activeProjects.length} Active</Badge>
            {archivedProjects.length > 0 && (
              <Button variant="ghost" size="sm" onClick={() => setShowArchived((s) => !s)}>
                {showArchived ? "Hide archived" : `Show archived (${archivedProjects.length})`}
              </Button>
            )}
          </div>
        </div>

        {/* Create New Project Bar */}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (!newName.trim()) return;
            onCreateProject(newName.trim(), newClient.trim());
            setNewName("");
            setNewClient("");
          }}
          style={{
            marginTop: "14px",
            padding: "12px",
            borderRadius: "var(--r-md)",
            border: "1px solid var(--border-subtle)",
            background: "var(--surface-page)",
            display: "flex",
            flexWrap: "wrap",
            gap: "8px",
            alignItems: "flex-end",
          }}
        >
          <label style={{ display: "flex", flexDirection: "column", gap: "4px", flex: "1 1 200px", fontSize: "var(--fs-12)", fontWeight: 600 }}>
            <span>New project name</span>
            <input
              type="text"
              className="ui-input"
              placeholder="e.g. Acme Bakery Redesign"
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
            />
          </label>
          <label style={{ display: "flex", flexDirection: "column", gap: "4px", flex: "1 1 160px", fontSize: "var(--fs-12)", fontWeight: 600 }}>
            <span>Client name (optional)</span>
            <input
              type="text"
              className="ui-input"
              placeholder="e.g. Priya Sharma"
              value={newClient}
              onChange={(e) => setNewClient(e.target.value)}
            />
          </label>
          <Button type="submit" variant="primary" size="md" disabled={!newName.trim()}>
            <FolderPlus size={15} aria-hidden="true" />
            <span>Create project</span>
          </Button>
        </form>

        {/* Project Cards Grid */}
        <div className="project-cards-grid">
          {shown.map((proj) => {
            const isCurrent = proj.id === activeProjectId;
            const score = proj.analysis?.readiness.score;
            const risk = proj.analysis?.risk_report?.overall_risk;
            const openQs = proj.editableQuestions.length;
            const isEditing = editingId === proj.id;

            return (
              <article
                key={proj.id}
                className={`project-card ${isCurrent ? "is-current" : ""} ${proj.archived ? "is-archived" : ""}`.trim()}
              >
                {isEditing ? (
                  <div style={{ display: "flex", flexDirection: "column", gap: "8px" }}>
                    <input
                      type="text"
                      className="ui-input"
                      aria-label={`Edit name for ${proj.name}`}
                      value={editName}
                      onChange={(e) => setEditName(e.target.value)}
                    />
                    <input
                      type="text"
                      className="ui-input"
                      aria-label={`Edit client for ${proj.name}`}
                      placeholder="Client name"
                      value={editClient}
                      onChange={(e) => setEditClient(e.target.value)}
                    />
                    <div style={{ display: "flex", gap: "6px" }}>
                      <Button
                        variant="primary"
                        size="sm"
                        onClick={() => {
                          if (editName.trim()) {
                            onRenameProject(proj.id, editName.trim(), editClient.trim());
                            setEditingId(null);
                          }
                        }}
                      >
                        Save
                      </Button>
                      <Button variant="ghost" size="sm" onClick={() => setEditingId(null)}>
                        Cancel
                      </Button>
                    </div>
                  </div>
                ) : (
                  <>
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: "8px" }}>
                      <div>
                        <h3 style={{ margin: 0, fontSize: "var(--fs-16)" }}>{proj.name}</h3>
                        <p style={{ margin: "2px 0 0", fontSize: "var(--fs-12)", color: "var(--text-muted)" }}>
                          {proj.clientName ? `Client: ${proj.clientName} · ` : ""}
                          Updated {new Date(proj.updatedAt).toLocaleDateString()}
                        </p>
                      </div>
                      {isCurrent && <Badge tone="brand">Active</Badge>}
                    </div>

                    <div style={{ display: "flex", gap: "6px", flexWrap: "wrap", marginTop: "10px" }}>
                      <span
                        className={`severity-pill ${
                          proj.approvalStatus === "approved"
                            ? "severity-info"
                            : proj.approvalStatus === "rejected"
                              ? "severity-serious"
                              : "severity-warning"
                        }`}
                      >
                        {proj.approvalStatus === "approved" && <CheckCircle2 size={12} aria-hidden="true" />}
                        <span>{APPROVAL_LABEL[proj.approvalStatus]}</span>
                      </span>
                      {typeof score === "number" && <Badge>Readiness: {score}/100</Badge>}
                      {risk && <Badge>Risk: {risk}</Badge>}
                      {proj.scopeChanges.length > 0 && (
                        <Badge tone="changed">{proj.scopeChanges.length} scope checks</Badge>
                      )}
                    </div>

                    <p style={{ margin: "8px 0 0", fontSize: "var(--fs-12)", color: "var(--text-secondary)" }}>
                      {proj.analysis
                        ? `${openQs} open question${openQs === 1 ? "" : "s"} · ${proj.approvalHistory.length} approval record${proj.approvalHistory.length === 1 ? "" : "s"}`
                        : proj.requestText.trim()
                          ? "Draft message saved (not yet analysed)"
                          : "Empty workspace — paste a client request to start."}
                    </p>

                    <div style={{ display: "flex", gap: "6px", flexWrap: "wrap", marginTop: "12px" }}>
                      <Button variant={isCurrent ? "secondary" : "primary"} size="sm" onClick={() => onSelectProject(proj.id)}>
                        <FolderOpen size={13} aria-hidden="true" />
                        <span>{isCurrent ? "Open workspace" : "Switch to project"}</span>
                      </Button>
                      <Button
                        variant="ghost"
                        size="sm"
                        aria-label={`Rename ${proj.name}`}
                        onClick={() => {
                          setEditingId(proj.id);
                          setEditName(proj.name);
                          setEditClient(proj.clientName);
                        }}
                      >
                        <Pencil size={13} aria-hidden="true" />
                        <span>Edit</span>
                      </Button>
                      <Button variant="ghost" size="sm" onClick={() => onToggleArchive(proj.id)}>
                        {proj.archived ? <ArchiveRestore size={13} aria-hidden="true" /> : <Archive size={13} aria-hidden="true" />}
                        <span>{proj.archived ? "Restore" : "Archive"}</span>
                      </Button>
                      {projects.length > 1 && (
                        <Button
                          variant="danger"
                          size="sm"
                          aria-label={`Delete ${proj.name}`}
                          onClick={() => onDeleteProject(proj.id)}
                        >
                          <Trash2 size={13} aria-hidden="true" />
                          <span>Delete</span>
                        </Button>
                      )}
                    </div>
                  </>
                )}
              </article>
            );
          })}
        </div>
      </Card>
    </section>
  );
}
