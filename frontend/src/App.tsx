import { lazy, Suspense, useEffect, useState } from 'react'
import { Routes, Route, Navigate, useNavigate } from 'react-router-dom'
import axios from 'axios'
import { AppLayout } from '@/components/layout/AppLayout'
import { useAppStore } from '@/stores/appStore'
import { useAuthStore } from '@/stores/authStore'
import { checkOnboardNeeded } from '@/api/onboard'
import { getMe } from '@/api/auth'

const Dashboard = lazy(() => import('@/pages/Dashboard').then(({ Dashboard }) => ({ default: Dashboard })))
const OnboardingPage = lazy(() => import('@/pages/OnboardingPage').then(({ OnboardingPage }) => ({ default: OnboardingPage })))
const ConfigPage = lazy(() => import('@/pages/ConfigPage').then(({ ConfigPage }) => ({ default: ConfigPage })))
const AnnotationsPage = lazy(() => import('@/pages/AnnotationsPage').then(({ AnnotationsPage }) => ({ default: AnnotationsPage })))
const AuthPage = lazy(() => import('@/pages/AuthPage').then(({ AuthPage }) => ({ default: AuthPage })))
const ForgotPasswordPage = lazy(() => import('@/pages/ForgotPasswordPage').then(({ ForgotPasswordPage }) => ({ default: ForgotPasswordPage })))
const ProjectsPage = lazy(() => import('@/pages/ProjectsPage').then(({ ProjectsPage }) => ({ default: ProjectsPage })))
const TeamPage = lazy(() => import('@/pages/TeamPage').then(({ TeamPage }) => ({ default: TeamPage })))
const AccountPage = lazy(() => import('@/pages/AccountPage').then(({ AccountPage }) => ({ default: AccountPage })))
const ProjectWorkspacePage = lazy(() => import('@/pages/ProjectWorkspacePage').then(({ ProjectWorkspacePage }) => ({ default: ProjectWorkspacePage })))
const TaskCenterPage = lazy(() => import('@/pages/TaskCenterPage').then(({ TaskCenterPage }) => ({ default: TaskCenterPage })))
const ImageGenPage = lazy(() => import('@/pages/ImageGenPage').then(({ ImageGenPage }) => ({ default: ImageGenPage })))

function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { isOnboarded } = useAppStore()
  const { isAuthenticated } = useAuthStore()

  if (!isOnboarded) {
    return <Navigate to="/onboard" replace />
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" replace />
  }

  return <>{children}</>
}

function AppRoutes() {
  const navigate = useNavigate()
  const { isOnboarded, setOnboarded } = useAppStore()
  const { token, setUser, logout } = useAuthStore()
  const [isChecking, setIsChecking] = useState(true)

  useEffect(() => {
    async function checkOnboard() {
      try {
        const result = await checkOnboardNeeded()
        setOnboarded(result.onboarded)

        // Redirect if not onboarded
        if (!result.onboarded) {
          navigate('/onboard')
        } else if (token) {
          try {
            const user = await getMe()
            setUser(user)
          } catch (error) {
            // Rapid reloads abort in-flight requests. Only a confirmed 401 means
            // the persisted credential is invalid and should destroy the session.
            if (axios.isAxiosError(error) && error.response?.status === 401) {
              logout()
            } else if (!axios.isCancel(error)) {
              console.error('Failed to restore authenticated user:', error)
            }
          }
        }
      } catch (err) {
        console.error('Failed to check onboard status:', err)
        // Assume onboarded if check fails
        setOnboarded(true)
      } finally {
        setIsChecking(false)
      }
    }

    checkOnboard()
  }, [])

  if (isChecking) {
    return (
      <div className="flex h-screen items-center justify-center">
        <div className="h-8 w-8 animate-spin rounded-full border-4 border-primary border-t-transparent" />
      </div>
    )
  }

  return (
    <Suspense fallback={<PageLoading />}>
      <Routes>
      <Route path="/onboard" element={<OnboardingPage />} />
      <Route path="/login" element={<AuthPage mode="login" />} />
      <Route path="/register" element={<AuthPage mode="register" />} />
      <Route path="/forgot-password" element={<ForgotPasswordPage />} />
      <Route
        path="/"
        element={
          <ProtectedRoute>
            <AppLayout />
          </ProtectedRoute>
        }
      >
        <Route index element={<Dashboard />} />
        <Route path="projects" element={<ProjectsPage />} />
        <Route path="projects/:projectId" element={<ProjectWorkspacePage />} />
        <Route path="tasks" element={<TaskCenterPage />} />
        <Route path="imagegen" element={<ImageGenPage />} />
        <Route path="config" element={<ConfigPage />} />
        <Route path="annotations" element={<AnnotationsPage />} />
        <Route path="team" element={<TeamPage />} />
        <Route path="account" element={<AccountPage />} />
      </Route>
      </Routes>
    </Suspense>
  )
}

function PageLoading() {
  return (
    <div className="flex h-screen items-center justify-center">
      <div className="h-8 w-8 animate-spin rounded-full border-4 border-primary border-t-transparent" />
    </div>
  )
}

export default function App() {
  return <AppRoutes />
}

