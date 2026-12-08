import {
  ArrowLeft,
  File,
  FileImage,
  FileSpreadsheet,
  FileText,
  FileType,
  Presentation,
  type LucideIcon,
} from "lucide-react";
import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import type { DocumentCategory } from "../api/types";

/** Initials avatar. One colour for everyone: colour must not encode identity. */
export function Avatar({ name, size = "md" }: { name: string; size?: "sm" | "md" | "lg" }) {
  const initials = name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((w) => w[0]!.toUpperCase())
    .join("");
  return (
    <span className={`avatar ${size !== "md" ? `avatar--${size}` : ""}`} aria-hidden="true">
      {initials || "?"}
    </span>
  );
}

interface PageHeaderProps {
  title: ReactNode;
  description?: ReactNode;
  icon?: LucideIcon;
  actions?: ReactNode;
}

export function PageHeader({ title, description, icon: Icon, actions }: PageHeaderProps) {
  return (
    <div className="page-header">
      <div className="page-header__title">
        {Icon && (
          <span className="page-header__icon" aria-hidden="true">
            <Icon size={22} />
          </span>
        )}
        <div>
          <h1>{title}</h1>
          {description && <p className="muted">{description}</p>}
        </div>
      </div>
      {actions && <div className="page-header__actions">{actions}</div>}
    </div>
  );
}

export function BackLink({ to, children }: { to: string; children: ReactNode }) {
  return (
    <Link to={to} className="back-link">
      <ArrowLeft size={16} aria-hidden="true" />
      {children}
    </Link>
  );
}

export const CATEGORY_LABELS: Record<DocumentCategory, string> = {
  pyq: "Previous year paper",
  datesheet: "Datesheet",
  syllabus: "Syllabus",
  notes: "Notes",
  assignment: "Assignment",
  notice: "Notice",
  other: "Other",
};

/** Category label with its colour dot (the label, not the colour, carries meaning). */
export function CategoryTag({ category }: { category: DocumentCategory }) {
  return (
    <span className={`tag tag--category cat-${category}`}>
      <span className="dot" aria-hidden="true" />
      {CATEGORY_LABELS[category]}
    </span>
  );
}

const FILE_ICONS: Record<string, LucideIcon> = {
  pdf: FileText,
  doc: FileType,
  docx: FileType,
  ppt: Presentation,
  pptx: Presentation,
  xls: FileSpreadsheet,
  xlsx: FileSpreadsheet,
  csv: FileSpreadsheet,
  png: FileImage,
  jpg: FileImage,
  jpeg: FileImage,
  txt: FileText,
};

export function FileIcon({ ext, small = false }: { ext: string; small?: boolean }) {
  const Icon = FILE_ICONS[ext] ?? File;
  return (
    <span className={`file-icon ${small ? "file-icon--sm" : ""}`} aria-hidden="true">
      <Icon size={small ? 18 : 22} />
      <span className="file-icon__ext">{ext.toUpperCase()}</span>
    </span>
  );
}
