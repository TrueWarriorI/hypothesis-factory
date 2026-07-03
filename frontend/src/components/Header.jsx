// Хедер приложения. Отображает логотип, название и краткое описание
// проекта слева, кнопки открытия информационных модальных окон справа.
// Авторизация в системе не предусмотрена, поэтому персонализированные
// данные пользователя отсутствуют.

export default function Header({ onOpenAbout, onOpenDocs }) {
  return (
    <header className="relative z-10 bg-white/80 backdrop-blur-sm border-b border-slate-200 px-6 py-4">
      <div className="max-w-6xl mx-auto flex items-center justify-between">
        <div className="flex items-center gap-3">
          <LogoIcon />
          <div>
            <h1 className="text-lg font-semibold text-slate-900 leading-tight">
              Фабрика гипотез
            </h1>
            <p className="text-xs text-slate-500 leading-tight">
              Генерация исследовательских гипотез для обогащения полезных ископаемых
            </p>
          </div>
        </div>

        <div className="flex items-center gap-5">
          <NavLink label="О проекте" icon={<InfoIcon />} onClick={onOpenAbout} />
          <NavLink label="Документация" icon={<DocsIcon />} onClick={onOpenDocs} />
        </div>
      </div>
    </header>
  );
}

function NavLink({ label, icon, onClick }) {
  return (
    <button
      onClick={onClick}
      className="flex items-center gap-1.5 text-sm text-slate-500 hover:text-slate-800 transition-colors"
    >
      {icon}
      {label}
    </button>
  );
}

function LogoIcon() {
  return (
    <svg width="36" height="36" viewBox="0 0 36 36" fill="none">
      <circle cx="18" cy="18" r="17" stroke="#2563eb" strokeWidth="1.5" opacity="0.3" />
      <circle cx="18" cy="18" r="3" fill="#2563eb" />
      <ellipse cx="18" cy="18" rx="14" ry="6" stroke="#2563eb" strokeWidth="1.5" transform="rotate(30 18 18)" />
      <ellipse cx="18" cy="18" rx="14" ry="6" stroke="#3b82f6" strokeWidth="1.5" transform="rotate(-30 18 18)" opacity="0.6" />
    </svg>
  );
}

function InfoIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5">
      <circle cx="8" cy="8" r="6.5" />
      <path d="M8 7.5v3.5M8 5.5v.5" strokeLinecap="round" />
    </svg>
  );
}

function DocsIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5">
      <path d="M3 2.5h10v11H3z" strokeLinejoin="round" />
      <path d="M5.5 5.5h5M5.5 8h5M5.5 10.5h3" strokeLinecap="round" />
    </svg>
  );
}
