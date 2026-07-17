/** Badges showing which tools were consulted. */

interface SourceBadgesProps {
  tools: string[]
}

export function SourceBadges({ tools }: SourceBadgesProps) {
  if (!tools || tools.length === 0) return null

  return (
    <div className="flex flex-wrap gap-1 mt-2">
      {tools.map(tool => (
        <span
          key={tool}
          className="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium bg-blue-50 text-blue-700 border border-blue-200"
        >
          {tool.replace(/_tool$/, '').replace(/_/g, ' ')}
        </span>
      ))}
    </div>
  )
}
