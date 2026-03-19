import { BrowserRouter, Routes, Route } from 'react-router-dom';
import Layout from './components/Layout';
import Dashboard from './pages/Dashboard';
import BotDetail from './pages/BotDetail';
import McpIntegrations from './pages/McpIntegrations';
import Schedules from './pages/Schedules';

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<Layout />}>
          <Route path="/" element={<Dashboard />} />
          <Route path="/bots/new" element={<BotDetail />} />
          <Route path="/bots/:name" element={<BotDetail />} />
          <Route path="/mcps" element={<McpIntegrations />} />
          <Route path="/schedules" element={<Schedules />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
