import { Archive, ArchiveRestore, CircleCheck, Download, Pencil, Trash2, TriangleAlert } from "lucide-react";
import { useState } from "react";
import { Link, useLocation, useNavigate, useParams } from "react-router-dom";
import { apiDelete, apiPost, ApiError } from "../../api/client";
import type { DocumentItem } from "../../api/types";
import { useApi } from "../../api/useApi";
import { useAuth } from "../../auth/AuthContext";
import { StatusMessage } from "../../components/StatusMessage";
import { BackLink, CategoryTag, FileIcon } from "../../components/ui";
import { formatAudience, formatBytes, formatDate } from "./format";

export function DocumentDetail() {
  const { id } = useParams();
  const { user } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const { data, error, loading, reload } = useApi<DocumentItem>(`/documents/${id}`);
  const [doc, setDoc] = useState<DocumentItem | null>(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(
    (location.state as { message?: string } | null)?.message ? { ok: true, text: (location.state as { message: string }).message } : null,
  );

  const d = doc ?? data;

  if (loading && !d) return <StatusMessage kind="loading" title="Loading document…" />;
  if (error?.status === 404)
    return (
      <StatusMessage kind="error" title="Document not found">
        It may have been removed, or it isn't shared with your program. <Link to="/library">Back to the library</Link>
      </StatusMessage>
    );
  if (error || !d)
    return (
      <StatusMessage kind="error" title="Couldn't load this document" onRetry={reload}>
        {error?.message}
      </StatusMessage>
    );

  async function act(action: "archive" | "restore") {
    const verb = action === "archive" ? "Archive" : "Restore";
    if (action === "archive" && !window.confirm("Archive this document? Students will no longer see it. You can restore it later.")) return;
    setBusy(true);
    setMessage(null);
    try {
      const updated = await apiPost<DocumentItem>(`/documents/${d!.id}/${action}`);
      setDoc(updated);
      setMessage({ ok: true, text: action === "archive" ? "Document archived." : "Document restored." });
    } catch (e) {
      setMessage({ ok: false, text: e instanceof ApiError ? e.message : `${verb} failed.` });
    } finally {
      setBusy(false);
    }
  }

  async function remove() {
    if (!window.confirm("Permanently delete this document and its file? This cannot be undone.")) return;
    setBusy(true);
    try {
      await apiDelete(`/documents/${d!.id}`);
      navigate("/library?status=archived", { replace: true, state: { message: `Deleted “${d!.title}”.` } });
    } catch (e) {
      setMessage({ ok: false, text: e instanceof ApiError ? e.message : "Delete failed." });
      setBusy(false);
    }
  }

  return (
    <>
      <BackLink to="/library">Back to the library</BackLink>
      <div className="page-header">
        <div className="page-header__title">
          <FileIcon ext={d.file_ext} />
          <div>
            <div className="doc-card__tags">
              <CategoryTag category={d.category} />
              {d.status === "archived" && <span className="tag tag--archived">Archived</span>}
            </div>
            <h1 className="doc-title">{d.title}</h1>
          </div>
        </div>
        <a className="btn btn--primary" href={d.download_url} download>
          <Download size={17} aria-hidden="true" />
          Download {d.file_ext.toUpperCase()} ({formatBytes(d.size_bytes)})
        </a>
      </div>

      {message && (
        <p className={message.ok ? "form-success" : "field-error"} role={message.ok ? "status" : "alert"}>
          {message.ok ? <CircleCheck size={18} aria-hidden="true" /> : <TriangleAlert size={16} aria-hidden="true" />}
          {message.text}
        </p>
      )}

      <div className="card-grid card-grid--wide">
        <section className="card" aria-labelledby="doc-details">
          <h2 id="doc-details">Details</h2>
          {d.description && <p>{d.description}</p>}
          <dl className="details">
            <dt>For</dt>
            <dd>{formatAudience(d)}</dd>
            {d.subject && (
              <>
                <dt>Subject</dt>
                <dd>
                  {d.subject.code} – {d.subject.name}
                </dd>
              </>
            )}
            <dt>Academic year</dt>
            <dd>{d.academic_year}</dd>
            <dt>File</dt>
            <dd className="break">{d.original_filename}</dd>
            <dt>Size</dt>
            <dd>{formatBytes(d.size_bytes)}</dd>
            <dt>Uploaded</dt>
            <dd>
              {formatDate(d.created_at)} by {d.uploaded_by.full_name}
            </dd>
            {d.updated_by && (
              <>
                <dt>Last edited</dt>
                <dd>
                  {formatDate(d.updated_at)} by {d.updated_by.full_name}
                </dd>
              </>
            )}
            {d.archived_at && d.archived_by && (
              <>
                <dt>Archived</dt>
                <dd>
                  {formatDate(d.archived_at)} by {d.archived_by.full_name}
                </dd>
              </>
            )}
          </dl>
        </section>

        {d.can_manage && (
          <section className="card" aria-labelledby="doc-manage">
            <h2 id="doc-manage">Manage</h2>
            <div className="form-actions">
              <Link to={`/library/${d.id}/edit`} className="btn btn--secondary">
                <Pencil size={16} aria-hidden="true" />
                Edit details
              </Link>
              {d.status === "published" ? (
                <button type="button" className="btn btn--secondary" onClick={() => act("archive")} disabled={busy}>
                  <Archive size={16} aria-hidden="true" />
                  Archive
                </button>
              ) : (
                <button type="button" className="btn btn--secondary" onClick={() => act("restore")} disabled={busy}>
                  <ArchiveRestore size={16} aria-hidden="true" />
                  Restore
                </button>
              )}
              {user?.role === "admin" && d.status === "archived" && (
                <button type="button" className="btn btn--danger" onClick={remove} disabled={busy}>
                  <Trash2 size={16} aria-hidden="true" />
                  Delete permanently
                </button>
              )}
            </div>
            <p className="muted small">Archived documents are hidden from students and can be restored at any time.</p>
          </section>
        )}
      </div>
    </>
  );
}
