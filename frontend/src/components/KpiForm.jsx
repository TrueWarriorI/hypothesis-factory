import { useState } from "react";

// Форма ввода целевого показателя и ограничений проекта.
// Ограничения необязательны для заполнения, но передаются в промпт
// генерации гипотез, если указаны.

export default function KpiForm({ onGenerate, disabled, generating }) {
  const [kpi, setKpi] = useState("");
  const [showConstraints, setShowConstraints] = useState(false);
  const [budget, setBudget] = useState("");
  const [equipment, setEquipment] = useState("");
  const [rawMaterials, setRawMaterials] = useState("");
  const [regulatory, setRegulatory] = useState("");

  function handleSubmit(event) {
    event.preventDefault();
    if (!kpi.trim()) return;

    const constraints = {
      budget: budget.trim() || null,
      available_equipment: equipment.trim() || null,
      raw_materials: rawMaterials.trim() || null,
      regulatory_requirements: regulatory.trim() || null,
    };

    const hasConstraints = Object.values(constraints).some((v) => v !== null);

    onGenerate({
      kpi: kpi.trim(),
      constraints: hasConstraints ? constraints : null,
      max_hypotheses: 5,
    });
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      <div>
        <label className="block text-sm font-medium text-slate-700 mb-1">
          Целевой показатель (KPI)
        </label>
        <textarea
          value={kpi}
          onChange={(e) => setKpi(e.target.value)}
          placeholder="Например: повысить извлечение никеля из отвальных хвостов на 5 процентов"
          className="w-full border border-slate-300 rounded px-3 py-2 text-sm resize-none focus:outline-none focus:ring-2 focus:ring-brand-500"
          rows={3}
        />
      </div>

      <button
        type="button"
        onClick={() => setShowConstraints(!showConstraints)}
        className="text-sm text-brand-600 hover:underline"
      >
        {showConstraints ? "Скрыть ограничения" : "Добавить ограничения проекта"}
      </button>

      {showConstraints && (
        <div className="grid grid-cols-2 gap-3">
          <div>
            <label className="block text-xs font-medium text-slate-500 mb-1">Бюджет</label>
            <input
              value={budget}
              onChange={(e) => setBudget(e.target.value)}
              className="w-full border border-slate-300 rounded px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-500 mb-1">Доступное оборудование</label>
            <input
              value={equipment}
              onChange={(e) => setEquipment(e.target.value)}
              className="w-full border border-slate-300 rounded px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-500 mb-1">Доступное сырье</label>
            <input
              value={rawMaterials}
              onChange={(e) => setRawMaterials(e.target.value)}
              className="w-full border border-slate-300 rounded px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-500 mb-1">Нормативные требования</label>
            <input
              value={regulatory}
              onChange={(e) => setRegulatory(e.target.value)}
              className="w-full border border-slate-300 rounded px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
            />
          </div>
        </div>
      )}

      <button
        type="submit"
        disabled={disabled || generating || !kpi.trim()}
        className="w-full bg-brand-600 hover:bg-brand-700 disabled:bg-slate-300 text-white font-medium py-2 rounded transition-colors"
      >
        {generating ? "Генерация гипотез..." : "Сгенерировать гипотезы"}
      </button>

      {disabled && (
        <p className="text-xs text-amber-600">
          Сначала загрузите хотя бы один документ в базу знаний
        </p>
      )}
    </form>
  );
}
