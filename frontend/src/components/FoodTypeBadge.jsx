export default function FoodTypeBadge({ foodType = 'VEG', compact = false }) {
  const config =
    foodType === 'NON_VEG'
      ? {
          border: 'border-rose-600',
          dot: 'bg-rose-600',
          bg: 'bg-rose-50 text-rose-800',
          label: 'NON-VEG',
        }
      : foodType === 'EGG'
        ? {
            border: 'border-amber-600',
            dot: 'bg-amber-500',
            bg: 'bg-amber-50 text-amber-800',
            label: 'EGG',
          }
        : {
            border: 'border-emerald-600',
            dot: 'bg-emerald-600',
            bg: 'bg-emerald-50 text-emerald-800',
            label: 'VEG',
          };

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 text-[10px] font-bold tracking-wide shadow-xs ${config.border} ${config.bg}`}
    >
      <span className={`inline-flex h-2.5 w-2.5 items-center justify-center rounded-xs border ${config.border} bg-white`}>
        <span className={`h-1.5 w-1.5 rounded-full ${config.dot}`} aria-hidden="true" />
      </span>
      {!compact && config.label}
    </span>
  );
}
