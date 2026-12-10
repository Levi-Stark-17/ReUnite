import { Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "./auth.jsx";
import { AdminLayout, PublicLayout } from "./components/Layouts.jsx";

import Home from "./pages/Home.jsx";
import ReportPage from "./pages/ReportPage.jsx";
import Track from "./pages/Track.jsx";
import Claim from "./pages/Claim.jsx";
import Collect from "./pages/Collect.jsx";
import CollectItem from "./pages/CollectItem.jsx";
import CollectRequestStatus from "./pages/CollectRequestStatus.jsx";
import NotFound from "./pages/NotFound.jsx";

import AdminLogin from "./pages/admin/AdminLogin.jsx";
import Dashboard from "./pages/admin/Dashboard.jsx";
import Reports from "./pages/admin/Reports.jsx";
import Matches from "./pages/admin/Matches.jsx";
import Claims from "./pages/admin/Claims.jsx";
import Items from "./pages/admin/Items.jsx";
import CollectionRequests from "./pages/admin/CollectionRequests.jsx";
import Handovers from "./pages/admin/Handovers.jsx";
import Audit from "./pages/admin/Audit.jsx";

/** Admin pages need a token; without one go to the login page. */
function RequireAdmin() {
  const { token } = useAuth();
  return token ? <AdminLayout /> : <Navigate to="/admin/login" replace />;
}

export default function App() {
  return (
    <Routes>
      <Route element={<PublicLayout />}>
        <Route index element={<Home />} />
        <Route path="report/lost" element={<ReportPage type="LOST" />} />
        <Route path="report/found" element={<ReportPage type="FOUND" />} />
        <Route path="track" element={<Track />} />
        <Route path="track/:code" element={<Track />} />
        <Route path="claim" element={<Claim />} />
        <Route path="claim/:code" element={<Claim />} />
        <Route path="collect" element={<Collect />} />
        <Route path="collect/requests/:ref" element={<CollectRequestStatus />} />
        <Route path="collect/:code" element={<CollectItem />} />
        <Route path="*" element={<NotFound />} />
      </Route>

      <Route path="admin/login" element={<AdminLogin />} />
      <Route path="admin" element={<RequireAdmin />}>
        <Route index element={<Dashboard />} />
        <Route path="reports" element={<Reports />} />
        <Route path="matches" element={<Matches />} />
        <Route path="claims" element={<Claims />} />
        <Route path="items" element={<Items />} />
        <Route path="collection" element={<CollectionRequests />} />
        <Route path="handovers" element={<Handovers />} />
        <Route path="audit" element={<Audit />} />
      </Route>
    </Routes>
  );
}
