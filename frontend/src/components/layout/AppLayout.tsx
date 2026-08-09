import { Outlet } from 'react-router-dom'
import { Sidebar } from './Sidebar'
import { Header } from './Header'
import { AgentCenterProvider } from '@/components/agents/AgentCenter'

export function AppLayout() {
  return (
    <AgentCenterProvider>
      <div className="flex h-[100dvh] overflow-hidden bg-background">
        <Sidebar />
        <div className="flex flex-1 flex-col overflow-hidden">
          <Header />
          <main className="flex-1 overflow-auto overscroll-contain">
            <div className="mx-auto w-full max-w-7xl px-3 pb-24 pt-4 sm:px-5 sm:py-6 md:px-10 md:py-10">
              <Outlet />
            </div>
          </main>
        </div>
      </div>
    </AgentCenterProvider>
  )
}
