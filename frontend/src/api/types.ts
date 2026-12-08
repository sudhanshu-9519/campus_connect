export interface Health {
  status: "ok" | "degraded";
  database: string;
  version: string;
}

export type BranchMode = "required" | "optional" | "none";
export type Role = "admin" | "faculty" | "student";

export interface Branch {
  id: number;
  code: string;
  name: string;
  is_active: boolean;
}

export interface Semester {
  id: number;
  number: number;
  is_active: boolean;
}

export interface Program {
  id: number;
  code: string;
  name: string;
  branch_mode: BranchMode;
  branch_label: string | null;
  is_active: boolean;
  branches: Branch[];
  semesters: Semester[];
}

export interface ProgramRef {
  id: number;
  code: string;
  name: string;
  branch_label: string | null;
}
export interface BranchRef {
  id: number;
  code: string;
  name: string;
}
export interface SemesterRef {
  id: number;
  number: number;
}

export interface Assignment {
  id: number;
  program: ProgramRef;
  branch: BranchRef | null;
  semester: SemesterRef | null;
}

export interface User {
  id: number;
  full_name: string;
  email: string;
  role: Role;
  is_active: boolean;
  program: ProgramRef | null;
  branch: BranchRef | null;
  semester: SemesterRef | null;
  assignments: Assignment[];
  created_at: string;
  updated_at: string;
}

export interface UserList {
  items: User[];
  total: number;
}

export interface AssignmentInput {
  program_id: number;
  branch_id: number | null;
  semester_id: number | null;
}

export type DocumentCategory = "pyq" | "datesheet" | "syllabus" | "notes" | "assignment" | "notice" | "other";
export type DocumentStatus = "published" | "archived";

export interface SubjectRef {
  id: number;
  code: string;
  name: string;
}

export interface UserRef {
  id: number;
  full_name: string;
}

export interface DocumentItem {
  id: number;
  title: string;
  description: string | null;
  category: DocumentCategory;
  academic_year: string;
  original_filename: string;
  file_ext: string;
  mime_type: string;
  size_bytes: number;
  program: ProgramRef;
  branch: BranchRef | null;
  semester: SemesterRef | null;
  subject: SubjectRef | null;
  status: DocumentStatus;
  uploaded_by: UserRef;
  updated_by: UserRef | null;
  archived_by: UserRef | null;
  archived_at: string | null;
  created_at: string;
  updated_at: string;
  can_manage: boolean;
  download_url: string;
}

export interface DocumentList {
  items: DocumentItem[];
  total: number;
  limit: number;
  offset: number;
}

export interface Option {
  value: string;
  label: string;
}

export interface OptionProgram {
  id: number;
  code: string;
  name: string;
  branch_mode: BranchMode;
  branch_label: string | null;
  branches: BranchRef[];
  semesters: SemesterRef[];
  manage_all_branches: boolean;
  manage_all_semesters: boolean;
}

export interface OptionSubject {
  id: number;
  code: string;
  name: string;
  program_id: number;
  branch_id: number | null;
  semester_id: number;
}

export interface DocumentOptions {
  programs: OptionProgram[];
  subjects: OptionSubject[];
  categories: Option[];
  file_types: Option[];
  academic_years: string[];
  upload: { max_bytes: number; extensions: string[] };
}

export type AnnouncementStatus = "draft" | "published" | "archived";
export type AnnouncementState = "draft" | "scheduled" | "active" | "expired" | "archived";

export interface Announcement {
  id: number;
  title: string;
  body: string;
  program: ProgramRef | null;
  branch: BranchRef | null;
  semester: SemesterRef | null;
  status: AnnouncementStatus;
  state: AnnouncementState;
  publish_at: string | null;
  expires_at: string | null;
  author: UserRef;
  updated_by: UserRef | null;
  created_at: string;
  updated_at: string;
  can_manage: boolean;
}

export interface AnnouncementList {
  items: Announcement[];
  total: number;
  limit: number;
  offset: number;
}

export interface Subject {
  id: number;
  code: string;
  name: string;
  program_id: number;
  branch_id: number | null;
  semester_id: number;
  is_active: boolean;
}

export interface TeachingRef {
  program: ProgramRef;
  branch: BranchRef | null;
  semester: SemesterRef | null;
}

export interface FacultyCard {
  id: number;
  full_name: string;
  email: string;
  designation: string | null;
  department: string | null;
  office_location: string | null;
  office_hours: string | null;
  bio: string | null;
  /** Only present when the faculty member chose to share it. */
  phone: string | null;
  teaches: TeachingRef[];
}

export interface DirectoryList {
  items: FacultyCard[];
  total: number;
  limit: number;
  offset: number;
}

export interface DirectoryProfile {
  user_id: number;
  full_name: string;
  email: string;
  designation: string | null;
  department: string | null;
  office_location: string | null;
  office_hours: string | null;
  bio: string | null;
  phone: string | null;
  show_phone: boolean;
}
