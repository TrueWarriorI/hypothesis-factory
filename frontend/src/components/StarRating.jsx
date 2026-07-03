// Компонент отображения оценки в виде пяти звезд. Исходная оценка
// хранится в диапазоне от 1 до 10, для отображения делится на два
// и округляется до ближайшего целого, поскольку пять звезд дают
// более наглядное визуальное представление, чем десятибалльная шкала.

export default function StarRating({ label, value }) {
  const starsFilled = Math.round(value / 2);

  return (
    <div>
      <div className="text-xs text-slate-500 mb-0.5">{label}</div>
      <div className="flex gap-0.5">
        {Array.from({ length: 5 }).map((_, index) => (
          <Star key={index} filled={index < starsFilled} />
        ))}
      </div>
    </div>
  );
}

function Star({ filled }) {
  return (
    <svg
      width="14"
      height="14"
      viewBox="0 0 20 20"
      fill={filled ? "#2563eb" : "none"}
      stroke={filled ? "#2563eb" : "#cbd5e1"}
      strokeWidth="1.5"
    >
      <path
        d="M10 2l2.4 5.2 5.6.5-4.2 3.8 1.2 5.5L10 14l-5 3 1.2-5.5-4.2-3.8 5.6-.5z"
        strokeLinejoin="round"
      />
    </svg>
  );
}
