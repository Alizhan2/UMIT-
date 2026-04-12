interface ConfidenceGaugeProps {
  value: number   // 0–1
  probability: number  // 0–1
}

export const ConfidenceGauge: React.FC<ConfidenceGaugeProps> = ({ value, probability }) => {
  const pct = Math.round(value * 100)
  const prob = Math.round(probability * 100)
  const radius = 52
  const circumference = 2 * Math.PI * radius
  const dash = (value * circumference * 0.75).toFixed(1)

  const color =
    probability >= 0.7 ? '#ef4444' : probability >= 0.4 ? '#f59e0b' : '#10b981'

  return (
    <div className="flex flex-col items-center gap-2">
      <div className="relative w-36 h-36">
        <svg viewBox="0 0 120 120" className="w-full h-full -rotate-[135deg]">
          {/* Track */}
          <circle
            cx="60" cy="60" r={radius}
            fill="none"
            stroke="#1e293b"
            strokeWidth="10"
            strokeDasharray={`${(circumference * 0.75).toFixed(1)} ${circumference}`}
            strokeLinecap="round"
          />
          {/* Value arc */}
          <circle
            cx="60" cy="60" r={radius}
            fill="none"
            stroke={color}
            strokeWidth="10"
            strokeDasharray={`${dash} ${circumference}`}
            strokeLinecap="round"
            style={{ transition: 'stroke-dasharray 1s ease-out, stroke 0.5s ease' }}
          />
        </svg>
        {/* Center text */}
        <div className="absolute inset-0 flex flex-col items-center justify-center">
          <span className="text-2xl font-bold text-white">{prob}%</span>
          <span className="text-xs text-surface-600">вероятность</span>
        </div>
      </div>
      <div className="text-center">
        <p className="text-xs text-surface-600">Уверенность модели</p>
        <div className="mt-1 h-1.5 w-24 rounded-full bg-surface-700 overflow-hidden">
          <div
            className="h-full rounded-full bg-primary-500 transition-all duration-1000"
            style={{ width: `${pct}%` }}
          />
        </div>
        <p className="mt-1 text-xs text-white font-medium">{pct}%</p>
      </div>
    </div>
  )
}
