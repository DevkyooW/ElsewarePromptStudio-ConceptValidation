import { useEffect, useState } from 'react'
import { Routes, Route, Navigate, useNavigate } from 'react-router-dom'
import { AppLayout } from '@/components/layout/AppLayout'
import { Dashboard } from '@/pages/Dashboard'
import { OnboardingPage } from '@/pages/OnboardingPage'
import { ConfigPage } from '@/pages/ConfigPage'
import { AnnotationsPage } from '@/pages/AnnotationsPage'
import { AuthPage } from '@/pages/AuthPage'
import { ForgotPasswordPage } from '@/pages/ForgotPasswordPage'
import { ProjectsPage } from '@/pages/ProjectsPage'
import { TeamPage } from '@/pages/TeamPage'
import { ProjectWorkspacePage } from '@/pages/ProjectWorkspacePage'
import { useAppStore } from '@/stores/appStore'
import { useAuthStore } from '@/stores/authStore'
import { checkOnboardNeeded } from '@/api/onboard'
import { getMe } from '@/api/auth'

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
          } catch {
            logout()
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
        <Route path="config" element={<ConfigPage />} />
        <Route path="annotations" element={<AnnotationsPage />} />
        <Route path="team" element={<TeamPage />} />
      </Route>
    </Routes>
  )
}

export default function App() {
  return <AppRoutes />
}
