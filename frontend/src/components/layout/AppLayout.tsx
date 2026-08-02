import { Outlet } from 'react-router-dom'
import { Sidebar } from './Sidebar'
import { Header } from './Header'
import { AgentCenterProvider } from '@/components/agents/AgentCenter'

export function AppLayout() {
  return (
    <AgentCenterProvider>
      <div className="flex h-screen overflow-hidden bg-background">
        <Sidebar />
        <div className="flex flex-1 flex-col overflow-hidden">
          <Header />
          <main className="flex-1 overflow-auto">
            <div className="mx-auto w-full max-w-7xl px-6 py-8 md:px-10 md:py-10">
              <Outlet />
            </div>
          </main>
        </div>
      </div>
    </AgentCenterProvider>
  )
}
