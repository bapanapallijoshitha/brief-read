import { useRef, useState } from "react";
import { Archive, ArchiveRestore, CheckCircle2, Download, FolderOpen, FolderPlus, Pencil, Trash2, Upload } from "lucide-react";
import type { ApprovalStatus, ProjectWorkspace } from "../types";
import { Badge, Button, Card, Dialog } from "./ui";

const APPROVAL_LABEL: Record<ApprovalStatus, string> = {
  draft: "Draft (Pending approval)",
  approved: "Client Approved",
  changes_requested: "Changes Requested",
  rejected: "Rejected",
};

interface ProjectDashboardProps {
  projects: ProjectWorkspace[];
  activeProjectId: string;
  storageWarning?: string | null;
  importError?: string | null;
  onSelectProject: (id: string) => void;
  onCreateProject: (name: string, clientName: string) => void;
  onRenameProject: (id: string, name: string, clientName: string) => void;
  onToggleArchive: (id: string) => void;
  onDeleteProject: (id: string) => void;
  onExportAllJson: () => void;
  onImportJsonFile: (file: File) => void;
}

export function ProjectDashboard({
  projects,
  activeProjectId,
  storageWarning,
  importError,
  onSelectProject,
  onCreateProject,
  onRenameProject,
  onToggleArchive,
  onDeleteProject,
  onExportAllJson,
  onImportJsonFile,
}: ProjectDashboardProps) {
  const [newName, setNewName] = useState("");
  const [newClient, setNewClient] = useState("");
  const [showArchived, setShowArchived] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editName, setEditName] = useState("");
  const [editClient, setEditClient] = useState("");
  const [confirmDeleteProj, setConfirmDeleteProj] = useState<ProjectWorkspace | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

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
              Saved in this browser only. Not synced across devices and can be cleared by your browser. Export a backup regularly.
            </p>
          </div>
          <div style={{ display: "flex", gap: "8px", alignItems: "center", flexWrap: "wrap" }}>
            <Button variant="secondary" size="sm" onClick={onExportAllJson}>
              <Download size={14} aria-hidden="true" />
              <span>Export all projects (JSON)</span>
            </Button>
            <Button
              variant="secondary"
              size="sm"
              onClick={() => fileInputRef.current?.click()}
            >
              <Upload size={14} aria-hidden="true" />
              <span>Import projects (JSON)</span>
            </Button>
            <input
              ref={fileInputRef}
              type="file"
              accept=".json,application/json"
              aria-label="Import BriefReady projects JSON file"
              style={{ display: "none" }}
              onChange={(e) => {
                const file = e.target.files?.[0];
                if (file) onImportJsonFile(file);
                e.target.value = "";
              }}
            />
            <Badge tone="brand">{activeProjects.length} Active</Badge>
            {archivedProjects.length > 0 && (
              <Button variant="ghost" size="sm" onClick={() => setShowArchived((s) => !s)}>
                {showArchived ? "Hide archived" : `Show archived (${archivedProjects.length})`}
              </Button>
            )}
          </div>
        </div>

        {storageWarning && (
          <div className="notice-banner notice-warning" role="alert" style={{ marginTop: "10px" }}>
            <strong>Storage warning:</strong> {storageWarning}
          </div>
        )}

        {importError && (
          <div className="notice-banner notice-danger" role="alert" style={{ marginTop: "10px" }}>
            <strong>{importError}</strong>
          </div>
        )}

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
                          onClick={() => setConfirmDeleteProj(proj)}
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

      <Dialog
        open={Boolean(confirmDeleteProj)}
        title="Delete project?"
        onClose={() => setConfirmDeleteProj(null)}
      >
        {confirmDeleteProj && (
          <>
            <p>
              Are you sure you want to delete <strong>{confirmDeleteProj.name}</strong>? This permanently removes its saved brief, replies, approval records, and scope history from this browser.
            </p>
            <div style={{ display: "flex", gap: "8px", justifyContent: "flex-end", marginTop: "12px" }}>
              <Button variant="secondary" size="sm" onClick={() => setConfirmDeleteProj(null)}>
                Cancel
              </Button>
              <Button
                variant="danger"
                size="sm"
                onClick={() => {
                  onDeleteProject(confirmDeleteProj.id);
                  setConfirmDeleteProj(null);
                }}
              >
                Delete project
              </Button>
            </div>
          </>
        )}
      </Dialog>
    </section>
  );
}
