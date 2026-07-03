"""
Ядро генерации гипотез.

Реализованы два отдельных запроса к LLM вместо одного сложного:
1. Извлечение структурированных фактов из текста документа.
2. Генерация гипотез на основе накопленных фактов и KPI.

Разделение снижает нагрузку на модель за один запрос и упрощает
отладку каждого этапа независимо. Это особенно важно, если в качестве
резервного варианта будет использоваться модель меньшего размера
с менее надежным следованием сложным инструкциям.
"""

import uuid
from app.services.llm_client import LLMClient
from app.models.schemas import Fact, Hypothesis, VerificationStep, Constraints, SourceReference


FACT_EXTRACTION_SYSTEM_PROMPT = """
Ты - ассистент для анализа технической информации по обогащению
полезных ископаемых и металлургии благородных металлов. Источники
включают научную литературу, а также данные материального баланса,
гранулометрического и минералогического состава хвостов обогащения.

Твоя задача - извлечь из текста атомарные факты в строгом формате:
материал (руда, концентрат, реагент, класс крупности), условие
(параметр процесса, режим обработки, диапазон крупности частиц),
результат (наблюдаемый эффект, показатель извлечения, доля потерь
металла).

Для данных материального баланса и гранулометрии трактуй числовые
показатели как факты: например, высокая доля потерь металла в мелком
классе крупности - это факт, указывающий на неэффективность текущей
схемы разделения для тонких частиц.

Извлекай только факты, явно подтвержденные текстом. Не додумывай данные,
которых нет в источнике. Если в тексте нет конкретных технологических
фактов, верни пустой список.

Поле raw_quote обязательно для каждого факта. Если короткую цитату
выделить сложно, приведи ближайший по смыслу фрагмент текста
не более 20 слов.

Ответ строго в формате JSON без пояснений вне структуры:
{
  "facts": [
    {
      "material": "...",
      "condition": "...",
      "result": "...",
      "raw_quote": "краткая цитата, подтверждающая факт, не более 20 слов"
    }
  ]
}
"""

HYPOTHESIS_GENERATION_SYSTEM_PROMPT = """
Ты - ассистент для формирования исследовательских гипотез в области
обогащения полезных ископаемых и металлургии благородных металлов.

На основе целевого показателя (KPI), ограничений проекта и накопленных
фактов из литературы сформируй список конкретных проверяемых гипотез.

Требования к каждой гипотезе:
- формулировка должна быть конкретной и технологически реализуемой,
  например: добавка реагента X в режиме Y повысит извлечение элемента Z
- обоснование должно явно опираться на переданные факты, со ссылкой
  на источник факта
- избегай общих фраз без конкретики, каждая гипотеза должна быть
  проверяема в лабораторных или промышленных условиях

Для каждой гипотезы дай три оценки от 1 до 10:
- новизна: насколько подход отличается от уже описанного в источниках
- риск: насколько велика неопределенность в успехе гипотезы
- ценность: насколько подтверждение гипотезы приблизит к цели KPI

Все поля структуры ответа обязательны. Если для поля mechanism нет
достаточных данных, укажи "требует дополнительного анализа" вместо
пропуска поля. Если дорожная карта проверки не может быть сформирована
для конкретной гипотезы, верни пустой список verification_roadmap,
не пропуская само поле.

Ответ строго в формате JSON без пояснений вне структуры:
{
  "hypotheses": [
    {
      "title": "краткая формулировка гипотезы",
      "reasoning": "цепочка рассуждений со ссылкой на факты",
      "mechanism": "ожидаемый физико-химический или технологический механизм",
      "novelty_score": число от 1 до 10,
      "risk_score": число от 1 до 10,
      "value_score": число от 1 до 10,
      "verification_roadmap": [
        {
          "step_number": 1,
          "description": "описание шага проверки",
          "required_resources": "необходимые ресурсы",
          "success_criteria": "критерий успеха шага"
        }
      ]
    }
  ]
}
"""


def extract_facts_from_text(
    client: LLMClient,
    text: str,
    document_id: str,
    page_number: int | None = None,
) -> list[Fact]:
    """
    Извлекает факты из фрагмента текста через LLM.
    Текст должен быть заранее разбит на фрагменты разумного размера
    вызывающим кодом, чтобы не превышать контекстное окно модели.

    page_number задается вызывающим кодом на основе того, к какой
    странице документа относится переданный фрагмент. Модель не
    запрашивается о номере страницы явно, поскольку это техническая
    метаинформация о происхождении текста, а не содержательный факт,
    который модель могла бы надежно определить самостоятельно.
    """
    schema_hint = "JSON со списком фактов, поля: material, condition, result, raw_quote"

    response = client.generate_json(
        system_prompt=FACT_EXTRACTION_SYSTEM_PROMPT,
        user_prompt=f"Текст для анализа:\n\n{text}",
        schema_hint=schema_hint,
        task_type="fact_extraction",
    )

    facts = []
    for raw_fact in response.get("facts", []):
        facts.append(
            Fact(
                id=str(uuid.uuid4()),
                material=raw_fact.get("material", ""),
                condition=raw_fact.get("condition", ""),
                result=raw_fact.get("result", ""),
                source_document_id=document_id,
                source_page=page_number,
                raw_quote=raw_fact.get("raw_quote"),
            )
        )

    return facts


def format_facts_for_prompt(facts: list[Fact], document_names: dict[str, str]) -> str:
    """Собирает список фактов в текстовый блок для передачи в промпт генерации гипотез.
    Номер страницы включается в описание источника, когда доступен,
    чтобы модель могла явно указывать точное место факта в источнике
    при формировании обоснования гипотезы."""
    lines = []
    for fact in facts:
        source_name = document_names.get(fact.source_document_id, fact.source_document_id)
        page_info = f", стр. {fact.source_page}" if fact.source_page else ""
        lines.append(
            f"- Материал: {fact.material}. Условие: {fact.condition}. "
            f"Результат: {fact.result}. Источник: {source_name}{page_info}."
        )
    return "\n".join(lines)


# Приближенная оценка символов на один токен для русского текста.
# Точный токенизатор модели недоступен напрямую, поэтому используется
# консервативная оценка с запасом, чтобы гарантированно уложиться
# в лимит модели даже при неточности подсчета.
CHARS_PER_TOKEN_ESTIMATE = 2

# Лимит модели yandexgpt/rc составляет 32768 токенов на весь запрос,
# включая системный промпт, инструкции и ответ модели. Резервируем
# часть лимита под системный промпт и ожидаемый ответ, оставляя
# основную часть под факты из базы знаний.
MAX_PROMPT_TOKENS = 32768
RESERVED_TOKENS_FOR_SYSTEM_AND_RESPONSE = 8000
MAX_FACTS_TOKENS = MAX_PROMPT_TOKENS - RESERVED_TOKENS_FOR_SYSTEM_AND_RESPONSE


def estimate_tokens(text: str) -> int:
    """Приближенная оценка количества токенов по длине текста в символах."""
    return len(text) // CHARS_PER_TOKEN_ESTIMATE


def limit_facts_to_token_budget(facts: list[Fact], document_names: dict[str, str]) -> list[Fact]:
    """
    Ограничивает список фактов так, чтобы итоговый текстовый блок
    не превышал бюджет токенов модели. Факты добавляются последовательно
    до достижения лимита, оставшиеся отбрасываются.

    Простой последовательный отбор используется вместо более сложного
    ранжирования по релевантности, поскольку задача текущего масштаба
    не требует семантического поиска, а порядок фактов в хранилище
    примерно соответствует порядку загрузки документов пользователем.
    """
    selected_facts = []
    accumulated_tokens = 0

    for fact in facts:
        fact_line = format_facts_for_prompt([fact], document_names)
        fact_tokens = estimate_tokens(fact_line)

        if accumulated_tokens + fact_tokens > MAX_FACTS_TOKENS:
            break

        selected_facts.append(fact)
        accumulated_tokens += fact_tokens

    return selected_facts


def format_constraints_for_prompt(constraints: Constraints | None) -> str:
    """Собирает ограничения проекта в текстовый блок для промпта."""
    if constraints is None:
        return "Ограничения не заданы."

    parts = []
    if constraints.budget:
        parts.append(f"Бюджет: {constraints.budget}")
    if constraints.available_equipment:
        parts.append(f"Доступное оборудование: {constraints.available_equipment}")
    if constraints.raw_materials:
        parts.append(f"Доступное сырье: {constraints.raw_materials}")
    if constraints.regulatory_requirements:
        parts.append(f"Нормативные требования: {constraints.regulatory_requirements}")

    return "\n".join(parts) if parts else "Ограничения не заданы."


def build_source_references(facts: list[Fact], document_names: dict[str, str]) -> list[SourceReference]:
    """
    Группирует факты по документу-источнику, собирая для каждого
    документа уникальный отсортированный список страниц, где найдены
    использованные факты. Используется для детального отображения
    источников гипотезы в интерфейсе с указанием точных страниц.
    """
    pages_by_document: dict[str, set[int]] = {}

    for fact in facts:
        doc_name = document_names.get(fact.source_document_id, fact.source_document_id)
        if doc_name not in pages_by_document:
            pages_by_document[doc_name] = set()
        if fact.source_page is not None:
            pages_by_document[doc_name].add(fact.source_page)

    return [
        SourceReference(document_name=name, pages=sorted(pages))
        for name, pages in pages_by_document.items()
    ]


def generate_hypotheses(
    client: LLMClient,
    kpi: str,
    facts: list[Fact],
    document_names: dict[str, str],
    constraints: Constraints | None = None,
    max_hypotheses: int = 8,
) -> tuple[list[Hypothesis], list[Fact]]:
    """
    Генерирует список гипотез на основе KPI и накопленных фактов.
    Каждая гипотеза получает уникальный id и привязку к исходным фактам
    для последующего отображения обоснования на фронтенде.

    Список фактов ограничивается бюджетом токенов перед формированием
    промпта, поскольку модель имеет фиксированный лимит входного
    контекста. При превышении лимита без ограничения запрос завершается
    ошибкой 400 на стороне API, что подтверждено на практике при работе
    с накопленной базой знаний из нескольких документов.

    Возвращает кортеж из списка гипотез и списка фактически
    использованных фактов, поскольку при урезании по бюджету токенов
    фактически отправленный в модель набор может быть меньше исходного.
    Вызывающий код должен использовать именно возвращенный список фактов
    для отображения статистики использования базы знаний пользователю.
    """
    limited_facts = limit_facts_to_token_budget(facts, document_names)

    facts_block = format_facts_for_prompt(limited_facts, document_names)
    constraints_block = format_constraints_for_prompt(constraints)

    user_prompt = f"""
Целевой показатель: {kpi}

Ограничения проекта:
{constraints_block}

Факты из базы знаний:
{facts_block}

Сформируй не более {max_hypotheses} гипотез.
"""

    response = client.generate_json(
        system_prompt=HYPOTHESIS_GENERATION_SYSTEM_PROMPT,
        user_prompt=user_prompt,
        schema_hint="JSON со списком гипотез согласно системному промпту",
        task_type="hypothesis_generation",
    )

    hypotheses = []
    limited_document_ids = {f.source_document_id for f in limited_facts}
    source_document_names = list({
        document_names.get(doc_id, doc_id) for doc_id in limited_document_ids
    })
    source_references = build_source_references(limited_facts, document_names)

    for raw_hyp in response.get("hypotheses", []):
        roadmap = [
            VerificationStep(
                step_number=step.get("step_number", i + 1),
                description=step.get("description", ""),
                required_resources=step.get("required_resources"),
                success_criteria=step.get("success_criteria"),
            )
            for i, step in enumerate(raw_hyp.get("verification_roadmap", []))
        ]

        hypotheses.append(
            Hypothesis(
                id=str(uuid.uuid4()),
                title=raw_hyp.get("title", ""),
                reasoning=raw_hyp.get("reasoning", ""),
                mechanism=raw_hyp.get("mechanism"),
                source_fact_ids=[f.id for f in limited_facts],
                source_documents=source_document_names,
                source_references=source_references,
                novelty_score=raw_hyp.get("novelty_score", 5),
                risk_score=raw_hyp.get("risk_score", 5),
                value_score=raw_hyp.get("value_score", 5),
                verification_roadmap=roadmap,
            )
        )

    return hypotheses, limited_facts
