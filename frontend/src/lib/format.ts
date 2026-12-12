export function formatTime(value: number): string {
  const date = new Date(value)
  return new Intl.DateTimeFormat('zh-CN', {
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  }).format(date)
}

export function formatRelativeTime(value: number): string {
  const delta = Date.now() - value
  const minute = 60 * 1000
  const hour = 60 * minute
  const day = 24 * hour

  if (delta < minute) return '刚刚'
  if (delta < hour) return `${Math.floor(delta / minute)} 分钟前`
  if (delta < day) return `${Math.floor(delta / hour)} 小时前`
  if (delta < 7 * day) return `${Math.floor(delta / day)} 天前`
  return new Intl.DateTimeFormat('zh-CN', {
    month: 'numeric',
    day: 'numeric',
  }).format(new Date(value))
}

export function truncateText(text: string, maxLength: number): string {
  return Array.from(text).slice(0, maxLength).join('')
}

export function makeTitle(text: string): string {
  const compact = text.replace(/\s+/g, ' ').trim()
  return truncateText(compact, 16) || '新的对话'
}
