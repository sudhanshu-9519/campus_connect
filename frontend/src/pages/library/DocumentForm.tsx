import { Pencil, TriangleAlert, Upload } from "lucide-react";
import { useRef, useState, type FormEvent } from "react";
import { BackLink, PageHeader } from "../../components/ui";
import { Link, useNavigate, useParams } from "react-router-dom";
import { apiPatch, apiUpload, ApiError } from "../../api/client";
import type { DocumentCategory, DocumentItem, DocumentOptions } from "../../api/types";
import { useApi } from "../../api/useApi";
import { pluralize } from "../../auth/format";
import { StatusMessage } from "../../components/StatusMessage";
import { CATEGORY_LABELS, currentAcademicYear, formatBytes } from "./format";

type Errors = Partial<Record<"title" | "category" | "academic_year" | "program" | "branch" | "semester" | "file", string>>;

const toId = (v: string): number | null => (v === "" ? null : Number(v));

function validYear(v: string): boolean {
  const m = /^(\d{4})-(\d{2})$/.exec(v.trim());
  return !!m && Number(m[2]) === (Number(m[1]) + 1) % 100;
}

/** Upload page (/library/upload) and edit page (/library/:id/edit). */
export function DocumentFormPage() {
  const { id } = useParams();
  return id ? <EditLoader id={id} /> : <UploadLoader />;
}

function UploadLoader() {
  const options = useApi<DocumentOptions>("/documents/options");
  if (options.loading) return <StatusMessage kind="loading" title="Loading…" />;
  if (options.error || !options.data)
    return (
      <StatusMessage kind="error" title="Couldn't load the form" onRetry={options.reload}>
        {options.error?.message}
      </StatusMessage>
    );
  return <DocumentForm options={options.data} doc={null} />;
}

function EditLoader({ id }: { id: string }) {
  const options = useApi<DocumentOptions>("/documents/options");
  const existing = useApi<DocumentItem>(`/documents/${id}`);
  if (options.loading || existing.loading) return <StatusMessage kind="loading" title="Loading…" />;
  const err = options.error ?? existing.error;
  if (err || !options.data || !existing.data)
    return (
      <StatusMessage kind="error" title={err?.status === 404 ? "Document not found" : "Couldn't load the form"}>
        {err?.message}
      </StatusMessage>
    );
  if (!existing.data.can_manage)
    return <StatusMessage kind="error" title="You can't edit this document">It's outside your teaching scope.</StatusMessage>;
  return <DocumentForm options={options.data} doc={existing.data} />;
}

function DocumentForm({ options, doc }: { options: DocumentOptions; doc: DocumentItem | null }) {
  const navigate = useNavigate();
  const fileRef = useRef<HTMLInputElement>(null);
  const single = options.programs.length === 1 ? options.programs[0] : null;

  const [title, setTitle] = useState(doc?.title ?? "");
  const [category, setCategory] = useState<DocumentCategory | "">(doc?.category ?? "");
  const [year, setYear] = useState(doc?.academic_year ?? currentAcademicYear());
  const [programId, setProgramId] = useState<number | null>(doc?.program.id ?? single?.id ?? null);
  const [branchId, setBranchId] = useState<number | null>(doc?.branch?.id ?? null);
  const [semesterId, setSemesterId] = useState<number | null>(doc?.semester?.id ?? null);
  const [subjectId, setSubjectId] = useState<number | null>(doc?.subject?.id ?? null);
  const [description, setDescription] = useState(doc?.description ?? "");
  const [file, setFile] = useState<File | null>(null);
  const [errors, setErrors] = useState<Errors>({});
  const [serverError, setServerError] = useState<string | null>(null);
  const [progress, setProgress] = useState<number | null>(null);

  const program = options.programs.find((p) => p.id === programId) ?? null;
  const branchLabel = program?.branch_label ?? "Branch";
  const usesBranches = !!program && program.branch_mode !== "none";
  const subjects = options.subjects.filter(
    (s) =>
      s.program_id === programId &&
      (s.branch_id === null || branchId === null || s.branch_id === branchId) &&
      (semesterId === null || s.semester_id === semesterId),
  );
  const maxMb = Math.round(options.upload.max_bytes / (1024 * 1024));
  const accept = options.upload.extensions.map((e) => `.${e}`).join(",");

  function validate(): Errors {
    const e: Errors = {};
    if (title.trim().length < 3) e.title = "Enter a title (at least 3 characters).";
    if (!category) e.category = "Choose a category.";
    if (!validYear(year)) e.academic_year = "Use the format 2025-26.";
    if (!program) e.program = "Choose a program.";
    else {
      if (usesBranches && branchId === null && !program.manage_all_branches)
        e.branch = `Choose a ${branchLabel.toLowerCase()} – you can only upload for the ones you teach.`;
      if (semesterId === null && !program.manage_all_semesters) e.semester = "Choose a semester you teach.";
    }
    if (!doc) {
      if (!file) e.file = "Choose a file to upload.";
      else {
        const ext = file.name.includes(".") ? file.name.split(".").pop()!.toLowerCase() : "";
        if (!options.upload.extensions.includes(ext))
          e.file = `This file type isn't allowed. Allowed: ${options.upload.extensions.join(", ")}.`;
        else if (file.size === 0) e.file = "The file is empty.";
        else if (file.size > options.upload.max_bytes) e.file = `The file is ${formatBytes(file.size)}; the limit is ${maxMb} MB.`;
      }
    }
    return e;
  }

  async function onSubmit(ev: FormEvent) {
    ev.preventDefault();
    const e = validate();
    setErrors(e);
    setServerError(null);
    if (Object.keys(e).length) {
      const first = document.querySelector<HTMLElement>(`[aria-invalid="true"]`);
      first?.focus();
      return;
    }

    try {
      if (doc) {
        setProgress(1);
        const saved = await apiPatch<DocumentItem>(`/documents/${doc.id}`, {
          title: title.trim(),
          category,
          academic_year: year.trim(),
          description: description.trim() || null,
          program_id: programId,
          branch_id: branchId,
          semester_id: semesterId,
          subject_id: subjectId,
        });
        navigate(`/library/${saved.id}`, { state: { message: "Changes saved." } });
      } else {
        const form = new FormData();
        form.set("title", title.trim());
        form.set("category", category);
        form.set("academic_year", year.trim());
        form.set("program_id", String(programId));
        if (branchId !== null) form.set("branch_id", String(branchId));
        if (semesterId !== null) form.set("semester_id", String(semesterId));
        if (subjectId !== null) form.set("subject_id", String(subjectId));
        if (description.trim()) form.set("description", description.trim());
        form.set("file", file!);
        setProgress(0);
        const saved = await apiUpload<DocumentItem>("/documents", form, setProgress);
        navigate(`/library/${saved.id}`, { state: { message: "Document uploaded." } });
      }
    } catch (err) {
      setServerError(err instanceof ApiError ? err.message : "Something went wrong. Please try again.");
      setProgress(null);
    }
  }

  const invalid = (name: keyof Errors) => ({
    "aria-invalid": !!errors[name],
    "aria-describedby": errors[name] ? `${name}-error` : undefined,
  });
  const fieldError = (name: keyof Errors) =>
    errors[name] ? (
      <p id={`${name}-error`} className="field-error">
        {errors[name]}
      </p>
    ) : null;
  const saving = progress !== null;

  return (
    <>
      <BackLink to={doc ? `/library/${doc.id}` : "/library"}>{doc ? "Back to the document" : "Back to the library"}</BackLink>
      <PageHeader
        icon={doc ? Pencil : Upload}
        title={doc ? "Edit document" : "Upload document"}
        description={doc ? "Update the details or who the document is for." : "Share a file with the students it's meant for."}
      />

      {serverError && (
        <div className="status status--error" role="alert">
          <span className="status__icon" aria-hidden="true">
            <TriangleAlert size={20} />
          </span>
          <p className="status__title">{serverError}</p>
        </div>
      )}

      <form className="card form form--grid" onSubmit={onSubmit} noValidate>
        <div className="field form--span">
          <label htmlFor="d-title">Title</label>
          <input id="d-title" value={title} onChange={(e) => setTitle(e.target.value)} maxLength={200} {...invalid("title")} />
          {fieldError("title")}
        </div>

        <div className="field">
          <label htmlFor="d-category">Category</label>
          <select id="d-category" value={category} onChange={(e) => setCategory(e.target.value as DocumentCategory)} {...invalid("category")}>
            <option value="">Choose…</option>
            {(Object.keys(CATEGORY_LABELS) as DocumentCategory[]).map((c) => (
              <option key={c} value={c}>
                {CATEGORY_LABELS[c]}
              </option>
            ))}
          </select>
          {fieldError("category")}
        </div>

        <div className="field">
          <label htmlFor="d-year">Academic year</label>
          <input id="d-year" value={year} onChange={(e) => setYear(e.target.value)} placeholder="2025-26" inputMode="numeric" {...invalid("academic_year")} />
          {fieldError("academic_year")}
        </div>

        <fieldset className="fieldset form--span">
          <legend>Who is this for?</legend>
          <div className="form--grid">
            <div className="field">
              <label htmlFor="d-program">Program</label>
              <select
                id="d-program"
                value={programId ?? ""}
                onChange={(e) => {
                  setProgramId(toId(e.target.value));
                  setBranchId(null);
                  setSemesterId(null);
                  setSubjectId(null);
                }}
                {...invalid("program")}
              >
                <option value="">Choose…</option>
                {options.programs.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name} ({p.code})
                  </option>
                ))}
              </select>
              {fieldError("program")}
            </div>

            {usesBranches && (
              <div className="field">
                <label htmlFor="d-branch">{branchLabel}</label>
                <select
                  id="d-branch"
                  value={branchId ?? ""}
                  onChange={(e) => {
                    setBranchId(toId(e.target.value));
                    setSubjectId(null);
                  }}
                  {...invalid("branch")}
                >
                  <option value="">{program!.manage_all_branches ? `All ${pluralize(branchLabel.toLowerCase())}` : "Choose…"}</option>
                  {program!.branches.map((b) => (
                    <option key={b.id} value={b.id}>
                      {b.name} ({b.code})
                    </option>
                  ))}
                </select>
                {fieldError("branch")}
              </div>
            )}

            {program && (
              <div className="field">
                <label htmlFor="d-semester">Semester</label>
                <select
                  id="d-semester"
                  value={semesterId ?? ""}
                  onChange={(e) => {
                    setSemesterId(toId(e.target.value));
                    setSubjectId(null);
                  }}
                  {...invalid("semester")}
                >
                  <option value="">{program.manage_all_semesters ? "All semesters" : "Choose…"}</option>
                  {program.semesters.map((s) => (
                    <option key={s.id} value={s.id}>
                      Semester {s.number}
                    </option>
                  ))}
                </select>
                {fieldError("semester")}
              </div>
            )}

            {program && (
              <div className="field">
                <label htmlFor="d-subject">
                  Subject <span className="muted">(optional)</span>
                </label>
                <select id="d-subject" value={subjectId ?? ""} onChange={(e) => setSubjectId(toId(e.target.value))}>
                  <option value="">None</option>
                  {subjects.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.code} – {s.name}
                    </option>
                  ))}
                </select>
                {subjects.length === 0 && <p className="field-hint">No subjects for this selection.</p>}
              </div>
            )}
          </div>
        </fieldset>

        <div className="field form--span">
          <label htmlFor="d-description">
            Description <span className="muted">(optional)</span>
          </label>
          <textarea id="d-description" rows={3} maxLength={4000} value={description} onChange={(e) => setDescription(e.target.value)} />
        </div>

        {!doc && (
          <div className="field form--span">
            <label htmlFor="d-file">File</label>
            <input
              id="d-file"
              ref={fileRef}
              type="file"
              accept={accept}
              onChange={(e) => setFile(e.target.files?.[0] ?? null)}
              {...invalid("file")}
              aria-describedby={errors.file ? "file-error" : "file-hint"}
            />
            <p id="file-hint" className="field-hint">
              PDF, Word, PowerPoint, Excel, CSV, text or image files up to {maxMb} MB.
            </p>
            {file && !errors.file && (
              <p className="field-hint">
                Selected: {file.name} ({formatBytes(file.size)})
              </p>
            )}
            {fieldError("file")}
          </div>
        )}

        {saving && !doc && (
          <div className="form--span">
            <label htmlFor="d-progress" className="small">
              {progress! < 1 ? `Uploading… ${Math.round(progress! * 100)}%` : "Processing…"}
            </label>
            <progress id="d-progress" className="progress" max={1} value={progress!} />
          </div>
        )}

        <div className="form-actions form--span">
          <button type="submit" className="btn btn--primary" disabled={saving}>
            {doc ? (saving ? "Saving…" : "Save changes") : saving ? "Uploading…" : "Upload"}
          </button>
          <Link to={doc ? `/library/${doc.id}` : "/library"} className="btn btn--secondary">
            Cancel
          </Link>
        </div>
      </form>
    </>
  );
}
