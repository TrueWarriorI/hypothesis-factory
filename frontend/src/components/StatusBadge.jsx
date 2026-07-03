// Бейдж статуса гипотезы. Использует реальные статусы системы
// (pending, accepted, rejected), а не произвольные подписи, поскольку
// бейдж должен отражать фактическое состояние данных, а не только
// визуальный стиль референсного макета.

const STATUS_CONFIG = {
  pending: { label: "НА ПРОВЕРКЕ", className: "bg-amber-100 text-amber-700" },
  accepted: { label: "ПРИНЯТА", className: "bg-green-100 text-green-700" },
  rejected: { label: "ОТКЛОНЕНА", className: "bg-slate-200 text-slate-500" },
};

export default function StatusBadge({ status }) {
  const config = STATUS_CONFIG[status] || STATUS_CONFIG.pending;

  return (
    <span className={`text-xs font-medium px-2.5 py-1 rounded-full ${config.className}`}>
      {config.label}
    </span>
  );
}
