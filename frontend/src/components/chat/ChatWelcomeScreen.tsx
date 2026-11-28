import { memo } from 'react'
import { ExternalLink, Paperclip, Sparkles } from 'lucide-react'
import { cn } from '../../lib/cn'

const EXAMPLE_PROMPTS = [
  { text: 'Analyze top competitors in SaaS', icon: '📊' },
  { text: 'Write a Python script to process CSV data', icon: '🐍' },
  { text: 'Research 2026 AI agent trends', icon: '🔬' },
  { text: 'Debug CORS errors in FastAPI', icon: '🐛' },
]

interface ChatWelcomeScreenProps {
  onSelectPrompt: (prompt: string) => void
}

export const ChatWelcomeScreen = memo(function ChatWelcomeScreen({
  onSelectPrompt,
}: ChatWelcomeScreenProps) {
  return (
    <div className="flex flex-col items-center justify-center min-h-[65vh] animate-fade-in">
      <div className="relative mb-8">
        <div className="w-[72px] h-[72px] rounded-[20px] bg-gradient-to-br from-[#1456f0] via-[#3b82f6] to-[#818cf8] flex items-center justify-center shadow-[0_8px_30px_rgba(59,130,246,0.25)]">
          <Sparkles className="w-8 h-8 text-white" strokeWidth={1.5} />
        </div>
        <div className="absolute -top-1 -right-1 w-5 h-5 bg-emerald-400 border-[3px] border-white dark:border-[#0f0f1e] rounded-full shadow-sm" />
      </div>
      <h2 className="font-display text-[28px] font-semibold text-text-dark dark:text-gray-100 text-center tracking-[-0.02em]">
        What can I help you with?
      </h2>
      <p className="text-[15px] text-text-secondary dark:text-gray-400 text-center mt-2.5 max-w-[420px] leading-[1.6]">
        Core Agent spawns specialist AI agents, runs structured debates, searches the web, writes code, and delivers verified results.
      </p>
      <div className="mt-4 flex items-center gap-2 text-[12px] text-text-muted dark:text-gray-500">
        <Paperclip className="w-3.5 h-3.5" />
        <span>Attach PDF, DOCX, images, CSV, and more using 📎 or drag & drop</span>
      </div>
      <div className="mt-6 grid grid-cols-1 sm:grid-cols-2 gap-2.5 w-full max-w-[520px]">
        {EXAMPLE_PROMPTS.map((example) => (
          <button
            key={example.text}
            onClick={() => onSelectPrompt(example.text)}
            className={cn(
              'group flex items-center gap-3 px-4 py-3 rounded-[12px] border transition-all duration-200 text-left',
              'bg-white border-[#e5e7eb] hover:border-[#bfdbfe] hover:bg-[#f8faff] hover:shadow-[0_2px_8px_rgba(59,130,246,0.08)]',
              'dark:bg-[#1a1a2e] dark:border-[#2a2a45] dark:hover:border-[#3b82f6]/40 dark:hover:bg-[#1e1e35]',
            )}
          >
            <span className="text-lg shrink-0">{example.icon}</span>
            <span className="text-[13px] text-text-secondary dark:text-gray-400 group-hover:text-text-dark dark:group-hover:text-gray-200 transition-colors font-medium">
              {example.text}
            </span>
            <ExternalLink className="w-3.5 h-3.5 text-text-muted opacity-0 group-hover:opacity-100 transition-opacity ml-auto shrink-0" />
          </button>
        ))}
      </div>
    </div>
  )
})
