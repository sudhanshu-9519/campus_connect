import { Route, Routes } from "react-router-dom";
import { RequireAuth, RequireRole } from "./auth/guards";
import { AppShell } from "./components/AppShell";
import { AcademicStructure } from "./pages/AcademicStructure";
import { AdminUsers } from "./pages/admin/Users";
import { Dashboard } from "./pages/Dashboard";
import { Directory } from "./pages/directory/Directory";
import { DirectoryProfileFormPage } from "./pages/directory/DirectoryProfileForm";
import { FacultyDetail } from "./pages/directory/FacultyDetail";
import { DocumentDetail } from "./pages/library/DocumentDetail";
import { DocumentFormPage } from "./pages/library/DocumentForm";
import { Library } from "./pages/library/Library";
import { Login } from "./pages/Login";
import { NotFound } from "./pages/NotFound";
import { AnnouncementFormPage } from "./pages/announcements/AnnouncementForm";
import { Announcements } from "./pages/announcements/Announcements";
import { Profile } from "./pages/Profile";

export function App() {
  return (
    <Routes>
      <Route path="login" element={<Login />} />
      <Route element={<RequireAuth />}>
        <Route element={<AppShell />}>
          <Route index element={<Dashboard />} />
          <Route path="library" element={<Library />} />
          <Route
            path="library/upload"
            element={
              <RequireRole roles={["admin", "faculty"]}>
                <DocumentFormPage />
              </RequireRole>
            }
          />
          <Route path="library/:id" element={<DocumentDetail />} />
          <Route
            path="library/:id/edit"
            element={
              <RequireRole roles={["admin", "faculty"]}>
                <DocumentFormPage />
              </RequireRole>
            }
          />
          <Route path="announcements" element={<Announcements />} />
          <Route
            path="announcements/new"
            element={
              <RequireRole roles={["admin", "faculty"]}>
                <AnnouncementFormPage />
              </RequireRole>
            }
          />
          <Route
            path="announcements/:id/edit"
            element={
              <RequireRole roles={["admin", "faculty"]}>
                <AnnouncementFormPage />
              </RequireRole>
            }
          />
          <Route
            path="academics"
            element={
              <RequireRole roles={["admin", "faculty"]}>
                <AcademicStructure />
              </RequireRole>
            }
          />
          <Route
            path="admin/users"
            element={
              <RequireRole roles={["admin"]}>
                <AdminUsers />
              </RequireRole>
            }
          />
          <Route path="directory" element={<Directory />} />
          <Route path="directory/me/edit" element={<DirectoryProfileFormPage />} />
          <Route path="directory/:id" element={<FacultyDetail />} />
          <Route path="directory/:id/edit" element={<DirectoryProfileFormPage />} />
          <Route path="profile" element={<Profile />} />
          <Route path="*" element={<NotFound />} />
        </Route>
      </Route>
    </Routes>
  );
}
