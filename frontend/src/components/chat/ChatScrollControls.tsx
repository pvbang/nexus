import { memo } from 'react'
import { ChevronDown, ChevronUp } from 'lucide-react'
import { cn } from '../../lib/cn'

interface ChatScrollControlsProps {
  showScrollTop: boolean
  showScrollBottom: boolean
  unreadCount: number
  scrollProgress: number
  onScrollToTop: () => void
  onScrollToBottom: () => void
}

const PROGRESS_RING_CIRCUMFERENCE = 2 * Math.PI * 21

export const ChatScrollControls = memo(function ChatScrollControls({
  showScrollTop,
  showScrollBottom,
  unreadCount,
  scrollProgress,
  onScrollToTop,
  onScrollToBottom,
}: ChatScrollControlsProps) {
  return (
    <>
      <button
        onClick={onScrollToTop}
        className={cn(
          'chat-scroll-btn-base absolute top-4 right-4 z-10 w-11 h-11 rounded-full flex items-center justify-center group',
          showScrollTop ? 'chat-scroll-btn-visible' : 'chat-scroll-btn-hidden',
        )}
        title="Scroll to top"
        aria-label="Scroll to top"
        tabIndex={showScrollTop ? 0 : -1}
      >
        <ChevronUp
          className="w-[18px] h-[18px] text-[#6b7280] dark:text-[#a0a0b8] group-hover:text-[#3b82f6] dark:group-hover:text-[#60a5fa] transition-colors duration-200"
          strokeWidth={2.5}
        />
      </button>

      <button
        onClick={onScrollToBottom}
        className={cn(
          'chat-scroll-btn-base absolute bottom-4 right-4 z-10 w-11 h-11 rounded-full flex items-center justify-center group',
          showScrollBottom
            ? unreadCount > 0
              ? 'chat-scroll-btn-visible chat-scroll-btn--has-unread'
              : 'chat-scroll-btn-visible'
            : 'chat-scroll-btn-hidden',
        )}
        title={
          unreadCount > 0
            ? `${unreadCount} new message${unreadCount > 1 ? 's' : ''}`
            : 'Scroll to bottom'
        }
        aria-label={
          unreadCount > 0
            ? `Scroll to bottom (${unreadCount} unread)`
            : 'Scroll to bottom'
        }
        tabIndex={showScrollBottom ? 0 : -1}
      >
        <svg className="chat-scroll-progress-ring" viewBox="0 0 48 48">
          <circle className="track" cx="24" cy="24" r="21" />
          <circle
            className="progress"
            cx="24"
            cy="24"
            r="21"
            strokeDasharray={`${PROGRESS_RING_CIRCUMFERENCE}`}
            strokeDashoffset={`${PROGRESS_RING_CIRCUMFERENCE * (1 - scrollProgress)}`}
          />
        </svg>
        <ChevronDown
          className="w-[18px] h-[18px] text-[#6b7280] dark:text-[#a0a0b8] group-hover:text-[#3b82f6] dark:group-hover:text-[#60a5fa] transition-colors duration-200"
          strokeWidth={2.5}
        />
        {unreadCount > 0 && (
          <span className="chat-scroll-badge">
            {unreadCount > 99 ? '99+' : unreadCount}
          </span>
        )}
      </button>
    </>
  )
})
