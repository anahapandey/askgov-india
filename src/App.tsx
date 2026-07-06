import { BrowserRouter, Routes, Route } from 'react-router-dom';
import Sidebar from './components/Sidebar';
import Home from './pages/Home';
import SectorDashboard from './pages/SectorDashboard';
import CategoryPage from './pages/CategoryPage';
import SearchResults from './pages/SearchResults';
import ActivitiesList from './pages/ActivitiesList';
import ActivityDetail from './pages/ActivityDetail';
import Coverage from './pages/Coverage';

function SectorLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex min-h-screen">
      <Sidebar />
      <main className="flex-1">{children}</main>
    </div>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Home />} />
        <Route path="/sector/:sector" element={<SectorLayout><SectorDashboard /></SectorLayout>} />
        <Route path="/sector/:sector/category/:category" element={<SectorLayout><CategoryPage /></SectorLayout>} />
        <Route path="/sector/:sector/search" element={<SectorLayout><SearchResults /></SectorLayout>} />
        <Route path="/sector/:sector/activities" element={<SectorLayout><ActivitiesList /></SectorLayout>} />
        <Route path="/sector/:sector/activity/:activityId" element={<SectorLayout><ActivityDetail /></SectorLayout>} />
        <Route path="/sector/:sector/coverage" element={<SectorLayout><Coverage /></SectorLayout>} />
      </Routes>
    </BrowserRouter>
  );
}
