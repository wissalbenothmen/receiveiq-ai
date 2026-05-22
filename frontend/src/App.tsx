import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import LoginPage from './pages/LoginPage'
import DashboardPage from './pages/DashboardPage'
import ReceiptsPage from './pages/ReceiptsPage'
import DocumentsPage from './pages/DocumentsPage'
import DiscrepanciesPage from './pages/DiscrepanciesPage'
import DamagePage from './pages/DamagePage'
import VendorsPage from './pages/VendorsPage'
import PurchaseOrdersPage from './pages/PurchaseOrdersPage'
import ColdChainPage from './pages/ColdChainPage'
import AnalyticsPage from './pages/AnalyticsPage'
import Layout from './components/Layout'

function PrivateRoute({ children }: { children: React.ReactNode }) {
  return localStorage.getItem('token') ? <>{children}</> : <Navigate to="/login?session=expired" replace />
}

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/" element={<PrivateRoute><Layout /></PrivateRoute>}>
          <Route index element={<Navigate to="/dashboard" replace />} />
          <Route path="dashboard" element={<DashboardPage />} />
          <Route path="receipts" element={<ReceiptsPage />} />
          <Route path="documents" element={<DocumentsPage />} />
          <Route path="discrepancies" element={<DiscrepanciesPage />} />
          <Route path="damage" element={<DamagePage />} />
          <Route path="vendors" element={<VendorsPage />} />
          <Route path="purchase-orders" element={<PurchaseOrdersPage />} />
          <Route path="cold-chain" element={<ColdChainPage />} />
          <Route path="analytics" element={<AnalyticsPage />} />
        </Route>
      </Routes>
    </BrowserRouter>
  )
}
