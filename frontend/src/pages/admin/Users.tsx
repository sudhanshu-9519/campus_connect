import { CircleCheck, UserPlus, Users as UsersIcon } from "lucide-react";
import { useState } from "react";
import type { Program, Role, User, UserList } from "../../api/types";
import { useApi } from "../../api/useApi";
import { useAuth } from "../../auth/AuthContext";
import { describeAccess, ROLE_LABELS } from "../../auth/format";
import { StatusMessage } from "../../components/StatusMessage";
import { Avatar, PageHeader } from "../../components/ui";
import { UserForm } from "./UserForm";

type FormState = { mode: "closed" } | { mode: "create" } | { mode: "edit"; user: User };

export function AdminUsers() {
  const { user: me } = useAuth();
  const [q, setQ] = useState("");
  const [role, setRole] = useState<Role | "">("");
  const [active, setActive] = useState<"" | "true" | "false">("");
  const [form, setForm] = useState<FormState>({ mode: "closed" });
  const [notice, setNotice] = useState<string | null>(null);

  const params = new URLSearchParams();
  if (q.trim()) params.set("q", q.trim());
  if (role) params.set("role", role);
  if (active) params.set("active", active);
  const users = useApi<UserList>(`/admin/users?${params}`);
  const programs = useApi<Program[]>("/academics/programs");

  function onSaved(u: User) {
    setNotice(form.mode === "create" ? `Created ${u.full_name}.` : `Saved changes to ${u.full_name}.`);
    setForm({ mode: "closed" });
    users.reload();
  }

  return (
    <>
      <PageHeader
        icon={UsersIcon}
        title="Users"
        description="Create accounts and assign roles and academic scope."
        actions={
          <button
            type="button"
            className="btn btn--primary"
            onClick={() => {
              setNotice(null);
              setForm({ mode: "create" });
            }}
            disabled={!programs.data}
          >
            <UserPlus size={17} aria-hidden="true" />
            New user
          </button>
        }
      />

      {notice && (
        <p className="form-success" role="status">
          <CircleCheck size={18} aria-hidden="true" />
          {notice}
        </p>
      )}

      {programs.error && (
        <StatusMessage kind="error" title="Couldn't load programs" onRetry={programs.reload}>
          {programs.error.message}
        </StatusMessage>
      )}

      {form.mode !== "closed" && programs.data && me && (
        <UserForm
          key={form.mode === "edit" ? form.user.id : "new"}
          programs={programs.data}
          editing={form.mode === "edit" ? form.user : null}
          currentUserId={me.id}
          onSaved={onSaved}
          onCancel={() => setForm({ mode: "closed" })}
        />
      )}

      <div className="filters" role="search">
        <div className="field">
          <label htmlFor="user-search">Search users</label>
          <input id="user-search" type="search" placeholder="Name or email" value={q} onChange={(e) => setQ(e.target.value)} />
        </div>
        <div className="field">
          <label htmlFor="user-role">Filter by role</label>
          <select id="user-role" value={role} onChange={(e) => setRole(e.target.value as Role | "")}>
            <option value="">All roles</option>
            <option value="admin">Admin</option>
            <option value="faculty">Faculty</option>
            <option value="student">Student</option>
          </select>
        </div>
        <div className="field">
          <label htmlFor="user-active">Filter by status</label>
          <select id="user-active" value={active} onChange={(e) => setActive(e.target.value as "" | "true" | "false")}>
            <option value="">Any status</option>
            <option value="true">Active</option>
            <option value="false">Deactivated</option>
          </select>
        </div>
      </div>

      {users.loading && !users.data && <StatusMessage kind="loading" title="Loading users…" />}
      {users.error && (
        <StatusMessage kind="error" title="Couldn't load users" onRetry={users.reload}>
          {users.error.message}
        </StatusMessage>
      )}
      {users.data && users.data.items.length === 0 && (
        <StatusMessage kind="empty" title="No users match these filters" />
      )}

      {users.data && users.data.items.length > 0 && (
        <div className="table-wrap">
          <table className="table">
            <caption className="visually-hidden">
              Users ({users.data.total})
            </caption>
            <thead>
              <tr>
                <th scope="col">Name</th>
                <th scope="col">Email</th>
                <th scope="col">Role</th>
                <th scope="col">Access</th>
                <th scope="col">Status</th>
                <th scope="col">
                  <span className="visually-hidden">Actions</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {users.data.items.map((u) => (
                <tr key={u.id}>
                  <td>
                    <span className="user-cell">
                      <Avatar name={u.full_name} size="sm" />
                      {u.full_name}
                    </span>
                  </td>
                  <td>{u.email}</td>
                  <td>
                    <span className={`badge badge--${u.role}`}>{ROLE_LABELS[u.role]}</span>
                  </td>
                  <td>{describeAccess(u)}</td>
                  <td>{u.is_active ? "Active" : <span className="muted">Deactivated</span>}</td>
                  <td>
                    <button
                      type="button"
                      className="btn btn--secondary btn--small"
                      onClick={() => {
                        setNotice(null);
                        setForm({ mode: "edit", user: u });
                      }}
                      disabled={!programs.data}
                      aria-label={`Edit ${u.full_name}`}
                    >
                      Edit
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="muted small">
            Showing {users.data.items.length} of {users.data.total}
          </p>
        </div>
      )}
    </>
  );
}
