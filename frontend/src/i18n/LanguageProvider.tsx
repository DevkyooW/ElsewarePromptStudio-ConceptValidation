import { createContext, useContext, useMemo, useState, type ReactNode } from 'react'

export type Language = 'en' | 'zh-CN'

const STORAGE_KEY = 'elseware-language'

const zhCN: Record<string, string> = {
  Dashboard: '仪表盘',
  Overview: '概览',
  Projects: '项目',
  Workspaces: '工作空间',
  Configuration: '配置',
  'System settings': '系统设置',
  Annotations: '标注',
  'Quality tracking': '质量追踪',
  Team: '团队',
  Accounts: '账户',
  Collapse: '收起',
  'System ready': '系统就绪',
  'Setup required': '需要初始化',
  'Sign out': '退出登录',
  Notifications: '通知',
  English: 'English',
  'Simplified Chinese': '简体中文',
  'Sign in': '登录',
  'Create account': '创建账户',
  'Continue to Elseware Prompt Studio.': '登录 Elseware Prompt Studio。',
  'Self-register to join the workspace.': '自主注册并加入工作空间。',
  Name: '姓名',
  Email: '邮箱',
  Password: '密码',
  'Please wait...': '请稍候...',
  'Forgot password': '忘记密码',
  'Already have an account?': '已有账户？',
  'Recover password': '找回密码',
  'Account email': '账户邮箱',
  Request: '发送请求',
  'Reset token': '重置令牌',
  'New password': '新密码',
  'Set new password': '设置新密码',
  'Back to sign in': '返回登录',
  'Reset token created.': '重置令牌已生成。',
  'If the account exists, a reset flow has been started.': '如果该账户存在，重置流程已启动。',
  'Password reset. You can sign in now.': '密码已重置，现在可以登录。',
  'Reset failed': '重置失败',
  Welcome: '欢迎',
  Database: '数据库',
  Redis: 'Redis',
  Security: '安全',
  AI: 'AI',
  Storage: '存储',
  Admin: '管理员',
  Complete: '完成',
  Back: '上一步',
  Next: '下一步',
  'Finish setup': '完成初始化',
  'Loading…': '加载中…',
  'Finishing…': '正在完成…',
  'Step {current} / {total}': '第 {current} / {total} 步',
  'Welcome aboard': '欢迎使用',
  'This wizard walks you through the initial setup. All required components are bundled — no extra downloads needed.': '本向导将带你完成初始设置。所需组件均已包含，无需额外下载。',
  'Database connection (PostgreSQL)': '数据库连接（PostgreSQL）',
  'Redis for caching & rate limiting': '用于缓存与限流的 Redis',
  'Security (JWT, CORS, rate limits)': '安全设置（JWT、CORS、限流）',
  'AI model routing (9router)': 'AI 模型路由（9router）',
  'Storage paths': '存储路径',
  'Admin account': '管理员账户',
  'Connection URL': '连接地址',
  'Used for caching and rate limiting.': '用于缓存与访问频率限制。',
  'Security Settings': '安全设置',
  'A JWT secret will be auto-generated. Review the CORS origins carefully.': '系统将自动生成 JWT 密钥，请仔细确认 CORS 来源。',
  'JWT Secret': 'JWT 密钥',
  'A secure random secret will be generated for you.': '系统会为你生成安全的随机密钥。',
  'CORS Origins': 'CORS 来源',
  'Comma-separated list of allowed origins.': '用英文逗号分隔允许访问的来源。',
  'AI Models': 'AI 模型',
  'Agent Engines': 'Agent 引擎',
  'Use 9router for unified routing, or plug in direct API keys.': '使用 9router 统一路由，或配置直连 API 密钥。',
  'Use 9router for model routing': '使用 9router 进行模型路由',
  '9router Endpoint': '9router 地址',
  'Configure on-disk paths for data and assets.': '配置数据和资源文件的磁盘路径。',
  'Data Directory': '数据目录',
  'Assets Directory': '资源目录',
  "You're all set!": '准备就绪！',
  'Click Finish setup to complete the onboarding process and run a final preflight check.': '点击“完成初始化”以结束向导并运行最终预检。',
  'What happens next': '接下来会发生什么',
  'Configuration files are saved to disk': '配置文件将保存到磁盘',
  'Connectivity checks run against each service': '系统将检查每个服务的连通性',
  "You're taken to the dashboard": '随后将进入仪表盘',
  'Prompt · Annotate · Improve · Export': '提示词 · 标注 · 优化 · 导出',
  'Generate, annotate, and refine cinematic prompts. Track quality, gather feedback, and ship training-ready data — all in one place.': '生成、标注并优化影视提示词。追踪质量、汇集反馈，并导出可用于训练的数据。',
  'Start with Annotations': '开始标注',
  'Configure system': '配置系统',
  'At a glance': '一览',
  'Hover any tile for a closer look': '悬停在卡片上可查看详情',
  'Avg quality': '平均质量',
  Ready: '就绪',
  'Configure system settings and modules': '配置系统设置与功能模块',
  'Create a project and import scripts': '创建项目并导入剧本',
  'Generate structured prompts with AI': '使用 AI 生成结构化提示词',
  'Annotate, edit, and compare prompts': '标注、编辑并对比提示词',
  'Export refined data for fine-tuning': '导出优化后的微调数据',
  'Getting started': '快速开始',
  'Quick actions': '快捷操作',
  'Open Annotations': '打开标注',
  'System Configuration': '系统配置',
  Tip: '提示',
  'Toggle the theme from the header — auto follows your OS.': '可在顶栏切换主题，自动模式会跟随系统设置。',
  'Create workspaces for scripts, knowledge bases, prompts, assets, and annotations.': '为剧本、知识库、提示词、资源和标注创建协作空间。',
  'Project list': '项目列表',
  'Active: {name}': '当前项目：{name}',
  'No projects yet.': '暂无项目。',
  'Create project': '创建项目',
  'Project name': '项目名称',
  Description: '描述',
  'Project type': '项目类型',
  'Add member': '添加成员',
  Create: '创建',
  'Vertical drama': '竖屏短剧',
  'Horizontal drama': '横屏剧集',
  Film: '电影',
  Short: '短片',
  'Add to active project': '添加到当前项目',
  'Member email': '成员邮箱',
  'Editor': '编辑者',
  Viewer: '只读成员',
  'Team administration is available to administrators.': '仅管理员可以管理团队账户。',
  'Manage administrators, members, and read-only viewers.': '管理管理员、成员和只读账户。',
  'Temporary password': '临时密码',
  Member: '成员',
  'Create member': '创建成员',
  Disable: '停用',
  Activate: '启用',
  admin: '管理员',
  member: '成员',
  viewer: '只读成员',
  active: '启用中',
  disabled: '已停用',
  'System configuration': '系统配置',
  'Edit global settings and per-module configuration. File conflicts are resolved in favor of the on-disk file.': '编辑全局设置和模块配置。发生文件冲突时将以磁盘上的文件为准。',
  'Files are auto-synced': '文件会自动同步',
  "Initial setup — let's get your system ready.": '初始设置，开始让系统准备就绪。',
  General: '常规',
  Global: '全局',
  Modules: '模块',
  'Select a configuration section': '选择一个配置项',
  Module: '模块',
  'Save changes': '保存修改',
  'Open 9router console': '打开 9router 控制台',
  'Add item': '添加一项',
  'Remove item': '删除此项',
  'No items': '暂无项目',
  'Saving…': '保存中…',
  'Configuration saved successfully': '配置已成功保存',
  'Failed to save configuration': '保存配置失败',
  Settings: '设置',
  'No configuration values for this section.': '该配置项暂无可编辑的值。',
  'Quality statistics': '质量统计',
  samples: '条样本',
  'Average quality score': '平均质量评分',
  'Common improvements': '常见改进项',
  'No improvements recorded yet.': '暂无改进记录。',
  Batches: '批次',
  'No annotations yet': '暂无标注',
  'Generate prompts to create your first annotation.': '生成提示词后即可创建第一条标注。',
  'Export annotations': '导出标注',
  Format: '格式',
  Cancel: '取消',
  Export: '导出',
  Pending: '等待中',
  Comparing: '对比中',
  Edited: '已编辑',
}

interface LanguageContextValue {
  language: Language
  setLanguage: (language: Language) => void
  t: (text: string, values?: Record<string, string | number>) => string
}

const LanguageContext = createContext<LanguageContextValue | null>(null)

function readLanguage(): Language {
  if (typeof window === 'undefined') return 'en'
  return localStorage.getItem(STORAGE_KEY) === 'zh-CN' ? 'zh-CN' : 'en'
}

export function LanguageProvider({ children }: { children: ReactNode }) {
  const [language, setLanguageState] = useState<Language>(readLanguage)

  const setLanguage = (next: Language) => {
    setLanguageState(next)
    document.documentElement.lang = next
    localStorage.setItem(STORAGE_KEY, next)
  }

  const value = useMemo(() => ({
    language,
    setLanguage,
    t: (text: string, values: Record<string, string | number> = {}) => {
      let translated = language === 'zh-CN' ? (zhCN[text] || text) : text
      Object.entries(values).forEach(([key, value]) => {
        translated = translated.replace(`{${key}}`, String(value))
      })
      return translated
    },
  }), [language])

  return <LanguageContext.Provider value={value}>{children}</LanguageContext.Provider>
}

export function useLanguage() {
  const context = useContext(LanguageContext)
  if (!context) throw new Error('useLanguage must be used within LanguageProvider')
  return context
}
