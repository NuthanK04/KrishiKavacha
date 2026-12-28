import { lazy, Suspense } from 'react'
import { createBrowserRouter, RouterProvider } from 'react-router'
import { AppLayout } from '@/components/layout/AppLayout'
import { Skeleton } from '@/components/ui/feedback'
import { RequireRole } from '@/routes/guards'
import Home from '@/pages/Home'
import { NotFound } from '@/pages/NotFound'

// Everything except the home page is loaded on demand to keep the first load small.
const MarketPrices = lazy(() => import('@/pages/MarketPrices'))
const MarketComparison = lazy(() => import('@/pages/MarketComparison'))
const PriceHistory = lazy(() => import('@/pages/PriceHistory'))
const FairPriceCalculator = lazy(() => import('@/pages/FairPriceCalculator'))
const BestMarket = lazy(() => import('@/pages/BestMarket'))
const MarketInsights = lazy(() => import('@/pages/MarketInsights'))
const Login = lazy(() => import('@/pages/Login'))
const Register = lazy(() => import('@/pages/Register'))
const FarmerDashboard = lazy(() => import('@/pages/FarmerDashboard'))
const About = lazy(() => import('@/pages/About'))
const AdminDashboard = lazy(() => import('@/pages/admin/AdminDashboard'))

const fallback = (
  <div className="mx-auto max-w-6xl space-y-4 px-4 py-10">
    <Skeleton className="h-10 w-72" />
    <Skeleton className="h-64" />
  </div>
)
const page = (node: React.ReactNode) => <Suspense fallback={fallback}>{node}</Suspense>

const routes = [
  {
    element: <AppLayout />,
    children: [
      { index: true, element: <Home /> },
      { path: 'prices', element: page(<MarketPrices />) },
      { path: 'compare', element: page(<MarketComparison />) },
      { path: 'history', element: page(<PriceHistory />) },
      { path: 'check-offer', element: page(<FairPriceCalculator />) },
      { path: 'best-market', element: page(<BestMarket />) },
      { path: 'insights', element: page(<MarketInsights />) },
      { path: 'login', element: page(<Login />) },
      { path: 'register', element: page(<Register />) },
      { path: 'about', element: page(<About />) },
      {
        path: 'dashboard',
        element: <RequireRole role="farmer">{page(<FarmerDashboard />)}</RequireRole>,
      },
      {
        path: 'admin',
        element: <RequireRole role="admin">{page(<AdminDashboard />)}</RequireRole>,
      },
      { path: '*', element: <NotFound /> },
    ],
  },
]

const router = createBrowserRouter(routes)

export default function App() {
  return <RouterProvider router={router} />
}
