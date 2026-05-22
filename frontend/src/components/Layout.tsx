import { Outlet, NavLink, useNavigate } from 'react-router-dom'
import {
  LayoutDashboard, Package, FileText, AlertTriangle,
  Camera, ClipboardList, Thermometer, BarChart3, LogOut, Truck
} from 'lucide-react'

function SidebarLogo() {
  return (
    <div className="px-5 py-5 border-b border-slate-700">
      <div className="flex items-center gap-3">
        <div className="w-9 h-9 bg-blue-500 rounded-xl flex items-center justify-center shadow-lg shrink-0">
          <Package size={18} className="text-white" />
        </div>
        <div>
          <div className="flex items-baseline gap-0.5">
            <span className="text-white font-bold text-base tracking-tight leading-none">ReceiveIQ</span>
            <span className="text-blue-400 font-bold text-base tracking-tight leading-none"> AI</span>
          </div>
          <p className="text-slate-400 text-[10px] mt-0.5 leading-none">Warehouse Intelligence</p>
        </div>
      </div>
    </div>
  )
}

const nav = [
  { to: '/dashboard', icon: LayoutDashboard, label: 'Dashboard' },
  { to: '/receipts', icon: Package, label: 'Receipts' },
  { to: '/purchase-orders', icon: ClipboardList, label: 'Purchase Orders' },
  { to: '/documents', icon: FileText, label: 'Documents' },
  { to: '/discrepancies', icon: AlertTriangle, label: 'Discrepancies' },
  { to: '/damage', icon: Camera, label: 'Damage Assessment' },
  { to: '/cold-chain', icon: Thermometer, label: 'Cold Chain' },
  { to: '/vendors', icon: Truck, label: 'Vendors' },
  { to: '/analytics', icon: BarChart3, label: 'Analytics' },
]

export default function Layout() {
  const navigate = useNavigate()
  const logout = () => { localStorage.removeItem('token'); navigate('/login') }

  return (
    <div className="flex h-screen bg-gray-50">
      <aside className="w-64 bg-slate-900 text-white flex flex-col">
        <SidebarLogo />
        <nav className="flex-1 px-3 py-4 space-y-0.5 overflow-y-auto">
          {nav.map(({ to, icon: Icon, label }) => (
            <NavLink
              key={to}
              to={to}
              className={({ isActive }) =>
                `flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                  isActive
                    ? 'bg-blue-600 text-white'
                    : 'text-slate-300 hover:bg-slate-800 hover:text-white'
                }`
              }
            >
              <Icon size={18} />
              {label}
            </NavLink>
          ))}
        </nav>
        <div className="px-3 py-4 border-t border-slate-700">
          <button
            onClick={logout}
            className="flex items-center gap-3 px-3 py-2 rounded-lg text-sm text-slate-300 hover:bg-slate-800 hover:text-white w-full transition-colors"
          >
            <LogOut size={18} />
            Logout
          </button>
        </div>
      </aside>
      <main className="flex-1 overflow-y-auto">
        <Outlet />
      </main>
    </div>
  )
}
